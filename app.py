"""
Affiche+ v2 — Backend Flask

Le principe :
  1. L'utilisateur choisit un MODÈLE (un gabarit HTML dans posters/<id>/).
  2. Il remplit les infos et ajoute ses photos.
  3. Claude (API Anthropic) relit et ajuste les textes pour qu'ils tiennent dans
     le gabarit (orthographe, longueur, majuscules) et propose les couleurs.
     Claude ne dessine rien : il renvoie seulement des données (JSON).
  4. Le serveur remplit le gabarit et l'exporte en PNG haute définition (Playwright).

Ajouter un modèle = ajouter un dossier posters/<id>/ avec modele.json + gabarit.html,
puis lancer `python3 app.py --apercus` pour fabriquer sa miniature.

VARIABLES D'ENVIRONNEMENT (Render > Environment) :
    ANTHROPIC_API_KEY  -> clé de la Console Claude (organisation liée au crédit Max)
    CLAUDE_MODEL       -> facultatif, par défaut "claude-haiku-5-5"
    DETOURAGE          -> facultatif, "1" pour détourer les photos avec rembg
                          (demande plus de mémoire : à activer seulement si le serveur suit)

Sans ANTHROPIC_API_KEY, l'application marche quand même : elle utilise les textes
tels que saisis (utile pour tester).

LANCEMENT LOCAL :
    pip install -r requirements.txt
    playwright install chromium
    python3 app.py            -> http://localhost:5000
"""

import base64
import io
import json
import os
import queue
import sys
import threading
import time
import uuid
from functools import lru_cache

from flask import Flask, jsonify, render_template, request
from jinja2 import Environment, FileSystemLoader, select_autoescape
from PIL import Image, ImageOps

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # 25 Mo par envoi

RACINE = app.root_path
DOSSIER_MODELES = os.path.join(RACINE, "posters")
DOSSIER_POLICES = os.path.join(RACINE, "static", "fonts")
DOSSIER_SORTIE = os.path.join(RACINE, "static", "generated")
DOSSIER_APERCUS = os.path.join(RACINE, "static", "modeles")
os.makedirs(DOSSIER_SORTIE, exist_ok=True)
os.makedirs(DOSSIER_APERCUS, exist_ok=True)

MODELE_CLAUDE = os.environ.get("CLAUDE_MODEL", "claude-haiku-5-5")

gabarits = Environment(
    loader=FileSystemLoader(DOSSIER_MODELES),
    autoescape=select_autoescape(["html"]),
)

SILHOUETTE = "data:image/svg+xml;base64," + base64.b64encode(
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 260">'
    b'<circle cx="100" cy="70" r="46" fill="#ffffff" fill-opacity=".55"/>'
    b'<path d="M10 260 C10 170 50 130 100 130 C150 130 190 170 190 260 Z" fill="#ffffff" fill-opacity=".55"/></svg>'
).decode()

# Réduit la taille du texte jusqu'à ce qu'il tienne dans sa zone : aucun texte coupé.
SCRIPT_AJUSTEMENT = """
() => {
  for (const el of document.querySelectorAll('.fit')) {
    let taille = parseFloat(getComputedStyle(el).fontSize);
    while ((el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1) && taille > 10) {
      taille -= 1;
      el.style.fontSize = taille + 'px';
    }
  }
}
"""


# ------------------------------------------------------------------ modèles

def charger_modeles():
    modeles = {}
    for nom in sorted(os.listdir(DOSSIER_MODELES)):
        chemin = os.path.join(DOSSIER_MODELES, nom, "modele.json")
        if os.path.isfile(chemin):
            with open(chemin, encoding="utf-8") as f:
                modeles[nom] = json.load(f)
    return modeles


MODELES = charger_modeles()


POLICES = {
    "Anton": [("Anton-Regular.ttf", "400", "normal")],
    "Montserrat": [("Montserrat-VF.ttf", "100 900", "normal")],
    "Poppins": [("Poppins-Regular.ttf", "400", "normal"), ("Poppins-Medium.ttf", "500", "normal"),
                ("Poppins-Bold.ttf", "600 800", "normal")],
    "Playfair Display": [("PlayfairDisplay-900.woff2", "700 900", "normal"),
                         ("PlayfairDisplay-400-italic.woff2", "400", "italic")],
    "Caveat": [("Caveat-700.woff2", "700", "normal")],
    "Archivo Black": [("ArchivoBlack-Regular.ttf", "400", "normal")],
}


@lru_cache(maxsize=32)
def css_polices(familles=("Anton", "Montserrat", "Poppins")):
    """Polices intégrées en base64 (seulement celles du modèle) : le rendu ne dépend pas d'internet."""
    css = []
    for famille in familles:
        for fichier, poids, style in POLICES[famille]:
            with open(os.path.join(DOSSIER_POLICES, fichier), "rb") as f:
                donnees = base64.b64encode(f.read()).decode()
            fmt = "woff2" if fichier.endswith(".woff2") else "truetype"
            css.append(
                f"@font-face{{font-family:'{famille}';font-weight:{poids};font-style:{style};"
                f"src:url(data:font/{fmt};base64,{donnees}) format('{fmt}');}}"
            )
    return "\n".join(css)


# ------------------------------------------------------------------ photos

def preparer_photo(fichier, detourer):
    """Redresse, réduit et (si demandé et possible) détoure la photo. Renvoie une data-URI PNG."""
    image = ImageOps.exif_transpose(Image.open(fichier.stream))
    image.thumbnail((1600, 1600))
    if detourer and os.environ.get("DETOURAGE") == "1":
        try:
            from rembg import new_session, remove
            image = remove(image, session=_session_rembg(new_session))
        except Exception as e:  # le détourage ne doit jamais bloquer l'affiche
            app.logger.warning("Détourage impossible : %s", e)
    image = image.convert("RGBA")
    tampon = io.BytesIO()
    image.save(tampon, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(tampon.getvalue()).decode()


_rembg = {}


def _session_rembg(new_session):
    if "s" not in _rembg:
        _rembg["s"] = new_session("isnet-general-use")
    return _rembg["s"]


# ------------------------------------------------------------------ Claude

def textes_par_claude(modele, saisis, precisions):
    """
    Demande à Claude d'ajuster les textes au gabarit.
    Renvoie (textes, couleurs, alertes). Sans clé API : textes saisis tels quels.
    """
    couleurs = dict(modele["couleurs"])
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return saisis, couleurs, []

    import anthropic

    proprietes = {
        ch["cle"]: {"type": "string", "description": f"{ch['label']} — {ch['max']} caractères maximum"}
        for ch in modele["champs"]
    }
    proprietes["couleur_principale"] = {"type": "string", "description": "Couleur principale, code hexadécimal #RRGGBB"}
    proprietes["couleur_accent"] = {"type": "string", "description": "Couleur d'accent, code hexadécimal #RRGGBB"}
    proprietes["alertes"] = {
        "type": "array", "items": {"type": "string"},
        "description": "Problèmes à signaler au client (jour qui ne correspond pas à la date, info manquante…). Liste vide si tout va bien.",
    }

    outil = {
        "name": "remplir_affiche",
        "description": "Remplit les zones de texte du gabarit d'affiche.",
        "input_schema": {
            "type": "object",
            "properties": proprietes,
            "required": [ch["cle"] for ch in modele["champs"]] + ["couleur_principale", "couleur_accent", "alertes"],
        },
    }

    consignes = (
        "Tu remplis les zones de texte d'une affiche publicitaire au Niger, en français.\n"
        "Règles :\n"
        "- Garde le sens et tous les faits du client : noms, dates, prix, numéros. N'invente aucun fait.\n"
        "- Corrige l'orthographe et la ponctuation. Respecte la longueur maximale de chaque zone : raccourcis si besoin.\n"
        "- Une zone que le client a laissée vide reste vide, sauf les petites formules de mise en page "
        "(par exemple « Jusqu'à », « de réduction ») si elles vont de soi.\n"
        "- Numéros de téléphone au format +227 XX XX XX XX quand c'est un numéro nigérien.\n"
        "- Prix en FCFA avec une espace tous les trois chiffres (10 000 FCFA).\n"
        "- Couleurs : garde celles par défaut, sauf si le client donne ses couleurs ou sa marque.\n"
        "- Signale dans « alertes » toute incohérence (le jour ne correspond pas à la date, prix promo plus cher que l'ancien, etc.).\n"
        "- Vérifie que le sujet du client correspond à l'usage du modèle. Si ce n'est pas le cas "
        "(par exemple une vente de téléphones sur un modèle de formation), ajoute une alerte qui commence par "
        "« Modèle : » et explique en une phrase pourquoi un autre type d'affiche conviendrait mieux."
    )

    demande = {
        "modele": modele["nom"],
        "usage_du_modele": modele["description"],
        "zones": {ch["cle"]: {"role": ch["label"], "max": ch["max"]} for ch in modele["champs"]},
        "saisie_du_client": saisis,
        "precisions_du_client": precisions,
        "couleurs_par_defaut": couleurs,
    }

    client = anthropic.Anthropic(timeout=40, max_retries=1)
    reponse = client.messages.create(
        model=MODELE_CLAUDE,
        max_tokens=1500,
        system=consignes,
        tools=[outil],
        tool_choice={"type": "tool", "name": "remplir_affiche"},
        messages=[{"role": "user", "content": json.dumps(demande, ensure_ascii=False)}],
    )
    resultat = next(b.input for b in reponse.content if b.type == "tool_use")
    journal(f"Claude : {reponse.usage.input_tokens} jetons lus, {reponse.usage.output_tokens} écrits")

    textes = {}
    for ch in modele["champs"]:
        valeur = str(resultat.get(ch["cle"]) or saisis.get(ch["cle"], "")).strip()
        textes[ch["cle"]] = valeur[: ch["max"] + 10]  # garde-fou ; l'ajustement fait le reste
    for cle, nom in (("couleur_principale", "principale"), ("couleur_accent", "accent")):
        v = str(resultat.get(cle, ""))
        if len(v) == 7 and v.startswith("#"):
            couleurs[nom] = v
    alertes = [str(a) for a in resultat.get("alertes", [])][:5]
    return textes, couleurs, alertes


# ------------------------------------------------------------------ rendu

def html_affiche(modele, textes, photos, couleurs, apercu=False):
    gabarit = gabarits.get_template(f"{modele['id']}/gabarit.html")
    return gabarit.render(
        t=textes, p=photos, c=couleurs,
        polices=css_polices(tuple(modele.get("polices", ["Anton", "Montserrat", "Poppins"]))),
        silhouette=SILHOUETTE, apercu=apercu,
    )


def journal(message):
    print(f"[affiche] {message}", flush=True)


class Rendeur:
    """
    Un seul navigateur Chromium, lancé une fois et gardé ouvert dans son propre fil.
    Sur le serveur gratuit, lancer Chromium prend ~25 s : on ne le paie qu'au démarrage.
    """

    def __init__(self):
        self.taches = queue.Queue()
        threading.Thread(target=self._boucle, daemon=True).start()

    def _lancer(self, pw):
        debut = time.time()
        nav = pw.chromium.launch(
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--no-zygote"],
            timeout=90000,
        )
        journal(f"navigateur lancé en {time.time() - debut:.1f} s")
        return nav

    def _boucle(self):
        from playwright.sync_api import sync_playwright

        pw = sync_playwright().start()
        nav = None
        while True:
            tache = self.taches.get()
            if tache is None:  # préchauffage
                try:
                    nav = nav if nav and nav.is_connected() else self._lancer(pw)
                except Exception as e:
                    journal(f"préchauffage impossible : {e}")
                continue
            html, largeur, hauteur, chemin, echelle, fini = tache
            try:
                if not (nav and nav.is_connected()):
                    nav = self._lancer(pw)
                debut = time.time()
                page = nav.new_page(viewport={"width": largeur, "height": hauteur}, device_scale_factor=echelle)
                try:
                    page.set_default_timeout(90000)
                    page.set_content(html, wait_until="load")
                    page.evaluate("document.fonts.ready")
                    page.evaluate(SCRIPT_AJUSTEMENT)
                    jpeg = chemin.endswith(".jpg")
                    page.locator("#affiche").screenshot(
                        path=chemin, type="jpeg" if jpeg else "png", **({"quality": 92} if jpeg else {}))
                finally:
                    page.close()
                journal(f"image prête en {time.time() - debut:.1f} s")
                fini["ok"] = True
            except Exception as e:
                fini["erreur"] = e
                try:
                    nav.close()
                except Exception:
                    pass
                nav = None
            finally:
                fini["evt"].set()

    def prechauffer(self):
        self.taches.put(None)

    def rendre(self, html, largeur, hauteur, chemin, echelle=2, delai=140):
        fini = {"evt": threading.Event()}
        self.taches.put((html, largeur, hauteur, chemin, echelle, fini))
        if not fini["evt"].wait(delai):
            raise RuntimeError("Le serveur est trop lent en ce moment, réessaie dans une minute.")
        if "erreur" in fini:
            raise fini["erreur"]


_rendeur = {}


def rendre_png(html, largeur, hauteur, chemin, echelle=2):
    if "r" not in _rendeur:
        _rendeur["r"] = Rendeur()
    _rendeur["r"].rendre(html, largeur, hauteur, chemin, echelle)


# ------------------------------------------------------------------ routes

if os.environ.get("PRECHAUFFAGE", "1") == "1" and "--apercus" not in sys.argv:
    _rendeur["r"] = Rendeur()
    _rendeur["r"].prechauffer()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/modeles")
def liste_modeles():
    return jsonify([
        {
            "id": m["id"], "nom": m["nom"], "categorie": m["categorie"],
            "description": m["description"], "champs": m["champs"], "photos": m["photos"],
            "apercu": f"/static/modeles/{m['id']}.png",
        }
        for m in MODELES.values()
    ])


@app.route("/generate", methods=["POST"])
def generer():
    try:
        modele = MODELES.get(request.form.get("modele", ""))
        if not modele:
            return jsonify({"ok": False, "error": "Modèle inconnu."}), 400

        saisis = {ch["cle"]: request.form.get(ch["cle"], "").strip()[:200] for ch in modele["champs"]}
        manquants = [ch["label"] for ch in modele["champs"] if ch.get("requis") and not saisis[ch["cle"]]]
        if manquants:
            return jsonify({"ok": False, "error": "À remplir : " + ", ".join(manquants)}), 400

        photos = {}
        for ph in modele["photos"]:
            f = request.files.get(ph["cle"])
            if f and f.filename:
                photos[ph["cle"]] = preparer_photo(f, ph.get("detourer", False))

        precisions = request.form.get("precisions", "").strip()[:500]
        journal(f"demande reçue : modèle {modele['id']}, {len(photos)} photo(s)")
        debut = time.time()
        try:
            textes, couleurs, alertes = textes_par_claude(modele, saisis, precisions)
        except Exception as e:  # Claude indisponible : l'affiche sort quand même
            journal(f"Claude indisponible : {e}")
            textes, couleurs = saisis, dict(modele["couleurs"])
            alertes = ["Textes non relus automatiquement cette fois : vérifie l'orthographe."]
        journal(f"textes prêts en {time.time() - debut:.1f} s")

        nom = f"{uuid.uuid4().hex}.jpg"
        html = html_affiche(modele, textes, photos, couleurs)
        rendre_png(html, modele["largeur"], modele["hauteur"], os.path.join(DOSSIER_SORTIE, nom))

        return jsonify({"ok": True, "url": f"/static/generated/{nom}", "alertes": alertes, "textes": textes})

    except Exception as e:
        app.logger.exception("Échec de génération")
        return jsonify({"ok": False, "error": f"Erreur inattendue : {e}"}), 500


@app.route("/sante")
def sante():
    """Diagnostic : clé Claude, appel Claude, fabrication d'une petite image."""
    rapport = {"cle_claude": bool(os.environ.get("ANTHROPIC_API_KEY")), "modele_claude": MODELE_CLAUDE}
    if rapport["cle_claude"]:
        debut = time.time()
        try:
            import anthropic
            anthropic.Anthropic(timeout=30, max_retries=0).messages.create(
                model=MODELE_CLAUDE, max_tokens=5, messages=[{"role": "user", "content": "OK"}])
            rapport["claude"] = f"OK en {time.time() - debut:.1f} s"
        except Exception as e:
            rapport["claude"] = f"ERREUR : {e}"
    debut = time.time()
    try:
        m = MODELES["promo"]
        textes = {ch["cle"]: ch["exemple"] for ch in m["champs"]}
        rendre_png(html_affiche(m, textes, {}, m["couleurs"]), m["largeur"], m["hauteur"],
                   os.path.join(DOSSIER_SORTIE, "sante.jpg"), echelle=1)
        rapport["image"] = f"OK en {time.time() - debut:.1f} s"
    except Exception as e:
        rapport["image"] = f"ERREUR : {e}"
    return jsonify(rapport)


def fabriquer_apercus():
    """Miniatures de la galerie, avec les textes d'exemple de chaque modèle."""
    for m in MODELES.values():
        textes = {ch["cle"]: ch["exemple"] for ch in m["champs"]}
        chemin = os.path.join(DOSSIER_APERCUS, f"{m['id']}.png")
        rendre_png(html_affiche(m, textes, {}, m["couleurs"], apercu=True), m["largeur"], m["hauteur"], chemin, echelle=0.5)
        print("Aperçu :", chemin)


if __name__ == "__main__":
    if "--apercus" in sys.argv:
        fabriquer_apercus()
    else:
        app.run(debug=True, host="0.0.0.0", port=5000)
