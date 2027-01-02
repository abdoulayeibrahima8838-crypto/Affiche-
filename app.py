"""
Affiche+ v2 — Backend Flask

Le principe :
  1. L'utilisateur choisit un MODÈLE (un gabarit HTML dans posters/<id>/).
  2. Il remplit les infos et ajoute ses photos.
  3. Claude (API Anthropic) VÉRIFIE avant la création : orthographe, longueurs, formats,
     cohérence des dates, adéquation du modèle. Il propose ; le client accepte ou refuse.
     Il peut aussi lire un message libre ou une ancienne affiche pour pré-remplir.
     Claude ne dessine rien : il renvoie seulement des données (JSON).
  4. Le serveur remplit le gabarit et l'exporte en image (Playwright), SANS Claude :
     les retouches après création ne coûtent rien en IA.

Ajouter un modèle = ajouter un dossier posters/<id>/ avec modele.json + gabarit.html,
puis lancer `python3 app.py --apercus` pour fabriquer sa miniature.

VARIABLES D'ENVIRONNEMENT (Render > Environment) :
    ANTHROPIC_API_KEY  -> clé de la Console Claude (organisation liée au crédit Max)
    CLAUDE_MODEL       -> facultatif, par défaut "claude-haiku-5-5"
    DETOURAGE          -> facultatif, "1" pour activer le détourage par IA dans l'écran de retouche
                          (isnet-general-use : ~1,3 Go de mémoire, offre Render Standard)
    DETOURAGE_MODELE   -> facultatif, "u2netp" pour un modèle léger (~600 Mo, moins précis)

Sans ANTHROPIC_API_KEY, l'application marche quand même, sans relecture ni lecture automatique.

LANCEMENT LOCAL :
    pip install -r requirements.txt
    playwright install chromium
    python3 app.py            -> http://localhost:5000
"""

import base64
from types import SimpleNamespace
import re
import io
import subprocess
import json
import os
import queue
import sys
import tempfile
import threading
import time
import zlib
import uuid
from functools import lru_cache

from flask import Flask, Response, jsonify, make_response, render_template, request
from jinja2 import Environment, FileSystemLoader, select_autoescape
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
import numpy as np

try:  # photos HEIC/HEIF (iPhone, certains Samsung)
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass

from effets import AMBIANCES, ELEMENTS, appliquer_effets, lire_effets, marquer_photos
import creation
import securite
from adresse_visiteur import adresse
from retouches import POLICES_EDITEUR, appliquer_calques, appliquer_retouches, lire_calques, lire_retouches, polices_utilisees

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # 25 Mo par envoi

# comptes, points et packs (voir comptes.py)
import comptes  # noqa: E402
import formats  # noqa: E402  (statut et carré recomposés)
app.register_blueprint(comptes.bp)
import copie  # noqa: E402  (copie de nuit chiffrée)
import verification  # noqa: E402  (preuve du contact : e-mail ou WhatsApp)
app.register_blueprint(copie.bp)
app.register_blueprint(verification.bp)


# débit par adresse, large : au Niger, beaucoup de clients partagent la même adresse (nombre d'appels, fenêtre en secondes)
LIMITES_ADRESSE = {
    "/generate": (int(os.environ.get("LIMITE_GENERATE", "60")), 600),
    "/video/fabriquer": (int(os.environ.get("LIMITE_VIDEOS", "20")), 3600),
    "/modele_perso": (int(os.environ.get("LIMITE_MODELES", "200")), 600),
}


@app.before_request
def limiter_adresse():
    limite = LIMITES_ADRESSE.get(request.path) if request.method == "POST" else None
    if limite and securite.trop((request.path, adresse(request)), *limite):
        return jsonify({"ok": False, "code": "limite", "error": "Trop de requêtes : patientez une minute."}), 429


app.before_request(comptes.controler)
app.after_request(comptes.apres)


@app.after_request
def poser_entetes(reponse):
    return securite.entetes(reponse, request.is_secure or request.headers.get("X-Forwarded-Proto", "").split(",")[0].strip() == "https")


# vidéos modèles (voir videos.py)
import videos  # noqa: E402
import renforce  # noqa: E402  (traitements lourds : seulement sur un serveur renforcé)
app.register_blueprint(videos.bp)

# connecteur Claude : serveur MCP distant sur /mcp (voir connecteur.py ; activé par MCP_JETON)
import connecteur  # noqa: E402
app.register_blueprint(connecteur.bp)

# agent contenu : programme de la semaine selon les règles du client (voir agent.py ; ouvert par AGENT_CONTENU=1)
import agent  # noqa: E402
app.register_blueprint(agent.bp)

RACINE = app.root_path
DOSSIER_MODELES = os.path.join(RACINE, "posters")
DOSSIER_POLICES = os.path.join(RACINE, "static", "fonts")
DOSSIER_SORTIE = os.path.join(RACINE, "static", "generated")
DOSSIER_APERCUS = os.path.join(RACINE, "static", "modeles")
os.makedirs(DOSSIER_SORTIE, exist_ok=True)
os.makedirs(DOSSIER_APERCUS, exist_ok=True)

MODELE_CLAUDE = os.environ.get("CLAUDE_MODEL", "claude-haiku-5-5")
# création de modèles à partir d'une affiche : un modèle plus fort en mise en page
MODELE_CREATION = os.environ.get("CLAUDE_MODEL_CREATION", "claude-sonnet-5-5")
CREATIONS_PAR_JOUR = int(os.environ.get("CREATIONS_PAR_JOUR", "3"))
CREATION_REVUE = os.environ.get("CREATION_REVUE", "1") == "1"

gabarits = Environment(
    loader=FileSystemLoader(DOSSIER_MODELES),
    autoescape=select_autoescape(["html"]),
)


def qr_svg(texte, couleur="#111"):
    """Code QR en image SVG (data URI) pour les gabarits : {{ t.site|qr }}."""
    import qrcode
    texte = (texte or "").strip()
    if not texte:
        return ""
    q = qrcode.QRCode(border=1, error_correction=qrcode.constants.ERROR_CORRECT_M)
    q.add_data(texte)
    q.make(fit=True)
    m = q.get_matrix()
    n = len(m)
    d = "".join(f"M{x},{y}h1v1h-1z" for y, ligne in enumerate(m) for x, v in enumerate(ligne) if v)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges">'
           f'<rect width="{n}" height="{n}" fill="#fff"/><path d="{d}" fill="{couleur}"/></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


gabarits.filters["qr"] = qr_svg
gabarits.filters["mev"] = creation.segments_mev  # découpage des *mots en valeur*
gabarits.globals["icone_contact"] = creation.icone_contact  # globe, téléphone, réseau… selon le contenu
gabarits.globals["drapeau"] = lambda code: drapeau_uri(code)  # drapeau d'un pays, pour les modèles (lu à l'appel)

SILHOUETTE = "data:image/svg+xml;base64," + base64.b64encode(
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 260">'
    b'<circle cx="100" cy="70" r="46" fill="#ffffff" fill-opacity=".55"/>'
    b'<path d="M10 260 C10 170 50 130 100 130 C150 130 190 170 190 260 Z" fill="#ffffff" fill-opacity=".55"/></svg>'
).decode()

# Réduit la taille du texte jusqu'à ce qu'il tienne dans sa zone : aucun texte coupé.
SCRIPT_AJUSTEMENT = """
() => {
  // Zones facultatives laissées vides : leur icône, leur cadre et leur séparateur disparaissent aussi
  (function masquerVides() {
    const A = document.getElementById('affiche');
    if (!A) return;
    A.querySelectorAll('[data-vide]').forEach(e => { e.style.removeProperty('display'); e.removeAttribute('data-vide'); });
    A.querySelectorAll('[data-vide-b]').forEach(e => { e.style.removeProperty('border-left-width'); e.style.removeProperty('border-right-width'); e.removeAttribute('data-vide-b'); });
    const LW = A.clientWidth || 1080;
    const sepTexte = /^[\\s\\u00a0|·•\\-–—:,/]*$/;
    const aImage = e => !!e.querySelector('img,canvas,video') || [e, ...e.querySelectorAll('*')].some(x => (getComputedStyle(x).backgroundImage || '').indexOf('url(') >= 0 && x.offsetWidth > 60);
    const plein = e => !sepTexte.test(e.textContent || '') || aImage(e);
    const cacher = e => { e.style.setProperty('display', 'none', 'important'); e.setAttribute('data-vide', ''); };
    const icone = e => e && !e.hasAttribute('data-vide') && !plein(e) && (e.tagName.toLowerCase() === 'svg' || !!e.querySelector('svg')) && e.offsetWidth <= 110 && e.offsetHeight <= 110;
    const touches = new Set();
    A.querySelectorAll('.fit').forEach(el => {
      if (el.hasAttribute('data-vide') || plein(el) || el.closest('[data-vide]') || el.closest('[data-calque]')) return;
      let x = el;
      for (let p = x.parentElement; p && p !== A; p = p.parentElement) {
        const r = p.getBoundingClientRect();
        if (plein(p) || r.width > LW * 0.9 || r.height > 280) break;
        x = p;
      }
      // l'icône posée juste avant le texte vide part avec lui
      if (x === el && icone(el.previousElementSibling)) cacher(el.previousElementSibling);
      cacher(x);
      if (x.parentElement) touches.add(x.parentElement);
    });
    // séparateurs devenus inutiles (en tête, en fin, ou deux à la suite)
    const classe = e => e.getAttribute('class') || '';
    const separateur = e => !plein(e) && !e.querySelector('svg') && e.tagName.toLowerCase() !== 'svg' &&
      (/(^|[-_\\s])(sep|separ|trait|barre|filet|divi)/i.test(classe(e)) ||
       (e.offsetWidth > 0 && e.offsetWidth <= 8) || (e.offsetHeight > 0 && e.offsetHeight <= 8 && e.offsetWidth < LW * 0.6));
    const visible = c => !c.hasAttribute('data-vide') && getComputedStyle(c).display !== 'none' && getComputedStyle(c).position !== 'absolute';
    touches.forEach(p => {
      let vus = [...p.children].filter(visible);
      for (let k = 0; k < 3; k++) {
        vus.forEach((c, i) => {
          if (!separateur(c)) return;
          const avant = vus.slice(0, i).filter(v => visible(v) && !separateur(v));
          const apres = vus.slice(i + 1).filter(v => visible(v) && !separateur(v));
          const suivant = vus.slice(i + 1).find(visible);
          if (!avant.length || !apres.length || (suivant && separateur(suivant))) cacher(c);
        });
        vus = vus.filter(visible);
      }
      // bordure de séparation du premier ou du dernier élément restant
      if (vus.length) {
        const prem = vus[0], der = vus[vus.length - 1];
        if (prem.previousElementSibling && parseFloat(getComputedStyle(prem).borderLeftWidth) > 0) { prem.style.setProperty('border-left-width', '0', 'important'); prem.setAttribute('data-vide-b', ''); }
        if (der.nextElementSibling && parseFloat(getComputedStyle(der).borderRightWidth) > 0) { der.style.setProperty('border-right-width', '0', 'important'); der.setAttribute('data-vide-b', ''); }
      }
    });
  })();
  // Listes allongées (« Ajouter une ligne ») : les lignes se resserrent pour tenir dans la place prévue
  for (const li of (window.__listes || [])) {
    const groupes = [];
    document.querySelectorAll('#affiche *').forEach(p => {
      const par = {};
      for (const e of p.children) { const k = e.tagName + '.' + e.className; (par[k] = par[k] || []).push(e); }
      for (const g of Object.values(par)) if (g.length > li.base && g.length <= li.n) groupes.push(g);
    });
    for (const g of groupes) {
      const haut = () => g[g.length - 1].getBoundingClientRect().bottom - g[0].getBoundingClientRect().top;
      g.slice(li.base).forEach(e => e.style.display = 'none');
      const prevu = g[li.base - 1].getBoundingClientRect().bottom - g[0].getBoundingClientRect().top;
      g.slice(li.base).forEach(e => e.style.display = '');
      let z = 1;
      for (let k = 0; k < 4 && haut() > prevu + 2; k++) {
        z = Math.max(0.5, z * prevu / haut());
        g.forEach(e => e.style.zoom = z);
      }
    }
  }
  const debut = performance.now();
  for (const el of document.querySelectorAll('.fit')) {
    if (performance.now() - debut > 40000) break;  // gabarit démesuré : on n'y passe pas la journée
    if (el.hasAttribute('data-arc')) continue;  // texte en arc : déjà dessiné à sa taille
    let taille = parseFloat(getComputedStyle(el).fontSize);
    while ((el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1) && taille > 10 && performance.now() - debut < 40000) {
      taille -= 1;
      el.style.fontSize = taille + 'px';
    }
  }
  if (window.__pastilles) window.__pastilles();  // pastilles derrière les textes : recalculées après l'ajustement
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
            autres = os.path.join(DOSSIER_MODELES, nom, "formats.json")  # mises en page statut et carré
            if os.path.isfile(autres):
                with open(autres, encoding="utf-8") as f:
                    modeles[nom]["formats"] = json.load(f)
    return modeles


class Catalogue(dict):
    """Les modèles fournis, plus les modèles créés par les clients (cherchés seulement par leur identifiant)."""
    def get(self, cle, defaut=None):
        return super().get(cle) or MODELES_PERSO.get(cle, defaut)


MODELES_PERSO = {}
MODELES = Catalogue(charger_modeles())
gabarits_perso = creation.environnement(DOSSIER_MODELES)


POLICES = {
    "Anton": [("Anton-Regular.ttf", "400", "normal")],
    "Montserrat": [("Montserrat-VF.ttf", "100 900", "normal")],
    "Poppins": [("Poppins-Regular.ttf", "400", "normal"), ("Poppins-Medium.ttf", "500", "normal"),
                ("Poppins-Bold.ttf", "600 800", "normal")],
    "Playfair Display": [("PlayfairDisplay-900.woff2", "700 900", "normal"),
                         ("PlayfairDisplay-400-italic.woff2", "400", "italic")],
    "Caveat": [("Caveat-700.woff2", "700", "normal")],
    "Archivo Black": [("ArchivoBlack-Regular.ttf", "400", "normal")],
    "Lilita One": [("LilitaOne.woff2", "400", "normal")],
    "Great Vibes": [("GreatVibes.woff2", "400", "normal")],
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

def rogner_transparence(image):
    """Retire les bords transparents d'une image détourée, pour que le sujet remplisse sa place."""
    alpha = image.getchannel("A")
    if alpha.getextrema()[0] == 255:
        return image
    boite = alpha.point(lambda v: 255 if v > 24 else 0).getbbox()
    if not boite:
        return image
    l, h, r, b = boite
    if (r - l) * (b - h) > 0.97 * image.width * image.height:
        return image
    m = round(max(r - l, b - h) * 0.01)
    return image.crop((max(0, l - m), max(0, h - m), min(image.width, r + m), min(image.height, b + m)))


def preparer_photo(fichier, detourer=False):
    """Redresse et réduit la photo. Le détourage se fait avant, dans l'écran de retouche."""
    image = ImageOps.exif_transpose(securite.ouvrir_image(fichier.stream))
    # 1600 px suffit pour l'affiche en ×2 et garde le rendu rapide sur un petit serveur
    image.thumbnail((1600, 1600))
    image = image.convert("RGBA")
    image = rogner_transparence(image)
    tampon = io.BytesIO()
    if image.getchannel("A").getextrema()[0] == 255:
        # photo sans transparence : JPEG, bien plus léger pour le rendu
        image.convert("RGB").save(tampon, format="JPEG", quality=90)
        return "data:image/jpeg;base64," + base64.b64encode(tampon.getvalue()).decode()
    image.save(tampon, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(tampon.getvalue()).decode()


# ------------------------------------------------------------------ retouche des photos et logos
#
# DETOURAGE=1 active le détourage par IA (rembg). Il demande de la mémoire :
#   - isnet-general-use (par défaut, bon sur les cheveux) : ~1,3 Go -> offre Render Standard (2 Go)
#   - u2netp (léger, moins précis) : ~600 Mo
# Le modèle se choisit avec DETOURAGE_MODELE.

DETOURAGE_IA = os.environ.get("DETOURAGE") == "1"
MODELE_DETOURAGE = os.environ.get("DETOURAGE_MODELE", "isnet-general-use")
_rembg = {}
_verrou_rembg = threading.Lock()


def detourer_ia(image):
    from rembg import new_session, remove

    with _verrou_rembg:
        if "s" not in _rembg:
            _rembg["s"] = new_session(MODELE_DETOURAGE)
        return remove(image, session=_rembg["s"], post_process_mask=True)


def retirer_fond_uni(image, tolerance=38):
    """Retire un fond de couleur unie (souvent blanc) partant des bords : idéal pour les logos en JPG."""
    from PIL import ImageDraw

    image = image.convert("RGBA")
    l, h = image.size
    # déjà transparent sur les bords (PNG propre) : rien à retirer. Sans cette garde, les pixels
    # transparents (souvent noirs) se propageaient au texte noir du logo, qui disparaissait.
    coins = [image.getpixel(p)[3] for p in ((0, 0), (l - 1, 0), (0, h - 1), (l - 1, h - 1))]
    if min(coins) < 200:
        return image
    rgb = image.convert("RGB")
    cadre = Image.new("RGB", (l + 2, h + 2), rgb.getpixel((0, 0)))
    cadre.paste(rgb, (1, 1))
    # remplissage depuis le bord : tout ce qui ressemble à la couleur du coin devient transparent
    ImageDraw.floodfill(cadre, (0, 0), (255, 0, 255), thresh=tolerance)
    import numpy as np
    a = np.array(cadre)
    fond = (a[:, :, 0] == 255) & (a[:, :, 1] == 0) & (a[:, :, 2] == 255)
    fond = fond[1:-1, 1:-1]
    if fond.mean() > 0.92:
        # presque tout serait effacé (logo d'une seule couleur, ou fond qui touche le dessin) : on garde l'original
        return image
    alpha = np.array(image.split()[3])
    alpha[fond] = 0
    image.putalpha(Image.fromarray(alpha))
    return image


def rogner(image):
    image = image.convert("RGBA")
    boite = image.split()[3].point(lambda v: 255 if v > 12 else 0).getbbox()
    if boite:
        marge = int(max(image.size) * 0.02)
        x0, y0, x1, y1 = boite
        image = image.crop((max(0, x0 - marge), max(0, y0 - marge), min(image.width, x1 + marge), min(image.height, y1 + marge)))
    return image


def unicolore(image, couleur):
    image = image.convert("RGBA")
    plein = Image.new("RGBA", image.size, couleur)
    plein.putalpha(image.split()[3])
    return plein


def ameliorer(image):
    from PIL import ImageEnhance

    alpha = image.split()[3] if image.mode == "RGBA" else None
    rgb = ImageOps.autocontrast(image.convert("RGB"), cutoff=1)
    rgb = ImageEnhance.Color(rgb).enhance(1.08)
    rgb = ImageEnhance.Sharpness(rgb).enhance(1.15)
    rgb = rgb.convert("RGBA")
    if alpha:
        rgb.putalpha(alpha)
    return rgb


def agrandir(image, mini=700):
    if max(image.size) < mini:
        k = mini / max(image.size)
        image = image.resize((round(image.width * k), round(image.height * k)), Image.LANCZOS)
    return image


# ------------------------------------------------------------------ Claude
#
# Claude n'intervient qu'AVANT la création :
#   - /extraire : lire un message libre ou une ancienne affiche et ranger les infos ;
#   - /verifier : relire les infos et proposer des corrections (le client accepte ou refuse).
# La création de l'image (/generate) n'appelle jamais Claude : les retouches sont gratuites.

REGLES_FORMAT = (
    "- Numéros de téléphone au format +227 XX XX XX XX quand c'est un numéro nigérien.\n"
    "- Prix en FCFA avec une espace tous les trois chiffres (10 000 FCFA).\n"
)


def claude_disponible():
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def appeler_claude(consignes, contenu, outil, max_tokens=1500, modele=None, delai=45):
    import anthropic

    comptes.compter_ia()  # plafond quotidien de tous les appels payants
    client = anthropic.Anthropic(timeout=delai, max_retries=1)
    nom = modele or MODELE_CLAUDE
    messages = [{"role": "user", "content": contenu}]
    # Certains modèles (ex. Sonnet récents) refusent l'outil imposé : on leur demande alors de l'appeler
    # eux-mêmes (« auto »), avec une consigne explicite, et on relance une fois s'ils répondent en texte.
    for essai in range(3):
        auto = nom in _MODELES_OUTIL_AUTO
        try:
            reponse = client.messages.create(
                model=nom, max_tokens=max_tokens, tools=[outil], messages=messages,
                system=consignes + (f"\n\nRéponds uniquement en appelant l'outil « {outil['name']} », sans texte autour." if auto else ""),
                tool_choice={"type": "auto"} if auto else {"type": "tool", "name": outil["name"]},
            )
        except anthropic.BadRequestError as e:
            if not auto and "tool_choice" in str(e):
                _MODELES_OUTIL_AUTO.add(nom)
                continue
            raise
        journal(f"Claude ({outil['name']}, {nom}) : {reponse.usage.input_tokens} jetons lus, {reponse.usage.output_tokens} écrits")
        bloc = next((b for b in reponse.content if b.type == "tool_use"), None)
        if bloc:
            return bloc.input
        messages = messages + [{"role": "assistant", "content": reponse.content},
                               {"role": "user", "content": f"Appelle maintenant l'outil « {outil['name']} » avec le résultat complet."}]
    raise ValueError("Claude n'a pas renvoyé de résultat exploitable.")


_MODELES_OUTIL_AUTO = set()


def zones(modele):
    return {ch["cle"]: {"role": ch["label"], "max": ch["max"], "obligatoire": bool(ch.get("requis"))}
            for ch in modele["champs"]}


def manquants(modele, textes):
    return [ch["cle"] for ch in modele["champs"] if ch.get("requis") and not textes.get(ch["cle"], "").strip()]


def verifier_textes(modele, textes, precisions):
    """Diagnostic avant création. Ne modifie rien : renvoie des propositions."""
    cles = [ch["cle"] for ch in modele["champs"]]
    outil = {
        "name": "diagnostic",
        "description": "Diagnostic des informations d'une affiche avant sa création.",
        "input_schema": {
            "type": "object",
            "properties": {
                "corrections": {
                    "type": "array",
                    "description": "Seulement les zones qui ont besoin d'être corrigées. Liste vide si tout est bon.",
                    "items": {"type": "object", "properties": {
                        "cle": {"type": "string", "enum": cles},
                        "proposition": {"type": "string", "description": "Le texte corrigé complet pour cette zone"},
                        "type": {"type": "string", "enum": ["orthographe", "longueur", "format", "clarte"]},
                        "raison": {"type": "string", "description": "Une phrase courte pour le client"},
                    }, "required": ["cle", "proposition", "type", "raison"]},
                },
                "alertes": {
                    "type": "array",
                    "description": "Problèmes que le client doit trancher lui-même. Liste vide si rien.",
                    "items": {"type": "object", "properties": {
                        "type": {"type": "string", "enum": ["date", "modele", "coherence", "autre"]},
                        "message": {"type": "string"},
                        "cle": {"type": "string", "description": "La zone concernée, si une seule"},
                    }, "required": ["type", "message"]},
                },
                "ambiance": {"type": "object", "description": "Ambiance visuelle (lumières, ombres, éléments décoratifs) adaptée au sujet.",
                    "properties": {
                        "conseil": {"type": "string", "enum": list(AMBIANCES)},
                        "elements": {"type": "string", "enum": list(ELEMENTS), "description": "Éléments décoratifs conseillés"},
                        "raison": {"type": "string", "description": "Une phrase courte pour le client"},
                        "deconseillees": {"type": "array", "items": {"type": "string", "enum": list(AMBIANCES)}},
                        "elements_deconseilles": {"type": "array", "items": {"type": "string", "enum": list(ELEMENTS)}},
                        "pourquoi_deconseille": {"type": "string", "description": "Une phrase courte, si une ambiance ou un élément est déconseillé"},
                    }, "required": ["conseil", "elements", "raison", "deconseillees", "elements_deconseilles"]},
                "couleur_principale": {"type": "string", "description": "#RRGGBB"},
                "couleur_accent": {"type": "string", "description": "#RRGGBB"},
            },
            "required": ["corrections", "alertes", "ambiance", "couleur_principale", "couleur_accent"],
        },
    }
    consignes = (
        "Tu relis les informations d'une affiche publicitaire au Niger, en français, AVANT sa création.\n"
        "Tu ne réécris pas tout : tu proposes seulement les corrections utiles, zone par zone.\n"
        "- Ne change aucun fait : noms, dates, prix, numéros, lieux restent ceux du client.\n"
        "- Corrige l'orthographe, les accents, la ponctuation et les majuscules.\n"
        "- Le texte rapetisse tout seul pour tenir dans sa zone : ne propose une version plus courte que si le texte "
        "dépasse NETTEMENT la longueur conseillée (plus de 1,5 fois), et garde tout le sens.\n"
        + REGLES_FORMAT +
        "- Ne propose rien pour une zone vide.\n"
        "- Alerte « date » si le jour de la semaine ne correspond pas à la date, ou si la date est passée "
        f"(nous sommes le {time.strftime('%d/%m/%Y')}).\n"
        "- Alerte « coherence » pour un prix promo plus cher que l'ancien, un horaire impossible, etc.\n"
        "- Un modèle sert à TOUS les secteurs : le client l'utilise de façon créative (un modèle « formation » pour une boutique, "
        "un modèle « beauté » pour une agence…). Ne propose JAMAIS un autre modèle et ne fais aucune alerte sur le choix du modèle. "
        "Le seul cas : un sujet grave (deuil, décès, maladie) sur un modèle festif, alerte « modele » en une phrase, sans insister.\n"
        "- Ambiance : choisis l'ambiance qui sert le message. naturel = sobre ; lumineux = chaleureux, accueillant ; "
        "contraste = fort, sérieux, sport, chantier ; festif = fête, promo, anniversaire ; premium = haut de gamme, formation payante, beauté. "
        "Déconseille ce qui jure avec le sujet (confettis ou festif pour un deuil, une annonce officielle, la santé grave ; "
        "étincelles pour un communiqué administratif), et explique pourquoi en une phrase.\n"
        "- Couleurs : garde celles par défaut, sauf si le client donne ses couleurs ou sa marque.\n"
        "- Écris les raisons et les alertes en phrases courtes et simples, en vouvoyant le client."
    )
    demande = {
        "modele": modele["nom"], "usage_du_modele": modele["description"], "zones": zones(modele),
        "saisie_du_client": {k: v for k, v in textes.items() if v}, "precisions_du_client": precisions,
        "couleurs_par_defaut": modele["couleurs"],
    }
    r = appeler_claude(consignes, json.dumps(demande, ensure_ascii=False), outil)

    maxi = {ch["cle"]: ch["max"] for ch in modele["champs"]}
    corrections = []
    for c in r.get("corrections", [])[:20]:
        cle, prop = c.get("cle"), str(c.get("proposition", "")).strip()
        if cle in maxi and prop and prop != textes.get(cle, "").strip() and textes.get(cle, "").strip():
            corrections.append({"cle": cle, "avant": textes[cle], "proposition": prop[: maxi[cle] + 10],
                                "type": c.get("type", "orthographe"), "raison": str(c.get("raison", ""))[:200]})
    alertes = [{"type": a.get("type", "autre"), "message": str(a.get("message", ""))[:300], "cle": a.get("cle")}
               for a in r.get("alertes", [])[:6] if a.get("message")]
    couleurs = dict(modele["couleurs"])
    for cle, nom in (("couleur_principale", "principale"), ("couleur_accent", "accent")):
        v = str(r.get(cle, ""))
        if len(v) == 7 and v.startswith("#"):
            couleurs[nom] = v
    a = r.get("ambiance") or {}
    ambiance = {
        "conseil": a.get("conseil") if a.get("conseil") in AMBIANCES else "naturel",
        "elements": a.get("elements") if a.get("elements") in ELEMENTS else "aucun",
        "raison": str(a.get("raison", ""))[:200],
        "deconseillees": [x for x in a.get("deconseillees") or [] if x in AMBIANCES],
        "elements_deconseilles": [x for x in a.get("elements_deconseilles") or [] if x in ELEMENTS],
        "pourquoi": str(a.get("pourquoi_deconseille", ""))[:200],
    }
    return {"corrections": corrections, "alertes": alertes, "couleurs": couleurs, "ambiance": ambiance}


def extraire_infos(modele, texte=None, image_b64=None):
    """Lit un message libre ou une ancienne affiche et range les infos dans les zones du modèle."""
    proprietes = {ch["cle"]: {"type": "string", "description": f"{ch['label']} ({ch['max']} caractères max)"}
                  for ch in modele["champs"]}
    outil = {
        "name": "extraction",
        "description": "Range les informations trouvées dans les zones du modèle d'affiche.",
        "input_schema": {"type": "object", "properties": {
            "valeurs": {"type": "object", "properties": proprietes,
                        "description": "Seulement les zones dont l'information a été trouvée."},
            "remarques": {"type": "array", "items": {"type": "string"},
                          "description": "Ce qu'il faut signaler au client (info illisible, date passée…)."},
        }, "required": ["valeurs", "remarques"]},
    }
    consignes = (
        "Tu aides un client au Niger à préparer une affiche. "
        + ("Tu lis une ancienne affiche (image) " if image_b64 else "Tu lis un message libre ")
        + "et tu ranges chaque information dans la zone qui lui correspond.\n"
        "- Recopie les informations telles qu'elles sont : n'invente rien, ne complète rien.\n"
        "- Une information introuvable ou illisible n'apparaît pas dans « valeurs ».\n"
        "- Respecte la longueur maximale de chaque zone ; découpe un titre sur plusieurs zones si le modèle le demande.\n"
        + REGLES_FORMAT +
        f"- Nous sommes le {time.strftime('%d/%m/%Y')} : signale dans « remarques » une date déjà passée."
    )
    entete = json.dumps({"modele": modele["nom"], "usage_du_modele": modele["description"], "zones": zones(modele)},
                        ensure_ascii=False)
    if image_b64:
        contenu = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image_b64}},
                   {"type": "text", "text": entete}]
    else:
        contenu = entete + "\n\nMessage du client :\n" + texte
    r = appeler_claude(consignes, contenu, outil)
    maxi = {ch["cle"]: ch["max"] for ch in modele["champs"]}
    valeurs = {k: str(v).strip()[: maxi[k] + 10] for k, v in (r.get("valeurs") or {}).items() if k in maxi and str(v).strip()}
    return {"valeurs": valeurs, "remarques": [str(x)[:200] for x in r.get("remarques", [])[:5]]}


# ------------------------------------------------------------------ rendu

def css_polices_url(familles):
    """Mêmes polices, chargées par adresse (le navigateur les garde en cache) : pour l'aperçu en direct."""
    css = []
    for famille in familles:
        for fichier, poids, style in POLICES[famille]:
            fmt = "woff2" if fichier.endswith(".woff2") else "truetype"
            css.append(f"@font-face{{font-family:'{famille}';font-weight:{poids};font-style:{style};"
                       f"src:url(/static/fonts/{fichier}) format('{fmt}');}}")
    return "\n".join(css)


def _melange(c1, c2, t):
    """Couleur #RRGGBB : t de c1 et (1 - t) de c2."""
    try:
        a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
        b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    except (TypeError, ValueError):
        return c1
    return "#" + "".join(f"{round(x * t + y * (1 - t)):02X}" for x, y in zip(a, b))


def motif_repli(couleurs, genre, cle=""):
    """Image de remplacement quand une photo manque : « motif » (fond plein aux couleurs de l'affiche)
    ou « decor » (anneaux et points transparents, pour les emplacements de photo détourée)."""
    p = couleurs.get("principale", "#1E3A8A")
    a = couleurs.get("accent", "#F2B01E")
    n = sum(ord(ch) for ch in cle) % 4
    if genre == "decor":
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000">'
               f'<circle cx="500" cy="540" r="330" fill="{a}" fill-opacity=".16"/>'
               f'<circle cx="500" cy="540" r="250" fill="none" stroke="{a}" stroke-width="18" stroke-opacity=".6"/>'
               f'<circle cx="500" cy="540" r="410" fill="none" stroke="{a}" stroke-width="7" stroke-opacity=".45" stroke-dasharray="2 26" stroke-linecap="round"/>'
               + "".join(f'<path transform="translate({x} {y}) scale({k})" d="M0 -40 C6 -8 8 -6 40 0 C8 6 6 8 0 40 C-6 8 -8 6 -40 0 C-8 -6 -6 -8 0 -40Z" fill="{a}" fill-opacity=".85"/>'
                         for x, y, k in ((230, 260, 1), (790, 330, .7), (760, 800, .9), (250, 820, .55)))
               + '</svg>')
    else:
        x1, y1, x2, y2 = ((0, 0, 1, 1), (1, 0, 0, 1), (0, 1, 1, 0), (0, 0, 0, 1))[n]
        cx, cy = ((780, 200), (220, 220), (760, 760), (240, 780))[n]
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" preserveAspectRatio="xMidYMid slice">'
               f'<defs><linearGradient id="g" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"><stop offset="0" stop-color="{p}"/>'
               f'<stop offset="1" stop-color="{_melange(a, p, .7)}"/></linearGradient>'
               f'<pattern id="t" width="44" height="44" patternUnits="userSpaceOnUse"><circle cx="6" cy="6" r="2.4" fill="#fff" fill-opacity=".2"/></pattern></defs>'
               f'<rect width="1000" height="1000" fill="{p}"/><rect width="1000" height="1000" fill="url(#g)"/>'
               f'<circle cx="{cx}" cy="{cy}" r="320" fill="#fff" fill-opacity=".1"/>'
               f'<circle cx="{1000 - cx}" cy="{1000 - cy}" r="380" fill="#000" fill-opacity=".09"/>'
               f'<circle cx="500" cy="500" r="220" fill="none" stroke="#fff" stroke-opacity=".24" stroke-width="16"/>'
               f'<circle cx="500" cy="500" r="320" fill="none" stroke="#fff" stroke-opacity=".12" stroke-width="6"/>'
               f'<rect width="1000" height="1000" fill="url(#t)"/></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


DOSSIER_DRAPEAUX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "drapeaux")


def drapeau_uri(code):
    """Drapeau d'un pays (code ISO à 2 lettres, flag-icons, licence MIT) en image intégrée ; vide si inconnu."""
    code = str(code or "").strip().lower()
    if not re.fullmatch(r"[a-z]{2}(-[a-z]{2,4})?", code):
        return ""
    chemin = os.path.join(DOSSIER_DRAPEAUX, code + ".svg")
    if not os.path.isfile(chemin):
        return ""
    with open(chemin, "rb") as f:
        return "data:image/svg+xml;base64," + base64.b64encode(f.read()).decode()


def photos_avec_repli(modele, photos, couleurs):
    """Complète les emplacements prévus avec un repli (« repli » dans modele.json) quand la photo manque."""
    manquent = [ph for ph in modele.get("photos", []) if ph.get("repli") and not photos.get(ph["cle"])]
    if not manquent:
        return photos
    photos = dict(photos)
    for ph in manquent:
        photos[ph["cle"]] = motif_repli(couleurs or modele.get("couleurs") or {}, ph["repli"], ph["cle"])
    return photos


_RE_MEV = re.compile(r"(?:colorer|gras|ligne_accent)\(\s*t(?:\.(\w+)|\[\s*'(\w+)'\s*(~\s*\w+\s*(?:~\s*'(\w*)')?)?|\[\s*(\w+)\s*\])")
_RE_POUR = re.compile(r"for\s+(\w+)\s+in\s+\(([^)]*)\)")
_RE_COMMUN = re.compile(r"""(?:include|import)\s+["'](_commun/[\w.]+)["']""")
_RE_MACRO = re.compile(r"{%-?\s*macro\s+(\w+)\(([^)]*)\)\s*-?%}(.*?){%-?\s*endmacro", re.S)


@lru_cache(maxsize=512)
def _cles_mev_source(source):
    """Zones dont le *texte entre astérisques* est mis en valeur dans ce gabarit : (clés, préfixes de clés)."""
    communs = ""
    for chemin in sorted(set(_RE_COMMUN.findall(source))):
        try:
            communs += open(os.path.join(DOSSIER_MODELES, chemin), encoding="utf-8").read()
        except OSError:
            pass
    tout = source + communs
    cles, prefixes = set(), set()
    pour = {v: re.findall(r"'(\w+)'", liste) for v, liste in _RE_POUR.findall(tout)}
    for cle, cle2, tilde, suffixe, var in _RE_MEV.findall(tout):
        if cle:
            cles.add(cle)
        elif cle2:
            if tilde:
                prefixes.add((cle2, suffixe))  # ex. t['pass_' ~ i ~ '_nom'] → (« pass_ », « _nom »)
            else:
                cles.add(cle2)
        elif var:
            cles.update(pour.get(var, []))
    # macros communes qui mettent en valeur leur premier paramètre (ex. k.partenaire(t.partenaire, …))
    for nom, params, corps in _RE_MACRO.findall(communs):
        premier = (params.split(",")[0].split("=")[0]).strip()
        if premier and re.search(r"(?:colorer|gras)\(\s*%s\b" % re.escape(premier), corps):
            for cle, cle2 in re.findall(r"\b%s\(\s*t(?:\.(\w+)|\[\s*'(\w+)')" % re.escape(nom), source):
                cles.add(cle or cle2)
    return frozenset(cles), frozenset(prefixes)


def cles_mise_en_valeur(modele):
    try:
        source = modele["gabarit"] if modele.get("perso") else \
            gabarits.loader.get_source(gabarits, f"{modele['id']}/gabarit.html")[0]
    except Exception:
        return frozenset(), frozenset()
    return _cles_mev_source(source)


def zone_mise_en_valeur(modele, cle):
    cles, prefixes = cles_mise_en_valeur(modele)
    return cle in cles or any(cle.startswith(p) and cle.endswith(sfx) for p, sfx in prefixes)


def sans_asterisques_inutiles(modele, textes):
    """Retire les * des zones qui ne savent pas les mettre en valeur (sinon ils s'affichent tels quels)."""
    if not any(isinstance(v, str) and "*" in v for v in textes.values()):
        return textes
    return {k: (v.replace("*", "") if isinstance(v, str) and "*" in v and not zone_mise_en_valeur(modele, k) else v)
            for k, v in textes.items()}


def html_affiche(modele, textes, photos, couleurs, apercu=False, polices_par_url=False):
    textes = sans_asterisques_inutiles(modele, textes)
    if modele.get("perso"):
        return html_perso(modele, textes, photos_avec_repli(modele, photos, couleurs), couleurs, apercu, polices_par_url)
    gabarit = gabarits.get_template(f"{modele['id']}/gabarit.html")
    familles = tuple(modele.get("polices", ["Anton", "Montserrat", "Poppins"]))
    listes = []
    for li in modele.get("listes") or []:
        n = min(li["max"], _numero_max(textes, li["prefixe"], li["suffixes"]))
        if n > li["base"]:
            listes.append({"n": n, "base": li["base"]})

    def liste(prefixe, n, suffixe=""):
        """Numéros à afficher pour une liste : ceux du modèle, plus les lignes ajoutées."""
        return range(1, max(n, _numero_max(textes, prefixe, [suffixe])) + 1)

    photos = photos_avec_repli(modele, photos, couleurs)
    html = gabarit.render(
        t=textes, p=photos, c=couleurs, liste=liste,
        polices=css_polices_url(familles) if polices_par_url else css_polices(familles),
        silhouette=SILHOUETTE, apercu=apercu,
    )
    if listes:
        html = html.replace("</body>", f"<script>window.__listes={json.dumps(listes)}</script></body>", 1)
    return html


def html_perso(modele, textes, photos, couleurs, apercu=False, polices_par_url=False):
    """Modèle fourni par un visiteur (ou écrit par l'IA) : rempli dans un Jinja borné, puis nettoyé par la liste blanche
    du connecteur. Le nettoyage se fait APRÈS le remplissage : rien de fabriqué par le gabarit ne lui échappe."""
    brut = creation.remplir_perso(
        gabarits_perso, modele["gabarit"], t=textes, c=couleurs, apercu=apercu, polices="",
        p={k: "photo:" + k for k, v in photos.items() if v}, silhouette="photo:zz-silhouette",
        liste=lambda prefixe, n, suffixe="": range(1, max(int(n), _numero_max(textes, prefixe, [suffixe])) + 1))
    images = {**{k: v for k, v in photos.items() if v}, "zz-silhouette": SILHOUETTE}
    corps, attributs = connecteur.nettoyer_page(brut, images)
    familles = tuple(modele.get("polices", ["Anton", "Montserrat", "Poppins"]))
    return ('<!DOCTYPE html><html lang="fr"><head><meta charset="UTF-8"><style>'
            + (css_polices_url(familles) if polices_par_url else css_polices(familles))
            + f"</style></head><body{attributs}>" + corps + "</body></html>")


def ajouter_polices(html, modele, familles, par_url=False):
    """Charge les polices choisies dans l'éditeur que le modèle n'a pas déjà."""
    en_plus = tuple(sorted(f for f in familles if f in POLICES and f not in modele.get("polices", [])))
    if not en_plus:
        return html
    css = css_polices_url(en_plus) if par_url else css_polices(en_plus)
    return html.replace("</head>", f"<style>{css}</style></head>", 1)


def journal(message):
    print(f"[affiche] {message}", flush=True)


class Rendeur:
    """
    Un seul navigateur Chromium, lancé une fois et gardé ouvert dans son propre fil.
    Sur le serveur gratuit, lancer Chromium prend ~25 s : on ne le paie qu'au démarrage.
    """

    def __init__(self):
        self.taches = queue.Queue()
        self.garde = securite.ChienDeGarde()
        self.pw = self.nav = None
        self.video_en_cours = False
        threading.Thread(target=self._boucle, daemon=True).start()

    def _lancer(self, pw):
        debut = time.time()
        nav = pw.chromium.launch(
            args=securite.ARGS_NAVIGATEUR + [self.garde.marque],
            timeout=90000,
        )
        journal(f"navigateur lancé en {time.time() - debut:.1f} s")
        return nav

    def _boucle(self):
        from playwright.sync_api import sync_playwright

        self.pw = sync_playwright().start()
        while True:
            tache = self.taches.get()
            if tache is None:  # préchauffage
                try:
                    if not (self.nav and self.nav.is_connected()):
                        self.nav = self._lancer(self.pw)
                except Exception as e:
                    journal(f"préchauffage impossible : {e}")
            elif callable(tache[0]):
                self._video(*tache)
            else:
                self._affiche(tache)

    def _fermer(self):
        try:
            self.nav.close()
        except Exception:
            pass
        self.nav = None

    def _video(self, images, delai, fini):
        """Fabrique une vidéo ; entre deux images, sert les affiches demandées."""
        minuteur = None
        self.video_en_cours = True
        try:
            if not (self.nav and self.nav.is_connected()):
                self.nav = self._lancer(self.pw)
            minuteur = self.garde.surveiller(delai)  # une vidéo bloquée ne doit pas arrêter la file
            suite = images(self.nav)
            try:
                for _ in suite:
                    while not self.taches.empty():
                        tache = self.taches.get()
                        if tache is not None:  # une seule vidéo à la fois (videos._une_a_la_fois)
                            self._affiche(tache)
            finally:
                suite.close()
            fini["ok"] = True
        except Exception as e:
            fini["erreur"] = e
            self._fermer()
        finally:
            self.video_en_cours = False
            if minuteur:
                minuteur.cancel()
            fini["evt"].set()

    def _affiche(self, tache):
        html, largeur, hauteur, chemin, echelle, fini = tache
        minuteur = None
        try:
            if not (self.nav and self.nav.is_connected()):
                self.nav = self._lancer(self.pw)
            debut = time.time()
            minuteur = self.garde.surveiller()  # rendu bloqué : le navigateur est tué, la file continue
            # l'affiche est autonome : aucun accès réseau pendant le rendu
            page = securite.nouvelle_page(self.nav, largeur, hauteur, echelle)
            try:
                page.set_default_timeout(90000)
                page.set_content(html, wait_until="load")
                page.evaluate("document.fonts.ready")
                page.evaluate(SCRIPT_AJUSTEMENT)
                # logos posés sur un produit : redessinés après l'ajustement, on attend leurs images
                page.evaluate("(async()=>{const R=window.__ppR;if(R&&window.__retouches&&Object.values(R).some(r=>r&&r.pp))window.__retouches(R);if(window.__ppPret)await window.__ppPret();})()")
                boite = page.locator("#affiche").bounding_box()
                if not boite or boite["width"] > 2 * largeur or boite["height"] > 2 * hauteur:
                    raise ValueError("affiche hors format")
                jpeg = chemin.endswith(".jpg")
                page.locator("#affiche").screenshot(
                    path=chemin, type="jpeg" if jpeg else "png", **({"quality": 92} if jpeg else {}))
                if fini.get("apres"):  # lecture de la page rendue (éléments modifiables…), après la capture
                    try:
                        for js in fini.get("avant_apres") or []:
                            page.add_script_tag(content=js)
                        fini["resultat"] = page.evaluate(fini["apres"])
                    except Exception as e:
                        journal(f"lecture après rendu impossible : {e}")
            finally:
                page.context.close()
            journal(f"image prête en {time.time() - debut:.1f} s")
            fini["ok"] = True
        except Exception as e:
            fini["erreur"] = e
            if not self.video_en_cours:  # sinon la vidéo en cours serait perdue
                self._fermer()
        finally:
            if minuteur:
                minuteur.cancel()
            fini["evt"].set()

    def prechauffer(self):
        self.taches.put(None)

    def video(self, images, delai):
        """Fabrique une vidéo dans ce navigateur ; « images » reçoit le navigateur et rend la main après chaque image."""
        fini = {"evt": threading.Event()}
        self.taches.put((images, delai, fini))
        fini["evt"].wait()
        if "erreur" in fini:
            raise fini["erreur"]

    def rendre(self, html, largeur, hauteur, chemin, echelle=2, delai=140, apres=None, avant_apres=None):
        fini = {"evt": threading.Event(), "apres": apres, "avant_apres": avant_apres}
        self.taches.put((html, largeur, hauteur, chemin, echelle, fini))
        if not fini["evt"].wait(delai):
            raise RuntimeError("Le serveur est trop lent en ce moment, réessaie dans une minute.")
        if "erreur" in fini:
            raise fini["erreur"]
        return fini.get("resultat")


_rendeur = {}


def rendeur():
    if "r" not in _rendeur:
        _rendeur["r"] = Rendeur()
    return _rendeur["r"]


def rendre_png(html, largeur, hauteur, chemin, echelle=2, apres=None, avant_apres=None):
    """Rend l'affiche en image ; si « apres » est donné (fonction JavaScript), renvoie son résultat lu sur la page rendue."""
    return rendeur().rendre(html, largeur, hauteur, chemin, echelle, apres=apres, avant_apres=avant_apres)


# ------------------------------------------------------------------ routes

if os.environ.get("PRECHAUFFAGE", "1") == "1" and "--apercus" not in sys.argv:
    _rendeur["r"] = Rendeur()
    _rendeur["r"].prechauffer()
    renforce.prechauffer()


def _version_appli():
    """Version des fichiers du site : change à chaque déploiement, pour que les téléphones
    (et le service worker) prennent toujours les scripts à jour."""
    v = (os.environ.get("RENDER_GIT_COMMIT") or "")[:10]
    if v:
        return v
    import hashlib
    h = hashlib.sha1()
    racine = os.path.join(app.root_path, "static", "js")
    for d, _, fs in sorted(os.walk(racine)):
        for f in sorted(fs):
            try:
                st = os.stat(os.path.join(d, f)); h.update(f"{f}:{st.st_size}:{int(st.st_mtime)}".encode())
            except OSError:
                pass
    try:
        h.update(str(int(os.stat(os.path.join(app.root_path, "templates", "index.html")).st_mtime)).encode())
    except OSError:
        pass
    return h.hexdigest()[:10]


VERSION_APPLI = _version_appli()


@app.context_processor
def _contexte_version():
    return {"version": VERSION_APPLI}


@app.route("/")
def index():
    rep = make_response(render_template("index.html", pilote=comptes.PILOTE))
    rep.headers["Cache-Control"] = "no-cache"
    return rep


@lru_cache(maxsize=None)
def _date_vignette(id_modele):
    """Empreinte de la vignette : une image refaite est rechargée par les téléphones."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "modeles", "v", id_modele + ".webp"), "rb") as f:
            return format(zlib.crc32(f.read()), "x")
    except OSError:
        return "0"


def infos_modele(m):
    return {
        "id": m["id"], "nom": m["nom"], "categorie": m["categorie"], "domaine": m.get("domaine", ""),
        "description": m["description"], "champs": m["champs"], "photos": m["photos"],
        "etapes": m.get("etapes") or [{"titre": "Vos informations",
                                       "champs": [c["cle"] for c in m["champs"]],
                                       "photos": [p["cle"] for p in m["photos"]]}],
        "couleurs": m["couleurs"], "largeur": m["largeur"], "hauteur": m["hauteur"],
        "listes": m.get("listes", []),
        "apercu": f"/static/modeles/{m['id']}.png",
        "vignette": f"/static/modeles/v/{m['id']}.webp?v={_date_vignette(m['id'])}",
        "nouveau": bool(m.get("nouveau")), "formats": sorted(m.get("formats") or {}),
    }


@app.route("/modeles")
def liste_modeles():
    # Les domaines les plus fournis d'abord, puis les modèles par nom
    from collections import Counter
    nb = Counter(m.get("domaine", "") for m in MODELES.values())
    ordre = sorted(MODELES.values(), key=lambda m: (-nb[m.get("domaine", "")], m.get("domaine", ""), m["nom"]))
    return jsonify([infos_modele(m) for m in ordre])


def _numero_max(source, prefixe, suffixes):
    """Plus grand numéro rempli d'une liste dans les textes reçus (ex. service_6_titre → 6)."""
    mx = 0
    for cle, v in (source or {}).items():
        for suf in suffixes:
            m = re.fullmatch(re.escape(prefixe) + r"(\d{1,2})" + re.escape(suf), str(cle))
            if m and str(v or "").strip():
                mx = max(mx, int(m.group(1)))
    return mx


def etendre(modele, source=None, tout=False):
    """Ajoute à la fiche les lignes de liste en plus (« Ajouter une ligne »), jusqu'au maximum du modèle."""
    if not modele or not modele.get("listes"):
        return modele
    champs = list(modele["champs"])
    for li in modele["listes"]:
        base, maxi = li["base"], li["max"]
        n = maxi if tout else min(maxi, _numero_max(source, li["prefixe"], li["suffixes"]))
        for i in range(base + 1, n + 1):
            for suf in li["suffixes"]:
                ref = next((c for c in modele["champs"] if c["cle"] == f"{li['prefixe']}{base}{suf}"), None)
                if not ref:
                    continue
                champs.append({**{k: v for k, v in ref.items() if k != "requis"}, "cle": f"{li['prefixe']}{i}{suf}",
                               "label": re.sub(rf"\b{base}\b", str(i), ref["label"], count=1), "exemple": ""})
    return {**modele, "champs": champs}


def lire_textes(modele, source):
    return {ch["cle"]: str(source.get(ch["cle"], "") or "").strip()[:400] for ch in modele["champs"]}


@app.route("/apercu", methods=["POST"])
def apercu():
    """Aperçu en direct : le gabarit rempli, en HTML, sans Claude ni image."""
    d = request.get_json(silent=True) or {}
    modele = etendre(MODELES.get(d.get("modele", "")), d.get("textes"))
    if not modele:
        return "Modèle inconnu", 400
    textes = lire_textes(modele, d.get("textes") or {})
    for ch in modele["champs"]:  # zones vides : on montre l'exemple en attendant
        if not textes[ch["cle"]] and ch.get("requis"):
            textes[ch["cle"]] = ch["exemple"]
    photos = {c: f"__PHOTO_{c}__" for c in d.get("photos") or [] if c in {p["cle"] for p in modele["photos"]}}
    recues = d.get("couleurs") if isinstance(d.get("couleurs"), dict) else {}
    couleurs = {**modele["couleurs"], **{k: v for k, v in recues.items() if re.fullmatch(r"#[0-9a-fA-F]{6}", str(v))}}
    html = html_affiche(modele, textes, photos, couleurs, apercu=True, polices_par_url=True)
    html = appliquer_effets(html, lire_effets(d.get("effets")), modele["largeur"], modele["hauteur"])
    calques = lire_calques(d.get("calques"))
    html = appliquer_calques(html, calques, {f"calque_{c['n']}": f"__PHOTO_calque_{c['n']}__" for c in calques},
                             modele["largeur"], modele["hauteur"])
    retouches = lire_retouches(d.get("retouches"))
    # aperçu : toutes les polices de l'éditeur, pour essayer une police sans recharger
    html = ajouter_polices(html, modele, set(POLICES_EDITEUR), par_url=True)
    html = appliquer_retouches(html, retouches, toujours=True)
    script = ("<script>document.fonts.ready.then(()=>{(" + SCRIPT_AJUSTEMENT.strip() + ")();"
              "parent.postMessage('apercu-pret','*')});</script>")
    return html.replace("</body>", script + "</body>")


# ------------------------------------------------------------------ images par IA (Gemini), supervisées par Claude
#
# Gemini crée ou retouche une image ; Claude écrit la consigne (le « prompt ») en arrière-plan,
# à partir du modèle d'affiche, de la place de la photo et des textes, et refuse ce qui n'est pas permis.
# Activé si OPENROUTER_API_KEY (prioritaire) ou GEMINI_API_KEY est présente. Coût : quelques centimes par image, d'où des limites.

GEMINI_CLE = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODELE = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image-preview")
OPENROUTER_CLE = os.environ.get("OPENROUTER_API_KEY", "").strip()
OPENROUTER_MODELE = os.environ.get("OPENROUTER_IMAGE_MODEL", "google/gemini-nano-banana-3")
IA_IMAGE_OK = bool(OPENROUTER_CLE or GEMINI_CLE)
IA_IMAGES_PAR_JOUR = int(os.environ.get("IA_IMAGES_PAR_JOUR", "8"))   # par appareil
IA_IMAGES_TOTAL_JOUR = int(os.environ.get("IA_IMAGES_TOTAL_JOUR", "40"))   # tous visiteurs confondus : protège le solde
_quota_ia = {}
FORMATS_GEMINI = {"1:1": 1, "2:3": 2 / 3, "3:2": 1.5, "3:4": .75, "4:3": 4 / 3, "4:5": .8, "5:4": 1.25, "9:16": 9 / 16, "16:9": 16 / 9}

ACTIONS_IA = {
    "creer": "Créer l'image qui manque (personne d'illustration, produit générique, décor ou objet)",
    "nettete": "Rendre nette une photo floue ou trop petite, sans rien changer à son contenu",
    "angle": "Montrer le même sujet sous un autre angle ou une autre position",
    "decor": "Remplacer ou nettoyer l'arrière-plan de la photo",
    "effacer": "Effacer de la photo l'objet, la personne ou la tache indiqués par le client, et reconstituer le fond derrière",
}

CONSIGNES_IA = """Tu supervises un générateur d'images (Gemini) pour un outil d'affiches au Niger.
Tu écris en anglais la consigne envoyée au générateur, précise et visuelle, adaptée à la place de l'image sur l'affiche.
Règles absolues :
- Jamais de texte, de lettres, de chiffres, de logo ni de marque dans l'image (les textes sont posés par l'affiche).
- Jamais le visage d'une personne réelle ou nommée, jamais une fausse photo présentée comme un vrai client, un vrai témoignage ou une vraie personne de l'entreprise. Une personne créée est une illustration anonyme.
- Jamais d'enfant créé de toutes pièces ; pour une retouche d'une photo d'enfant fournie, seulement netteté ou lumière.
- Rien de sexuel, violent, politique partisan, ni de faux document officiel.
- Effacer (effacer) : retirer seulement ce que le client désigne et garder tout le reste identique ; refuser de retirer une marque de propriété (filigrane, signature d'un photographe, logo d'un tiers) ou des informations qui tromperaient l'acheteur (défaut d'un produit, mention légale).
- Retouche d'une photo fournie (nettete, angle, decor, effacer) : garder le sujet fidèle (mêmes traits, mêmes couleurs, même forme et même design du produit) ; ne pas l'embellir de façon trompeuse.
- Si l'image doit être détourée ensuite, demander un fond blanc uni, bien éclairé, sans ombre au sol.
- Cadrage : le sujet doit remplir la place. Une personne se cadre de la tête à la taille (waist-up), centrée, jamais en pied, sauf si le client le demande ; un produit se montre entier et occupe presque toute l'image.
- Contexte local : personnes, tenues, lieux et produits plausibles au Niger et en Afrique de l'Ouest, sauf indication contraire.
Si la demande enfreint une règle, mets refus avec une phrase courte en français expliquant pourquoi et ce qui est possible à la place."""


def gemini_image(consigne, image=None, format_="1:1"):
    """Appelle Gemini et renvoie une image PIL."""
    import urllib.request

    parts = [{"text": consigne}]
    if image is not None:
        tampon = io.BytesIO()
        image.convert("RGB").save(tampon, format="JPEG", quality=92)
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(tampon.getvalue()).decode()}})
    corps = {"contents": [{"parts": parts}],
             "generationConfig": {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {"aspectRatio": format_}}}
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODELE}:generateContent",
        data=json.dumps(corps).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": GEMINI_CLE})
    with urllib.request.urlopen(req, timeout=110) as r:
        rep = json.loads(r.read())
    for cand in rep.get("candidates", []):
        for part in (cand.get("content") or {}).get("parts", []):
            donnees = part.get("inlineData") or part.get("inline_data")
            if donnees and donnees.get("data"):
                return securite.ouvrir_image(io.BytesIO(base64.b64decode(donnees["data"])))
    raison = (rep.get("promptFeedback") or {}).get("blockReason") or (rep.get("candidates") or [{}])[0].get("finishReason")
    raise ValueError(f"Le générateur n'a pas renvoyé d'image ({raison or 'raison inconnue'}).")


class SoldeIA(Exception):
    """Solde OpenRouter épuisé ou plafond de la clé atteint : réessayer ne sert à rien."""


def openrouter_image(consigne, image=None, format_="1:1"):
    """Crée ou retouche une image par OpenRouter et renvoie une image PIL."""
    import urllib.error
    import urllib.request

    corps = {"model": OPENROUTER_MODELE, "prompt": consigne, "aspect_ratio": format_, "resolution": "1K"}
    if image is not None:
        tampon = io.BytesIO()
        image.convert("RGB").save(tampon, format="JPEG", quality=92)
        corps["input_references"] = [{"type": "image_url", "image_url": {
            "url": "data:image/jpeg;base64," + base64.b64encode(tampon.getvalue()).decode()}}]
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/images", data=json.dumps(corps).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {OPENROUTER_CLE}", "X-Title": "Affiche+"})
    try:
        with urllib.request.urlopen(req, timeout=110) as r:
            rep = json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read()).get("error") or {}
        except Exception:
            err = {}
        limite = (err.get("metadata") or {}).get("limit_source", "")
        detail = f"OpenRouter {e.code} {limite} : {str(err.get('message', ''))[:200]}"
        if e.code == 401 or limite in ("openrouter_credits", "openrouter_key_limit"):
            raise SoldeIA(detail) from None
        raise ValueError(detail) from None
    d = (rep.get("data") or [{}])[0]
    if d.get("b64_json"):
        return securite.ouvrir_image(io.BytesIO(base64.b64decode(d["b64_json"])))
    if str(d.get("url", "")).startswith("https://"):
        with urllib.request.urlopen(d["url"], timeout=60) as r:
            return securite.ouvrir_image(io.BytesIO(r.read()))
    raise ValueError("Le générateur n'a pas renvoyé d'image.")


def generer_image(consigne, image=None, format_="1:1"):
    comptes.compter_ia()
    return (openrouter_image if OPENROUTER_CLE else gemini_image)(consigne, image, format_)


def consigne_ia(modele, cle_photo, action, textes, precision, a_une_image, ratio):
    ph = next(p for p in modele["photos"] if p["cle"] == cle_photo)
    outil = {
        "name": "consigne_image",
        "description": "Consigne pour le générateur d'images, ou refus.",
        "input_schema": {"type": "object", "properties": {
            "refus": {"type": "string", "description": "Vide si la demande est acceptable ; sinon, raison courte en français."},
            "consigne": {"type": "string", "description": "Consigne en anglais pour le générateur (vide en cas de refus)."},
            "resume": {"type": "string", "description": "Ce qui va être fait, en une phrase française simple pour le client."},
        }, "required": ["refus", "consigne", "resume"]},
    }
    contenu = json.dumps({
        "modele": {"nom": modele["nom"], "domaine": modele.get("domaine"), "description": modele.get("description")},
        "place_de_l_image": {"role": ph["label"], "sera_detouree": bool(ph.get("detourer")), "format_largeur_sur_hauteur": round(ratio, 2)},
        "action": ACTIONS_IA[action], "photo_fournie": a_une_image,
        "textes_de_l_affiche": {k: v for k, v in textes.items() if v},
        "precision_du_client": precision,
    }, ensure_ascii=False)
    return appeler_claude(CONSIGNES_IA, contenu, outil, max_tokens=700)


@app.route("/ia_image", methods=["POST"])
def ia_image():
    """Crée ou retouche une image avec Gemini ; Claude écrit la consigne et filtre la demande."""
    from flask import send_file

    if not IA_IMAGE_OK:
        return jsonify({"error": "L'amélioration par IA n'est pas activée sur ce serveur."}), 503
    modele = MODELES.get(request.form.get("modele", ""))
    cle_photo = request.form.get("photo", "")
    action = request.form.get("action", "")
    if not modele or action not in ACTIONS_IA or cle_photo not in {p["cle"] for p in modele["photos"]}:
        return jsonify({"error": "Demande incomplète."}), 400
    appareil = adresse(request, "")
    jour = time.strftime("%Y-%m-%d")
    cle_q = (appareil, jour)
    compte = comptes.compte_courant()
    libre = comptes.est_admin(compte)  # ni plafond par compte, ni limites du jour
    reste_mois = None
    if compte and not libre:
        reste_mois = comptes.IA_IMAGES_PAR_COMPTE - comptes.images_ia_du_mois(compte["id"])
        if reste_mois <= 0:
            return jsonify({"error": f"Limite de {comptes.IA_IMAGES_PAR_COMPTE} images IA par mois atteinte pour votre compte."}), 429
    if not libre and _quota_ia.get(cle_q, 0) >= IA_IMAGES_PAR_JOUR:
        return jsonify({"error": f"Limite de {IA_IMAGES_PAR_JOUR} images IA par jour atteinte. Réessayez demain."}), 429
    if not libre and _quota_ia.get(("total", jour), 0) >= IA_IMAGES_TOTAL_JOUR:
        return jsonify({"error": "Toutes les images IA du jour ont été utilisées. Réessayez demain."}), 429
    image = None
    f = request.files.get("image")
    if f:
        try:
            image = ImageOps.exif_transpose(securite.ouvrir_image(f.stream))
            image.thumbnail((1536, 1536))
        except Exception:
            return jsonify({"error": "Format de photo non reconnu."}), 415
        if image.mode in ("RGBA", "LA"):
            fond = Image.new("RGB", image.size, "white"); fond.paste(image, mask=image.getchannel("A")); image = fond
    if action != "creer" and image is None:
        return jsonify({"error": "Ajoutez d'abord la photo à améliorer."}), 400
    try:
        ratio = max(0.3, min(3.5, float(request.form.get("ratio", "1"))))
    except ValueError:
        ratio = 1
    format_ = min(FORMATS_GEMINI, key=lambda k: abs(FORMATS_GEMINI[k] - ratio))
    try:
        textes = json.loads(request.form.get("textes", "{}"))
        if not isinstance(textes, dict):
            textes = {}
    except ValueError:
        textes = {}
    textes = {k: str(v)[:200] for k, v in list(textes.items())[:30]}
    precision = request.form.get("precision", "").strip()[:400]
    if action == "effacer" and len(precision) < 3:
        return jsonify({"error": "Écrivez d'abord ce qu'il faut effacer. Exemple : « la moto derrière »."}), 400
    try:
        c = consigne_ia(modele, cle_photo, action, textes, precision, image is not None, ratio)
    except Exception as e:
        journal(f"consigne IA impossible : {e}")
        return jsonify({"error": "La préparation de l'image n'a pas abouti. Réessayez."}), 502
    if (c.get("refus") or "").strip() or not (c.get("consigne") or "").strip():
        return jsonify({"error": c.get("refus") or "Demande non acceptée.", "refus": True}), 422
    cle_t = ("total", jour)
    for k in [k for k in list(_quota_ia) if k[1] != jour]:
        _quota_ia.pop(k, None)
    compte_pour = 0 if libre else 1
    _quota_ia[cle_q] = _quota_ia.get(cle_q, 0) + compte_pour
    _quota_ia[cle_t] = _quota_ia.get(cle_t, 0) + compte_pour
    try:
        debut = time.time()
        sortie = generer_image(c["consigne"], image, format_)
        journal(f"Image IA ({action}) : image {sortie.size} en {time.time() - debut:.1f} s")
    except Exception as e:
        _quota_ia[cle_q] -= compte_pour
        _quota_ia[cle_t] -= compte_pour
        journal(f"Image IA impossible : {e}")
        if isinstance(e, SoldeIA):
            return jsonify({"error": "Les images IA sont en pause pour le moment. Votre photo n'a pas été modifiée."}), 503
        return jsonify({"error": "Le générateur d'images n'a pas répondu. Réessayez dans un instant."}), 502
    tampon = io.BytesIO()
    sortie.convert("RGB").save(tampon, format="JPEG", quality=92)
    tampon.seek(0)
    rep = send_file(tampon, mimetype="image/jpeg")
    rep.headers["X-Resume"] = base64.b64encode(c.get("resume", "").encode()).decode()
    reste = IA_IMAGES_PAR_JOUR - _quota_ia[cle_q]
    rep.headers["X-Reste"] = str(reste if reste_mois is None else min(reste, reste_mois - 1))
    return rep


@app.route("/convertir", methods=["POST"])
def convertir():
    """Convertit une photo que le navigateur ne sait pas lire (HEIC, HEIF…) en JPEG."""
    f = request.files.get("image")
    if not f:
        return jsonify({"error": "Aucune image."}), 400
    try:
        image = ImageOps.exif_transpose(securite.ouvrir_image(f.stream)).convert("RGB")
    except Exception:
        return jsonify({"error": "Format de photo non reconnu."}), 415
    image.thumbnail((2400, 2400))
    tampon = io.BytesIO()
    image.save(tampon, format="JPEG", quality=90)
    tampon.seek(0)
    from flask import send_file
    return send_file(tampon, mimetype="image/jpeg")


@app.route("/capacites")
def capacites():
    return jsonify({"detourage_ia": DETOURAGE_IA, "ia_image": IA_IMAGE_OK and comptes.ia_ouverte(), "ia_par_jour": IA_IMAGES_PAR_JOUR,
                    "dictee_langues": bool(GEMINI_CLE) and comptes.ia_ouverte(), "claude": claude_disponible(), "prix_ia": PRIX_IA, "agent": agent.POUR_TOUS,
                    "serveur": renforce.capacites()})


@app.route("/retoucher", methods=["POST"])
def retoucher():
    """Retouche une photo ou un logo AVANT de l'utiliser. Renvoie un PNG (fond transparent possible)."""
    from flask import send_file

    fichier = request.files.get("image")
    if not fichier:
        return jsonify({"ok": False, "error": "Aucune image reçue."}), 400
    actions = [a for a in request.form.get("actions", "").split(",") if a]
    try:
        image = ImageOps.exif_transpose(securite.ouvrir_image(fichier.stream))
        image.thumbnail((1600, 1600))
        image = image.convert("RGBA")
        debut = time.time()
        if "fond_ia" in actions:
            if not DETOURAGE_IA:
                return jsonify({"ok": False, "error": "Le détourage automatique n'est pas activé sur ce serveur."}), 503
            image = detourer_ia(image)
        if "fond_uni" in actions:
            image = retirer_fond_uni(image, int(request.form.get("tolerance", 38)))
        if "ameliorer" in actions:
            image = ameliorer(image)
        if "rogner" in actions:
            image = rogner(image)
        if "agrandir" in actions:
            image = agrandir(image)
        if "blanc" in actions:
            image = unicolore(image, (255, 255, 255, 255))
        elif "noir" in actions:
            image = unicolore(image, (17, 17, 17, 255))
        journal(f"retouche {','.join(actions) or 'aucune'} en {time.time() - debut:.1f} s")
        # sortie légère : JPEG si l'image est opaque, WebP (transparence gardée) sinon ; PNG en dernier recours
        tampon = io.BytesIO()
        if image.getchannel("A").getextrema()[0] >= 250:
            image.convert("RGB").save(tampon, format="JPEG", quality=90, optimize=True)
            type_mime = "image/jpeg"
        else:
            try:
                image.save(tampon, format="WEBP", quality=90, method=4)
                type_mime = "image/webp"
            except Exception:
                tampon = io.BytesIO()
                image.save(tampon, format="PNG", optimize=True)
                type_mime = "image/png"
        tampon.seek(0)
        return send_file(tampon, mimetype=type_mime)
    except Exception as e:
        app.logger.exception("Échec de retouche")
        return jsonify({"ok": False, "error": f"Retouche impossible : {e}"}), 500


@app.route("/extraire", methods=["POST"])
def extraire():
    try:
        modele = etendre(MODELES.get(request.form.get("modele", "")), tout=True)
        if not modele:
            return jsonify({"ok": False, "error": "Modèle inconnu."}), 400
        if not claude_disponible():
            return jsonify({"ok": False, "error": "La lecture automatique n'est pas activée sur ce serveur."}), 503
        texte = request.form.get("texte", "").strip()[:3000]
        fichier = request.files.get("affiche")
        image_b64 = None
        if fichier and fichier.filename:
            image = ImageOps.exif_transpose(securite.ouvrir_image(fichier.stream)).convert("RGB")
            image.thumbnail((1568, 1568))
            tampon = io.BytesIO()
            image.save(tampon, format="JPEG", quality=88)
            image_b64 = base64.b64encode(tampon.getvalue()).decode()
        if not texte and not image_b64:
            return jsonify({"ok": False, "error": "Écrivez un message ou joignez une affiche."}), 400
        r = extraire_infos(modele, texte=texte, image_b64=image_b64)
        r["manquants"] = manquants(modele, r["valeurs"])
        return jsonify({"ok": True, **r})
    except Exception as e:
        app.logger.exception("Échec de lecture")
        return jsonify({"ok": False, "error": f"Lecture impossible pour le moment : {e}"}), 500


# ------------------------------------------------------------------ adapter l'affiche à un autre usage (même modèle)

MODELE_ADAPTATION = os.environ.get("CLAUDE_MODEL_ADAPTATION", MODELE_CREATION)
ADAPTATIONS_PAR_JOUR = int(os.environ.get("ADAPTATIONS_PAR_JOUR", "20"))
_quota_adaptation = {}


def adapter_textes(modele, textes, demande, garder, couleurs_aussi):
    """Réécrit tous les textes du MÊME modèle pour un nouvel usage décrit par le client.
    La mise en page, les photos et le modèle ne changent pas."""
    proprietes = {ch["cle"]: {"type": "string", "description": f"{ch['label']} ({ch['max']} caractères max)"} for ch in modele["champs"]}
    props = {
        "compris": {"type": "string", "description": "Ce que tu as compris de la demande, en une phrase courte, en vouvoyant."},
        "valeurs": {"type": "object", "properties": proprietes,
                    "description": "Le nouveau texte de CHAQUE zone utile. Une zone sans objet pour ce nouvel usage vaut \"\" (vide)."},
        "a_completer": {"type": "array", "items": {"type": "string"},
                        "description": "Informations réelles que le client doit encore donner (prix exacts, date, adresse…), en phrases courtes."},
        "photos": {"type": "array", "description": "Photos du modèle qui ne conviennent plus au nouvel usage, et quoi mettre à la place.",
                   "items": {"type": "object", "properties": {"cle": {"type": "string"}, "conseil": {"type": "string"}}, "required": ["cle", "conseil"]}},
    }
    requis = ["compris", "valeurs", "a_completer", "photos"]
    if couleurs_aussi:
        props.update({"couleur_principale": {"type": "string", "description": "#RRGGBB adaptée au nouvel usage"},
                      "couleur_accent": {"type": "string", "description": "#RRGGBB d'accent, bien contrastée"},
                      "ambiance": {"type": "string", "enum": list(AMBIANCES)},
                      "elements": {"type": "string", "enum": list(ELEMENTS)}})
        requis += ["couleur_principale", "couleur_accent", "ambiance", "elements"]
    outil = {"name": "adaptation", "description": "Nouveaux textes de l'affiche pour le nouvel usage.",
             "input_schema": {"type": "object", "properties": props, "required": requis}}
    consignes = (
        "Tu es rédacteur d'affiches pour des entreprises au Niger. Le client garde EXACTEMENT ce modèle d'affiche "
        "(même mise en page, mêmes zones) mais veut l'utiliser pour un autre usage, décrit dans sa demande. "
        "Tu réécris le texte de chaque zone pour ce nouvel usage. Tu ne proposes jamais un autre modèle.\n"
        "- Chaque zone garde son rôle dans la mise en page (un titre reste un titre court, une ligne de liste reste une ligne de liste, un bouton reste un appel à l'action) "
        "mais son contenu sert le nouvel usage.\n"
        "- Respecte strictement la longueur maximale de chaque zone : des textes courts, percutants, en français simple.\n"
        "- Zones « à garder » : recopie-les telles quelles, sauf si la demande donne explicitement une nouvelle valeur.\n"
        "- N'invente AUCUN fait réel : ni prix, ni date, ni numéro, ni adresse, ni nom, ni chiffre, ni promesse chiffrée. "
        "Utilise ceux de la demande ou de l'affiche actuelle s'ils restent valables ; sinon écris une formule sans fait "
        "(« Prix doux », « Ouverture bientôt ») ou laisse la zone vide, et ajoute-le dans « a_completer ».\n"
        "- Pour une liste, remplis autant de lignes que l'usage le demande (pas plus que le modèle n'en permet) ; vide les lignes en trop.\n"
        "- Signale dans « photos » chaque photo du modèle qui ne correspond plus (par exemple une photo de pressing pour une boulangerie).\n"
        + REGLES_FORMAT
    )
    contenu = json.dumps({
        "modele": modele["nom"], "usage_actuel_du_modele": modele["description"],
        "zones": zones(modele), "photos_du_modele": {p["cle"]: p["label"] for p in modele["photos"]},
        "textes_actuels": {k: v for k, v in textes.items() if v.strip()},
        "zones_a_garder": {k: textes[k] for k in garder if textes.get(k, "").strip()},
        "date_du_jour": time.strftime("%d/%m/%Y"),
    }, ensure_ascii=False) + "\n\nDemande du client :\n" + demande
    r = appeler_claude(consignes, contenu, outil, max_tokens=2500, modele=MODELE_ADAPTATION)
    maxi = {ch["cle"]: ch["max"] for ch in modele["champs"]}
    valeurs = {k: str(v).strip()[: maxi[k] + 10] for k, v in (r.get("valeurs") or {}).items() if k in maxi}
    norm = lambda t: re.sub(r"[\s.+-]", "", t.lower())
    for k in garder:  # les coordonnées ne bougent que si la demande donne la nouvelle valeur
        ancien = textes.get(k, "").strip()
        if ancien and valeurs.get(k, ancien) != ancien and norm(valeurs.get(k, "")) not in norm(demande):
            valeurs[k] = ancien
    photos_ok = {p["cle"] for p in modele["photos"]}
    res = {"compris": str(r.get("compris", ""))[:300], "valeurs": valeurs,
           "a_completer": [str(x)[:200] for x in (r.get("a_completer") or [])[:6]],
           "photos": [{"cle": p["cle"], "conseil": str(p.get("conseil", ""))[:200]} for p in (r.get("photos") or []) if p.get("cle") in photos_ok][:4]}
    if couleurs_aussi:
        couleurs = {}
        for cle, nom in (("couleur_principale", "principale"), ("couleur_accent", "accent")):
            v = str(r.get(cle, ""))
            if re.match(r"^#[0-9a-fA-F]{6}$", v):
                couleurs[nom] = v.upper()
        res["couleurs"] = couleurs
        res["effets"] = {"ambiance": r.get("ambiance") if r.get("ambiance") in AMBIANCES else None,
                         "elements": r.get("elements") if r.get("elements") in ELEMENTS else None}
    return res


@app.route("/adapter", methods=["POST"])
def adapter():
    d = request.get_json(silent=True) or {}
    base = MODELES.get(d.get("modele", ""))
    if not base:
        return jsonify({"ok": False, "error": "Modèle inconnu."}), 400
    if not claude_disponible():
        return jsonify({"ok": False, "error": "L'adaptation n'est pas activée sur ce serveur."}), 503
    demande = str(d.get("demande", "")).strip()[:1500]
    if len(demande) < 8:
        return jsonify({"ok": False, "error": "Dites en une ou deux phrases à quoi doit servir l'affiche."}), 400
    cle_q = _appareil_du_jour()
    if _quota_adaptation.get(cle_q, 0) >= ADAPTATIONS_PAR_JOUR:
        return jsonify({"ok": False, "error": "Limite d'adaptations atteinte pour aujourd'hui. Réessayez demain."}), 429
    modele = etendre(base, tout=True)
    textes = lire_textes(modele, d.get("textes") or {})
    garder = [k for k in (d.get("garder") or []) if k in textes][:20]
    try:
        r = adapter_textes(modele, textes, demande, garder, bool(d.get("couleurs")))
        _quota_adaptation[cle_q] = _quota_adaptation.get(cle_q, 0) + 1
        journal(f"adaptation de {base['id']} : {demande[:60]!r}")
        return jsonify({"ok": True, **r})
    except Exception as e:
        app.logger.exception("Échec d'adaptation")
        return jsonify({"ok": False, "error": "Adaptation impossible pour le moment. Réessayez dans un instant."}), 500


# ------------------------------------------------------------------ « Décrivez votre affiche » : modèle choisi + textes écrits

def choisir_modeles(demande):
    """Claude choisit dans le catalogue les 3 modèles qui conviennent le mieux à la demande."""
    catalogue = [{"id": m["id"], "nom": m["nom"], "domaine": m.get("domaine", ""), "usage": m["description"][:200],
                  "format": "carré" if m["largeur"] == m["hauteur"] else ("paysage" if m["largeur"] > m["hauteur"] else "portrait"),
                  "photos": len(m["photos"])} for m in MODELES.values()]
    outil = {"name": "choix", "description": "Les modèles d'affiche les plus adaptés à la demande.", "input_schema": {
        "type": "object", "properties": {
            "choix": {"type": "array", "description": "3 modèles, du meilleur au moins bon.", "items": {"type": "object", "properties": {
                "id": {"type": "string", "enum": list(MODELES)},
                "raison": {"type": "string", "description": "Pourquoi ce modèle convient, en une phrase courte, en vouvoyant."}},
                "required": ["id", "raison"]}}},
        "required": ["choix"]}}
    consignes = ("Un client au Niger décrit l'affiche qu'il veut. Choisis les 3 modèles du catalogue dont la mise en page sert le mieux "
                 "son message (type d'annonce, quantité d'informations, liste ou pas, photos disponibles). Un modèle peut servir "
                 "d'autres secteurs que le sien : les textes seront réécrits. Préfère le format carré ou portrait sauf demande de bannière.")
    r = appeler_claude(consignes, json.dumps({"demande": demande, "catalogue": catalogue}, ensure_ascii=False), outil, max_tokens=600)
    choix, vus = [], set()
    for c in r.get("choix") or []:
        if c.get("id") in MODELES and c["id"] not in vus:
            vus.add(c["id"])
            choix.append({"id": c["id"], "raison": str(c.get("raison", ""))[:200]})
    return choix[:3]


@app.route("/proposer", methods=["POST"])
def proposer():
    """Le client décrit son affiche ; Claude choisit le modèle et écrit tous les textes, prêts à compléter."""
    d = request.get_json(silent=True) or {}
    if not claude_disponible():
        return jsonify({"ok": False, "error": "La proposition automatique n'est pas activée sur ce serveur."}), 503
    demande = str(d.get("demande", "")).strip()[:1500]
    if len(demande) < 8:
        return jsonify({"ok": False, "error": "Dites en une ou deux phrases ce que l'affiche doit annoncer."}), 400
    cle_q = _appareil_du_jour()
    if _quota_adaptation.get(cle_q, 0) >= ADAPTATIONS_PAR_JOUR:
        return jsonify({"ok": False, "error": "Limite de propositions atteinte pour aujourd'hui. Choisissez un modèle dans la galerie, ou réessayez demain."}), 429
    try:
        choix = [c for c in ([{"id": d["modele"], "raison": ""}] if d.get("modele") in MODELES else []) or choisir_modeles(demande)]
        if not choix:
            return jsonify({"ok": False, "error": "Je n'ai pas trouvé de modèle adapté. Décrivez un peu plus votre annonce."}), 422
        base = MODELES[choix[0]["id"]]
        modele = etendre(base, tout=True)
        textes = lire_textes(modele, d.get("textes") or {})
        garder = [k for k in (d.get("garder") or []) if k in textes][:20]
        r = adapter_textes(modele, textes, demande, garder, True)
        _quota_adaptation[cle_q] = _quota_adaptation.get(cle_q, 0) + 1
        journal(f"proposition : {base['id']} pour {demande[:60]!r}")
        return jsonify({"ok": True, "modele": base["id"], "raison": choix[0]["raison"], "autres": choix[1:], **r})
    except Exception:
        app.logger.exception("Échec de proposition")
        return jsonify({"ok": False, "error": "Proposition impossible pour le moment. Réessayez dans un instant."}), 500


# ------------------------------------------------------------------ reproduire une affiche modèle (inspiration)

def analyser_inspiration(image_b64, besoin):
    """Claude regarde une affiche d'inspiration et choisit nos modèles les plus proches."""
    catalogue = [{"id": m["id"], "nom": m["nom"], "domaine": m.get("domaine", ""), "usage": m["description"][:180],
                  "photos": [p["label"] for p in m["photos"]]} for m in MODELES.values()]
    outil = {
        "name": "inspiration",
        "description": "Analyse d'une affiche d'inspiration et choix des modèles les plus proches.",
        "input_schema": {"type": "object", "properties": {
            "lisible": {"type": "boolean", "description": "Faux si l'image n'est pas une affiche ou est illisible."},
            "sujet": {"type": "string", "description": "Ce que l'affiche annonce, en quelques mots."},
            "mise_en_page": {"type": "string", "description": "La structure visuelle en une phrase simple (où sont titre, photo, liste, contacts)."},
            "couleur_principale": {"type": "string", "description": "#RRGGBB dominante"},
            "couleur_accent": {"type": "string", "description": "#RRGGBB d'accent"},
            "ambiance": {"type": "string", "enum": list(AMBIANCES)},
            "elements": {"type": "string", "enum": list(ELEMENTS), "description": "Éléments décoratifs visibles"},
            "choix": {"type": "array", "description": "Les 3 modèles du catalogue les plus proches, du meilleur au moins bon.",
                      "items": {"type": "object", "properties": {
                          "id": {"type": "string", "enum": list(MODELES)},
                          "ressemblance": {"type": "integer", "description": "0 à 100 : proximité de mise en page"},
                          "raison": {"type": "string", "description": "Pourquoi ce modèle, une phrase courte"},
                          "differences": {"type": "string", "description": "Ce qui sera différent, une phrase courte"},
                      }, "required": ["id", "ressemblance", "raison", "differences"]}},
            "remarque": {"type": "string", "description": "Conseil court au client, ou vide."},
        }, "required": ["lisible", "sujet", "mise_en_page", "couleur_principale", "couleur_accent", "ambiance", "elements", "choix", "remarque"]},
    }
    consignes = (
        "Un client au Niger montre une affiche qui lui plaît et veut la même mise en page pour SON activité.\n"
        "- Décris la structure visuelle (pas les textes) et choisis les 3 modèles du catalogue dont la MISE EN PAGE est la plus proche ; "
        "tiens compte de son besoin s'il le donne (un modèle de formation ne va pas pour une boutique).\n"
        "- Sois honnête sur la ressemblance : 80+ très proche, 50-80 même esprit, moins de 50 lointain.\n"
        "- Relève les deux couleurs dominantes réelles de l'affiche, l'ambiance et les éléments décoratifs.\n"
        "- On ne reprend jamais les textes, logos, noms, photos ni numéros de l'affiche d'inspiration : seulement sa mise en page, ses couleurs et son ambiance.\n"
        "- Écris en phrases courtes et simples, en vouvoyant."
    )
    contenu = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image_b64}},
               {"type": "text", "text": json.dumps({"besoin_du_client": besoin, "catalogue": catalogue}, ensure_ascii=False)}]
    r = appeler_claude(consignes, contenu, outil, max_tokens=1200)
    choix, vus = [], set()
    for c in r.get("choix") or []:
        if c.get("id") in MODELES and c["id"] not in vus:
            vus.add(c["id"])
            choix.append({"id": c["id"], "ressemblance": max(0, min(100, int(c.get("ressemblance") or 0))),
                          "raison": str(c.get("raison", ""))[:200], "differences": str(c.get("differences", ""))[:200]})
    couleurs = {}
    for cle, nom in (("couleur_principale", "principale"), ("couleur_accent", "accent")):
        v = str(r.get(cle, ""))
        if len(v) == 7 and v.startswith("#"):
            couleurs[nom] = v
    return {"lisible": bool(r.get("lisible", True)), "sujet": str(r.get("sujet", ""))[:120],
            "mise_en_page": str(r.get("mise_en_page", ""))[:240], "couleurs": couleurs,
            "ambiance": r.get("ambiance") if r.get("ambiance") in AMBIANCES else "naturel",
            "elements": r.get("elements") if r.get("elements") in ELEMENTS else "aucun",
            "choix": choix[:3], "remarque": str(r.get("remarque", ""))[:200]}


@app.route("/inspirer", methods=["POST"])
def inspirer():
    try:
        if not claude_disponible():
            return jsonify({"ok": False, "error": "L'analyse automatique n'est pas activée sur ce serveur."}), 503
        fichier = request.files.get("affiche")
        if not fichier or not fichier.filename:
            return jsonify({"ok": False, "error": "Joignez l'affiche modèle."}), 400
        image = ImageOps.exif_transpose(securite.ouvrir_image(fichier.stream)).convert("RGB")
        image.thumbnail((1200, 1200))
        tampon = io.BytesIO()
        image.save(tampon, format="JPEG", quality=85)
        besoin = request.form.get("besoin", "").strip()[:300]
        r = analyser_inspiration(base64.b64encode(tampon.getvalue()).decode(), besoin)
        meilleur = r["choix"][0]["ressemblance"] if r["choix"] else 0
        # trace sans image ni texte du client : sert à savoir quels modèles créer ensuite
        journal(f"inspiration : sujet « {r['sujet']} », mise en page « {r['mise_en_page'][:120]} », meilleur {meilleur} %")
        return jsonify({"ok": True, **r})
    except Exception as e:
        app.logger.exception("Échec d'analyse d'inspiration")
        return jsonify({"ok": False, "error": f"Analyse impossible pour le moment : {e}"}), 500


# ------------------------------------------------------------------ créer un modèle à partir d'une affiche jointe
#
# Travail long (1 à 3 minutes) : il tourne en arrière-plan, le téléphone suit l'avancement.

CREATIONS = {}
_quota_creation = {}
EXEMPLE_REFERENCE = "travail_portrait"


def _rendu_jpeg(modele, chemin, echelle=1, textes=None):
    html = securite.verrouiller_scripts(html_affiche(modele, textes or creation.exemples(modele), {}, modele["couleurs"], apercu=True))
    rendre_png(html, modele["largeur"], modele["hauteur"], chemin, echelle)
    with open(chemin, "rb") as f:
        return base64.b64encode(f.read()).decode()


def _travail_creation(cle, image_b64, besoin):
    job = CREATIONS[cle]
    try:
        job["etape"] = "lecture"
        ref = MODELES[EXEMPLE_REFERENCE]
        with open(os.path.join(DOSSIER_MODELES, EXEMPLE_REFERENCE, "gabarit.html"), encoding="utf-8") as f:
            ref_gabarit = f.read()
        contexte = json.dumps({
            "besoin_du_client": besoin, "polices_disponibles": list(POLICES),
            "formats": {k: f"{l}×{h}" for k, (l, h) in creation.FORMATS.items()},
            "exemple_de_modele_existant": {"fiche": {k: ref[k] for k in ("nom", "champs", "photos", "etapes", "largeur", "hauteur")},
                                           "gabarit": ref_gabarit},
        }, ensure_ascii=False)
        contenu = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image_b64}},
                   {"type": "text", "text": contexte}]
        brut = appeler_claude(creation.CONSIGNES_CREATION, contenu, creation.outil_creation(list(POLICES)),
                              max_tokens=16000, modele=MODELE_CREATION, delai=300)
        if not brut.get("lisible", True):
            raise ValueError("Cette image ne ressemble pas à une affiche exploitable. Essayez une image plus nette.")
        job["etape"] = "construction"
        modele = creation.valider_fiche(brut, set(POLICES))
        modele["gabarit"] = creation.nettoyer_gabarit(str(brut.get("gabarit") or ""))
        chemin = os.path.join(DOSSIER_SORTIE, f"creation_{cle}.jpg")
        job["etape"] = "rendu"
        try:
            rendu = _rendu_jpeg(modele, chemin)
            probleme = None
        except Exception as e:
            rendu, probleme = None, str(e)[:300]
        if CREATION_REVUE or probleme:
            job["etape"] = "revue"
            fiche = creation.json_court(modele)
            contenu = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image_b64}}]
            if rendu:
                contenu.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": rendu}})
            contenu.append({"type": "text", "text": json.dumps({"fiche": json.loads(fiche), "gabarit": modele["gabarit"],
                                                                "erreur_de_rendu": probleme}, ensure_ascii=False)})
            try:
                rev = appeler_claude(creation.CONSIGNES_REVUE + "\n\n" + creation.CONSIGNES_CREATION, contenu,
                                     creation.OUTIL_REVUE, max_tokens=14000, modele=MODELE_CREATION, delai=300)
                nouveau = {**modele, "gabarit": creation.nettoyer_gabarit(str(rev.get("gabarit") or ""))}
                _rendu_jpeg(nouveau, chemin)
                modele, job["revue"] = nouveau, str(rev.get("resume", ""))[:300]
            except Exception as e:
                journal(f"revue du modèle impossible : {e}")
                if probleme:
                    raise ValueError("Le modèle créé ne s'affiche pas correctement. Réessayez.")
        job["etape"] = "vignette"
        apercu = _rendu_jpeg(modele, chemin, echelle=0.4)
        try:
            os.remove(chemin)
        except OSError:
            pass
        MODELES_PERSO[modele["id"]] = modele
        job.update(etat="fini", modele={**infos_modele(modele), "perso": True, "gabarit": modele["gabarit"],
                                          "polices": modele["polices"], "apercu": "data:image/jpeg;base64," + apercu})
        journal(f"modèle créé : {modele['nom']} ({len(modele['champs'])} champs, {len(modele['photos'])} photos)")
    except Exception as e:
        journal(f"création de modèle impossible : {e}")
        job.update(etat="erreur", erreur=str(e) if isinstance(e, ValueError) else "La création n'a pas abouti. Réessayez dans un moment.")
        # un échec ne compte pas dans la limite du jour
        q = job.get("quota")
        if q and _quota_creation.get(q, 0) > 0:
            _quota_creation[q] -= 1


@app.route("/creer_modele", methods=["POST"])
def creer_modele():
    if not claude_disponible():
        return jsonify({"ok": False, "error": "La création de modèles n'est pas activée sur ce serveur."}), 503
    fichier = request.files.get("affiche")
    if not fichier or not fichier.filename:
        return jsonify({"ok": False, "error": "Joignez l'affiche modèle."}), 400
    appareil = adresse(request, "")
    cle_q = (appareil, time.strftime("%Y-%m-%d"))
    if _quota_creation.get(cle_q, 0) >= CREATIONS_PAR_JOUR:
        return jsonify({"ok": False, "error": f"Limite de {CREATIONS_PAR_JOUR} créations de modèle par jour atteinte. Réessayez demain."}), 429
    try:
        image = ImageOps.exif_transpose(securite.ouvrir_image(fichier.stream)).convert("RGB")
        image.thumbnail((1400, 1400))
    except Exception:
        return jsonify({"ok": False, "error": "Format de photo non reconnu."}), 415
    _quota_creation[cle_q] = _quota_creation.get(cle_q, 0) + 1
    tampon = io.BytesIO()
    image.save(tampon, format="JPEG", quality=88)
    cle = uuid.uuid4().hex[:12]
    CREATIONS[cle] = {"etat": "en_cours", "etape": "attente", "debut": time.time(), "quota": cle_q}
    for k in [k for k, v in CREATIONS.items() if time.time() - v["debut"] > 3600]:
        CREATIONS.pop(k, None)
    threading.Thread(target=_travail_creation, daemon=True,
                     args=(cle, base64.b64encode(tampon.getvalue()).decode(), request.form.get("besoin", "").strip()[:300])).start()
    return jsonify({"ok": True, "travail": cle})


@app.route("/creation/<cle>")
def suivi_creation(cle):
    job = CREATIONS.get(cle)
    if not job:
        return jsonify({"etat": "erreur", "erreur": "Création introuvable (le serveur a redémarré). Relancez-la."}), 404
    return jsonify({k: v for k, v in job.items() if k not in ("debut", "quota")})


@app.route("/modele_perso", methods=["POST"])
def enregistrer_modele_perso():
    """Le téléphone garde ses modèles créés ; il les redonne au serveur quand il en a besoin."""
    try:
        m = creation.valider_modele_client((request.get_json(silent=True) or {}).get("modele"), set(POLICES))
        gabarits_perso.from_string(m["gabarit"])  # doit au moins se compiler
    except Exception as e:
        return jsonify({"ok": False, "error": f"Modèle refusé : {e}"}), 400
    if len(MODELES_PERSO) > 500:
        MODELES_PERSO.pop(next(iter(MODELES_PERSO)))
    MODELES_PERSO[m["id"]] = m
    return jsonify({"ok": True})


@app.route("/verifier", methods=["POST"])
def verifier():
    try:
        d = request.get_json(silent=True) or {}
        modele = etendre(MODELES.get(d.get("modele", "")), d.get("textes"))
        if not modele:
            return jsonify({"ok": False, "error": "Modèle inconnu."}), 400
        textes = lire_textes(modele, d.get("textes") or {})
        precisions = str(d.get("precisions", ""))[:500]
        resultat = {"manquants": manquants(modele, textes)}
        if claude_disponible():
            resultat.update(verifier_textes(modele, textes, precisions))
            resultat["relu"] = True
        else:
            resultat.update({"corrections": [], "alertes": [], "couleurs": modele["couleurs"], "relu": False})
        return jsonify({"ok": True, **resultat})
    except Exception as e:
        app.logger.exception("Échec de vérification")
        return jsonify({"ok": True, "manquants": manquants(modele, textes), "corrections": [], "relu": False,
                        "couleurs": modele["couleurs"],
                        "alertes": [{"type": "autre", "message": "La relecture automatique n'a pas répondu. "
                                     "Vérifiez vous-même l'orthographe avant de créer."}]})


RENDUS = {}
RENDUS_MAX = int(os.environ.get("RENDUS_MAX", "20"))  # créations en cours ou en attente : leurs photos occupent la mémoire


def _rendu_affiche(cle, modele, textes, couleurs, fichiers, effets, calques, retouches, fmt=None):
    job = RENDUS[cle]
    try:
        base = modele
        if fmt:  # même affiche recomposée : statut, carré
            modele = {**modele, "largeur": formats.TAILLES[fmt][0], "hauteur": formats.TAILLES[fmt][1]}
        photos = {}
        for ph in modele["photos"]:
            if ph["cle"] in fichiers:
                photos[ph["cle"]] = preparer_photo(fichiers[ph["cle"]])
        journal(f"création : modèle {modele['id']}, {len(photos)} photo(s)")
        nom = f"{uuid.uuid4().hex}.jpg"
        html = html_affiche(modele, textes, marquer_photos(photos, modele) if effets else photos, couleurs)
        if fmt:
            html = formats.recomposer(html, modele, fmt)
            retouches = formats.suivre_ajouts(retouches, base, fmt)
            effets = formats.etirer_effets(effets, base, fmt)
        html = appliquer_effets(html, effets, modele["largeur"], modele["hauteur"])
        sources = {f"calque_{c['n']}": preparer_photo(fichiers[f"calque_{c['n']}"])
                   for c in calques if f"calque_{c['n']}" in fichiers}
        html = appliquer_calques(html, calques, sources, modele["largeur"], modele["hauteur"])
        html = ajouter_polices(html, modele, polices_utilisees(retouches, calques))
        html = appliquer_retouches(html, retouches)
        if modele.get("perso"):
            html = securite.verrouiller_scripts(html)
        rendre_png(html, modele["largeur"], modele["hauteur"], os.path.join(DOSSIER_SORTIE, nom), echelle=1.5 if fmt == "story" else 2)
        if job.get("mention"):
            ajouter_mention(os.path.join(DOSSIER_SORTIE, nom))
        job.update(etat="fini", url=f"/static/generated/{nom}")
    except Exception as e:
        app.logger.exception("Échec de génération")
        if job.get("debit"):  # création ratée : les points reviennent
            try:
                comptes.crediter(job["debit"], comptes.POINTS_AFFICHE, "Remboursement : création non aboutie", job.get("ref"))
            except Exception:
                pass
        job.update(etat="erreur", erreur=f"La création n'a pas abouti ({e}). Réessayez.")


def ajouter_mention(chemin):
    """Affiche gratuite : petite mention « Fait avec Affiche+ » en bas à droite."""
    im = Image.open(chemin).convert("RGB")
    w, h = im.size
    taille = max(12, w // 85)
    try:
        police = ImageFont.truetype("DejaVuSans-Bold.ttf", taille)
    except OSError:
        police = ImageFont.load_default()
    texte = "Fait avec Affiche+"
    d = ImageDraw.Draw(im, "RGBA")
    l, t, r, b = d.textbbox((0, 0), texte, font=police)
    m = taille // 2
    x, y = w - (r - l) - 3 * m, h - (b - t) - 3 * m
    d.rounded_rectangle((x - m, y - m // 2, x + (r - l) + m, y + (b - t) + m), radius=taille // 2, fill=(0, 0, 0, 120))
    d.text((x - l, y - t + m // 4), texte, font=police, fill=(255, 255, 255, 235))
    im.save(chemin, quality=92)


@app.route("/generate", methods=["POST"])
def generer():
    """Reçoit tout, répond tout de suite, et crée l'image en arrière-plan (pas de délai d'attente dépassé).
    N'appelle pas Claude."""
    try:
        if not request.form and not request.files and (request.content_length or 0) > 0:
            # formulaire illisible : l'envoi a été coupé en route (connexion lente ou photos lourdes)
            journal(f"création : envoi coupé ({(request.content_length or 0) / 1e6:.1f} Mo annoncés)")
            return jsonify({"ok": False, "error": "L'envoi a été coupé avant la fin (connexion lente ou photos trop lourdes). "
                                                  "Réessayez, de préférence en Wi-Fi."}), 400
        modele = etendre(MODELES.get(request.form.get("modele", "")), request.form)
        if not modele:
            return jsonify({"ok": False, "error": "Modèle inconnu."}), 400
        textes = lire_textes(modele, request.form)
        absents = [ch["label"] for ch in modele["champs"] if ch.get("requis") and not textes[ch["cle"]]]
        if absents:
            return jsonify({"ok": False, "error": "À remplir : " + ", ".join(absents)}), 400
        couleurs = dict(modele["couleurs"])
        for nom in ("principale", "accent"):
            v = request.form.get("couleur_" + nom, "")
            if len(v) == 7 and v.startswith("#"):
                couleurs[nom] = v
        calques = lire_calques(request.form.get("calques", ""))
        cles = [ph["cle"] for ph in modele["photos"]] + [f"calque_{c['n']}" for c in calques]
        fichiers = {}
        for k in cles:
            f = request.files.get(k)
            if f and f.filename:
                fichiers[k] = SimpleNamespace(stream=io.BytesIO(f.read()), filename=f.filename)
                try:  # taille lue dans l'en-tête, avant tout débit ; un fichier illisible suit le parcours habituel
                    securite.ouvrir_image(io.BytesIO(fichiers[k].stream.getvalue()))
                except ValueError as e:
                    return jsonify({"ok": False, "error": str(e)}), 400
                except Exception:
                    pass
        if sum(1 for v in list(RENDUS.values()) if v["etat"] == "en_cours") >= RENDUS_MAX:
            return jsonify({"ok": False, "error": "Le serveur termine un autre traitement : réessayez dans une minute."}), 503
        fmt = request.form.get("format") or None
        if fmt and not formats.possible(modele, fmt):
            return jsonify({"ok": False, "error": "Ce modèle n'existe pas dans ce format."}), 400
        if fmt and comptes.BASE_OK:
            c, besoin = comptes.compte_courant(), comptes.FORMULE_REQUISE["/decliner"]
            if not c or comptes.RANG.get(c["formule"], 0) < comptes.RANG[besoin]:
                return comptes.erreur("formule", f"{comptes.NOMS_FONCTIONS['/decliner']} est inclus à partir du pack {comptes.PACKS[besoin]['nom']}.", 402)
        # facturation : affiche gratuite du mois (modèle simple, avec mention), ou 20 points
        mention, debit, ref = False, None, None
        if comptes.BASE_OK:
            c = comptes.compte_courant()
            appareil = request.headers.get("X-Appareil", "")[:64]
            affiche_id = re.sub(r"[^a-zA-Z0-9-]", "", request.form.get("affiche_id", ""))[:40]
            payer = request.form.get("payer") == "1"
            if modele["id"] in comptes.MODELES_GRATUITS and not payer and comptes.gratuites_restantes(c, appareil) > 0:
                mention = True
                comptes.utiliser_gratuite(c, appareil)
            elif not c:
                return comptes.erreur("connexion", "Ce téléchargement demande un compte : créez-le en 1 minute (10 points offerts).", 401)
            elif comptes.deja_payee(c["id"], affiche_id, modele):
                pass  # même affiche corrigée dans les 24 h
            elif comptes.debiter(c["id"], comptes.POINTS_AFFICHE, comptes.motif_affiche(modele), comptes.ref_affiche(modele, affiche_id)):
                debit, ref = c["id"], comptes.ref_affiche(modele, affiche_id)
            else:
                return comptes.erreur("points", f"Il faut {comptes.POINTS_AFFICHE} points pour télécharger cette affiche ; votre solde est de {c['points']}.", 402)
        cle = uuid.uuid4().hex[:12]
        RENDUS[cle] = {"etat": "en_cours", "debut": time.time(), "mention": mention, "debit": debit, "ref": ref}
        for k in [k for k, v in RENDUS.items() if time.time() - v["debut"] > 3600]:
            RENDUS.pop(k, None)
        threading.Thread(target=_rendu_affiche, daemon=True, args=(
            cle, modele, textes, couleurs, fichiers, lire_effets(request.form.get("effets", "")), calques,
            lire_retouches(request.form.get("retouches", "")), fmt)).start()
        return jsonify({"ok": True, "travail": cle})
    except Exception as e:
        app.logger.exception("Échec de génération")
        return jsonify({"ok": False, "error": f"Erreur inattendue : {e}"}), 500


@app.route("/rendu/<cle>")
def suivi_rendu(cle):
    job = RENDUS.get(cle)
    if not job:
        return jsonify({"etat": "erreur", "erreur": "Le serveur a redémarré pendant la création. Relancez-la."}), 404
    return jsonify({k: v for k, v in job.items() if k not in ("debut", "debit", "ref")})


# ---------- Déclinaisons, export imprimeur, effacement d'objet ----------
FORMATS_DECLINES = {"carre": (1080, 1080), "story": (1080, 1920), "paysage": (1920, 1080), "a4": (2480, 3508)}
PAPIERS_MM = {"A5": (148, 210), "A4": (210, 297), "A3": (297, 420), "A2": (420, 594)}


def poser_sur_fond(affiche, largeur, hauteur, marge=0.0):
    """Place l'affiche entière dans un autre format : le vide est rempli par l'affiche floutée."""
    affiche = affiche.convert("RGB")
    fond = ImageOps.fit(affiche, (largeur, hauteur), Image.LANCZOS)
    fond = fond.resize((max(1, largeur // 12), max(1, hauteur // 12)), Image.BILINEAR).filter(ImageFilter.GaussianBlur(2))
    fond = fond.resize((largeur, hauteur), Image.BILINEAR)
    fond = Image.blend(fond, Image.new("RGB", fond.size, (0, 0, 0)), 0.18)
    w, h = int(largeur * (1 - 2 * marge)), int(hauteur * (1 - 2 * marge))
    r = min(w / affiche.width, h / affiche.height)
    petite = affiche.resize((max(1, round(affiche.width * r)), max(1, round(affiche.height * r))), Image.LANCZOS)
    x, y = (largeur - petite.width) // 2, (hauteur - petite.height) // 2
    if marge:
        ombre = Image.new("L", fond.size, 0)
        ImageDraw.Draw(ombre).rectangle([x + 8, y + 16, x + petite.width + 8, y + petite.height + 16], fill=150)
        fond.paste((0, 0, 0), (0, 0), ombre.filter(ImageFilter.GaussianBlur(22)))
    fond.paste(petite, (x, y))
    return fond


def lire_image_envoyee():
    f = request.files.get("image")
    if not f:
        raise ValueError("Aucune image reçue.")
    im = securite.ouvrir_image(f.stream)
    if im.width * im.height > 40_000_000:  # avant exif_transpose, qui décode l'image
        raise ValueError("Image trop grande.")
    return ImageOps.exif_transpose(im)


# ---------- Vidéo courte pour le statut WhatsApp (MP4, sans IA) ----------
VIDEO_STYLES = ("zoom", "eclat", "glisse")


def animer_affiche(affiche, style="zoom", largeur=720, hauteur=1280, fps=24, duree=7.0):
    """Petite vidéo verticale : apparition, zoom lent et reflet lumineux qui balaie l'affiche."""
    import subprocess
    import cv2
    import imageio_ffmpeg
    affiche = affiche.convert("RGB")
    fond = poser_sur_fond(affiche, largeur, hauteur, 0.0)  # fond flouté plein cadre
    fond = np.array(Image.blend(fond, Image.new("RGB", fond.size, (0, 0, 0)), 0.25))[:, :, ::-1].copy()
    w = int(largeur * 0.9)
    r = min(w / affiche.width, (hauteur * 0.8) / affiche.height)
    pw, ph = round(affiche.width * r), round(affiche.height * r)
    poster = np.array(affiche.resize((pw, ph), Image.LANCZOS))[:, :, ::-1].copy()
    # ombre douce sous l'affiche, dessinée une seule fois
    ombre = np.zeros((hauteur, largeur), np.uint8)
    x0, y0 = (largeur - pw) // 2, (hauteur - ph) // 2
    cv2.rectangle(ombre, (x0 + 6, y0 + 18), (x0 + pw - 6, y0 + ph + 18), 255, -1)
    ombre = cv2.GaussianBlur(ombre, (0, 0), 22)
    fond = (fond.astype(np.uint16) * (255 - (ombre.astype(np.uint16) * 6 // 10))[:, :, None] // 255).astype(np.uint8)
    # bande de lumière diagonale (précalculée)
    bande_l = int(pw * 0.35)
    diag = np.add.outer(np.arange(ph), np.arange(pw)).astype(np.int32)
    n = int(fps * duree)
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{largeur}x{hauteur}",
           "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "pipe:1"]
    sortie = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False); sortie.close()
    cmd[-1] = sortie.name
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for i in range(n):
            t = i / fps
            # échelle : apparition rapide (0 → 0,6 s) puis zoom très lent
            if style == "glisse":
                ap = min(1.0, t / 0.8); ap = 1 - (1 - ap) ** 3
                k, dy = 1.0 + 0.04 * (t / duree), (1 - ap) * hauteur * 0.6
            else:
                ap = min(1.0, t / 0.6); ap = 1 - (1 - ap) ** 3
                k, dy = (0.82 + 0.18 * ap) * (1.0 + 0.06 * (t / duree)), 0.0
            M = np.float32([[k, 0, largeur / 2 - k * pw / 2], [0, k, hauteur / 2 - k * ph / 2 + dy]])
            img = fond.copy()
            calque = cv2.warpAffine(poster, M, (largeur, hauteur), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            masque = cv2.warpAffine(np.full((ph, pw), 255, np.uint8), M, (largeur, hauteur), flags=cv2.INTER_LINEAR)
            if ap < 1:
                masque = (masque.astype(np.uint16) * int(255 * min(1, t / 0.4)) // 255).astype(np.uint8)
            m3 = cv2.merge([masque, masque, masque])
            img = cv2.add(cv2.multiply(img, 255 - m3, scale=1 / 255), cv2.multiply(calque, m3, scale=1 / 255))
            # reflet : passe à 1,2 s puis à 4,5 s (style « éclat » : plus large et plus fort)
            for debut in ((1.2, 4.5) if style == "eclat" else (1.6,)):
                if debut <= t <= debut + 0.9:
                    pos = int((t - debut) / 0.9 * (pw + ph + bande_l)) - bande_l
                    d = np.abs(diag - pos)
                    lum = np.clip(1 - d / (bande_l / 2), 0, 1) * (0.45 if style == "eclat" else 0.3)
                    lum = (lum * 255).astype(np.uint8)
                    lum = cv2.warpAffine(lum, M, (largeur, hauteur))
                    img = cv2.add(img, cv2.merge([lum, lum, lum]))
            proc.stdin.write(img.tobytes())
        proc.stdin.close()
        if proc.wait(timeout=120) != 0:
            raise RuntimeError("Encodage vidéo impossible.")
    except Exception:
        proc.kill()
        os.unlink(sortie.name)
        raise
    return sortie.name


@app.route("/animer", methods=["POST"])
def animer():
    from flask import send_file
    try:
        style = request.form.get("style", "zoom")
        if style not in VIDEO_STYLES:
            style = "zoom"
        chemin = animer_affiche(lire_image_envoyee(), style)
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    except Exception:
        app.logger.exception("Échec de la vidéo")
        return jsonify({"ok": False, "error": "La vidéo n'a pas pu être préparée. Réessayez."}), 500
    with open(chemin, "rb") as f:
        donnees = f.read()
    os.unlink(chemin)
    journal(f"vidéo statut ({style})")
    return send_file(io.BytesIO(donnees), mimetype="video/mp4", as_attachment=True, download_name="affiche-statut.mp4")


@app.route("/decliner", methods=["POST"])
def decliner():
    """Même affiche dans un autre format (carré, statut, bannière), sans rien couper."""
    from flask import send_file
    try:
        fmt = request.form.get("format", "carre")
        if fmt not in FORMATS_DECLINES:
            return jsonify({"ok": False, "error": "Format inconnu."}), 400
        affiche = lire_image_envoyee()
        l, h = FORMATS_DECLINES[fmt]
        ratio_a, ratio_f = affiche.width / affiche.height, l / h
        marge = 0.0 if abs(ratio_a - ratio_f) < 0.02 else 0.04
        image = poser_sur_fond(affiche, l, h, marge)
        tampon = io.BytesIO(); image.save(tampon, format="JPEG", quality=92, optimize=True); tampon.seek(0)
        return send_file(tampon, mimetype="image/jpeg", download_name=f"affiche-{fmt}.jpg")
    except Exception as e:
        app.logger.exception("Échec de déclinaison")
        return jsonify({"ok": False, "error": f"Déclinaison impossible : {e}"}), 500


@app.route("/imprimeur", methods=["POST"])
def imprimeur():
    """PDF prêt pour l'imprimeur : 300 dpi, fonds perdus 3 mm, traits de coupe."""
    from flask import send_file
    try:
        papier = request.form.get("papier", "A4")
        if papier not in PAPIERS_MM:
            return jsonify({"ok": False, "error": "Format de papier inconnu."}), 400
        affiche = lire_image_envoyee().convert("RGB")
        mm = lambda v: round(v / 25.4 * 300)
        lw, lh = PAPIERS_MM[papier]
        if affiche.width > affiche.height:
            lw, lh = lh, lw
        perdu, talon = mm(3), mm(8)
        tw, th = mm(lw), mm(lh)
        # zone imprimée = format fini + 3 mm de chaque côté ; l'affiche est posée entière dans le format fini
        r = min(tw / affiche.width, th / affiche.height)
        if abs(affiche.width / affiche.height - tw / th) < 0.03:
            zone = ImageOps.fit(affiche, (tw + 2 * perdu, th + 2 * perdu), Image.LANCZOS)
        else:
            # proportions différentes : on prolonge les bords de l'affiche (bandes unies), sans rien couper
            petite = np.array(affiche.resize((round(affiche.width * r), round(affiche.height * r)), Image.LANCZOS))
            W, H = tw + 2 * perdu, th + 2 * perdu
            dy, dx = H - petite.shape[0], W - petite.shape[1]
            zone = Image.fromarray(np.pad(petite, ((dy // 2, dy - dy // 2), (dx // 2, dx - dx // 2), (0, 0)), mode="edge"))
        page = Image.new("RGB", (zone.width + 2 * talon, zone.height + 2 * talon), "white")
        page.paste(zone, (talon, talon))
        d = ImageDraw.Draw(page)
        x0, y0, x1, y1 = talon + perdu, talon + perdu, talon + perdu + tw, talon + perdu + th
        long_, ep = talon - mm(1.5), 3
        for x in (x0, x1):
            d.line([(x, 0), (x, long_)], fill="black", width=ep); d.line([(x, page.height - long_), (x, page.height)], fill="black", width=ep)
        for y in (y0, y1):
            d.line([(0, y), (long_, y)], fill="black", width=ep); d.line([(page.width - long_, y), (page.width, y)], fill="black", width=ep)
        d.text((x0, page.height - talon + mm(2)), f"Affiche+  ·  {papier} {lw}x{lh} mm  ·  fonds perdus 3 mm  ·  300 dpi", fill="black",
               font=ImageFont.load_default(size=28) if hasattr(ImageFont, "load_default") else None)
        tampon = io.BytesIO()
        page.save(tampon, format="PDF", resolution=300.0, quality=95)
        tampon.seek(0)
        dpi = round(300 * affiche.width / (affiche.width * r)) if r > 0 else 300
        journal(f"export imprimeur {papier}, définition source ≈ {dpi} dpi")
        return send_file(tampon, mimetype="application/pdf", download_name=f"affiche-{papier}-imprimeur.pdf")
    except Exception as e:
        app.logger.exception("Échec export imprimeur")
        return jsonify({"ok": False, "error": f"Export impossible : {e}"}), 500


@app.route("/effacer", methods=["POST"])
def effacer():
    """Efface l'objet peint par l'utilisateur et reconstruit le fond à sa place."""
    from flask import send_file
    import cv2
    try:
        image = lire_image_envoyee()
        image.thumbnail((1600, 1600))
        f = request.files.get("masque")
        if not f:
            return jsonify({"ok": False, "error": "Peignez d'abord l'objet à effacer."}), 400
        masque = securite.ouvrir_image(f.stream).convert("L").resize(image.size, Image.NEAREST)
        m = (np.array(masque) > 40).astype("uint8") * 255
        if m.sum() == 0:
            return jsonify({"ok": False, "error": "Peignez d'abord l'objet à effacer."}), 400
        m = cv2.dilate(m, np.ones((13, 13), np.uint8))
        rgba = np.array(image.convert("RGBA"))
        bgr = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2BGR)
        rayon = max(3, int(min(image.size) * 0.01))
        res = cv2.inpaint(bgr, m, rayon, cv2.INPAINT_TELEA)
        # deuxième passe à petite échelle pour les grandes zones (moins de traînées)
        if m.mean() / 255 > 0.02:
            petit = cv2.resize(bgr, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
            mp = cv2.resize(m, (petit.shape[1], petit.shape[0]), interpolation=cv2.INTER_NEAREST)
            rp = cv2.resize(cv2.inpaint(petit, mp, 5, cv2.INPAINT_NS), (bgr.shape[1], bgr.shape[0]), interpolation=cv2.INTER_CUBIC)
            fin = cv2.GaussianBlur(m, (0, 0), 3).astype("float32")[..., None] / 255
            res = (rp * 0.55 + res * 0.45) * fin + res * (1 - fin)
            res = np.clip(res, 0, 255).astype("uint8")
            bruit = np.random.normal(0, 3, res.shape).astype("float32") * fin
            res = np.clip(res.astype("float32") + bruit, 0, 255).astype("uint8")
        rgba[:, :, :3] = cv2.cvtColor(res, cv2.COLOR_BGR2RGB)
        sortie = Image.fromarray(rgba, "RGBA")
        tampon = io.BytesIO(); sortie.save(tampon, format="PNG", optimize=True); tampon.seek(0)
        return send_file(tampon, mimetype="image/png")
    except Exception as e:
        app.logger.exception("Échec d'effacement")
        return jsonify({"ok": False, "error": f"Effacement impossible : {e}"}), 500


# ---------- Gain de temps : dictée, légende WhatsApp, code QR, partage depuis WhatsApp ----------
GEMINI_TEXTE = os.environ.get("GEMINI_TEXT_MODEL", "gemini-flash-latest")
DICTEES_PAR_JOUR = int(os.environ.get("DICTEES_PAR_JOUR", "30"))
_quota_dictee = {}
PARTAGES = {}


def _appareil_du_jour():
    appareil = adresse(request, "")
    return (appareil, time.strftime("%Y-%m-%d"))


@app.route("/transcrire", methods=["POST"])
def transcrire():
    """Transcrit une dictée (français, haoussa, zarma…) et la rend en français. Sert quand le téléphone
    ne sait pas transcrire lui-même, ou pour les langues nationales."""
    import urllib.request
    if not GEMINI_CLE:
        return jsonify({"ok": False, "error": "La dictée en langues nationales n'est pas activée sur ce serveur."}), 503
    f = request.files.get("audio")
    if not f:
        return jsonify({"ok": False, "error": "Aucun enregistrement reçu."}), 400
    donnees = f.read()
    if len(donnees) > 6_000_000:
        return jsonify({"ok": False, "error": "Enregistrement trop long : 2 minutes au maximum."}), 400
    cle_q = _appareil_du_jour()
    if _quota_dictee.get(cle_q, 0) >= DICTEES_PAR_JOUR:
        return jsonify({"ok": False, "error": "Limite de dictées atteinte pour aujourd'hui. Écrivez votre message, ou réessayez demain."}), 429
    langue = {"ha": "haoussa", "dje": "zarma (djerma)", "fr": "français"}.get(request.form.get("langue", "fr"), "français")
    mime = (f.mimetype or "audio/webm").split(";")[0]
    consigne = (f"Cet enregistrement est en {langue} (il peut mélanger plusieurs langues). Un commerçant au Niger y décrit l'affiche qu'il veut. "
                "Écris en français ce qu'il dit, fidèlement, sans rien inventer ni résumer : noms, prix, dates, numéros et adresses exactement comme dits. "
                "Écris les nombres en chiffres. Réponds seulement par le texte.")
    corps = {"contents": [{"parts": [{"text": consigne}, {"inline_data": {"mime_type": mime, "data": base64.b64encode(donnees).decode()}}]}]}
    try:
        comptes.compter_ia()
        req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_TEXTE}:generateContent",
                                     data=json.dumps(corps).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": GEMINI_CLE})
        with urllib.request.urlopen(req, timeout=60) as r:
            rep = json.loads(r.read())
        texte = "".join(p.get("text", "") for c in rep.get("candidates", []) for p in (c.get("content") or {}).get("parts", [])).strip()
        if not texte:
            raise ValueError("rien entendu")
        _quota_dictee[cle_q] = _quota_dictee.get(cle_q, 0) + 1
        journal(f"dictée transcrite ({langue}, {len(donnees) // 1000} Ko)")
        return jsonify({"ok": True, "texte": texte[:3000]})
    except Exception as e:
        app.logger.exception("Échec de transcription")
        return jsonify({"ok": False, "error": "Je n'ai pas pu comprendre l'enregistrement. Parlez plus près du téléphone, ou écrivez votre message."}), 500


@app.route("/sous_titres", methods=["POST"])
def sous_titres():
    """Sous-titres d'un montage : un morceau d'audio (WAV 16 kHz mono, 90 s au plus) → segments horodatés.
    Le montage reste sur le téléphone : seul ce son est envoyé, puis oublié."""
    import urllib.request
    if not GEMINI_CLE:
        return jsonify({"ok": False, "error": "Les sous-titres automatiques ne sont pas activés sur ce serveur."}), 503
    f = request.files.get("audio")
    if not f:
        return jsonify({"ok": False, "error": "Aucun son reçu."}), 400
    donnees = f.read()
    if len(donnees) > 6_000_000:
        return jsonify({"ok": False, "error": "Morceau trop long."}), 400
    try:
        duree = max(0.5, min(120.0, float(request.form.get("duree", "60"))))
    except ValueError:
        duree = 60.0
    consigne = ("Transcris fidèlement ce qui est dit dans cet audio (français, ou haoussa/zarma traduits en français), en sous-titres courts. "
                f"L'audio dure {duree:.1f} secondes. Réponds UNIQUEMENT par un tableau JSON : "
                '[{"debut": secondes, "fin": secondes, "texte": "..."}], 3 à 8 mots par segment, horodatages en secondes depuis le début, '
                "dans l'ordre, sans chevauchement. N'invente rien ; si personne ne parle, réponds [].")
    corps = {"contents": [{"parts": [{"text": consigne}, {"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(donnees).decode()}}]}],
             "generationConfig": {"responseMimeType": "application/json"}}
    try:
        comptes.compter_ia()
        req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_TEXTE}:generateContent",
                                     data=json.dumps(corps).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": GEMINI_CLE})
        with urllib.request.urlopen(req, timeout=90) as r:
            rep = json.loads(r.read())
        texte = "".join(p.get("text", "") for c in rep.get("candidates", []) for p in (c.get("content") or {}).get("parts", [])).strip()
        return jsonify({"ok": True, "segments": segments_sous_titres(texte, duree)})
    except Exception:
        app.logger.exception("Échec des sous-titres")
        return jsonify({"ok": False, "error": "Je n'ai pas pu écouter ce passage. Réessayez, ou écrivez les sous-titres à la main."}), 500


def segments_sous_titres(texte, duree):
    """Nettoie la réponse : segments horodatés valides ; sinon texte réparti selon la durée."""
    texte = (texte or "").strip()
    if texte.startswith("```"):
        texte = texte.strip("`").split("\n", 1)[-1]
    segs = []
    try:
        brut = json.loads(texte)
        if isinstance(brut, dict):
            brut = brut.get("segments", [])
        for s in brut if isinstance(brut, list) else []:
            t = str(s.get("texte", "")).strip()[:160]
            d, f = float(s.get("debut", 0)), float(s.get("fin", 0))
            if t and 0 <= d < f <= duree + 1:
                segs.append({"debut": round(d, 2), "fin": round(min(f, duree), 2), "texte": t})
    except Exception:
        mots = [m for m in re.split(r"\s+", texte) if m][:600]
        if mots:
            pas = duree / max(1, (len(mots) + 5) // 6)
            for i in range(0, len(mots), 6):
                k = i // 6
                segs.append({"debut": round(k * pas, 2), "fin": round(min(duree, (k + 1) * pas), 2), "texte": " ".join(mots[i:i + 6]), "estime": True})
    segs.sort(key=lambda s: s["debut"])
    return segs[:400]


@app.route("/montage/regles")
def montage_regles():
    """Le montage est gratuit avec la mention « Fait avec Affiche+ » ; sans mention, 20 points (si les comptes sont actifs)."""
    return jsonify({"ok": True, "comptes": bool(comptes.BASE_OK), "cout_sans_mention": comptes.COUTS_EXPORT["/montage/sans_mention"]})


@app.route("/montage/mots", methods=["POST"])
def montage_mots():
    """Serveur renforcé : un morceau de son (WAV 16 kHz mono, 90 s au plus) → sous-titres avec l'heure de chaque mot,
    hésitations (euh, hum) et répétitions. Le son est effacé aussitôt."""
    f = request.files.get("audio")
    if not f:
        return jsonify({"ok": False, "error": "Aucun son reçu."}), 400
    duree = _nombre(request.form.get("duree"), 0.5, 95, 90.0)
    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        f.save(tmp.name)
        try:
            r = renforce.transcrire_mots(tmp.name, request.form.get("langue", "fr"), duree)
        except renforce.Indisponible as e:
            return jsonify({"ok": False, "code": "renforce", "error": str(e)}), 503
        except renforce.Occupe as e:
            return jsonify({"ok": False, "code": "occupe", "error": str(e)}), 503
        except Exception:
            app.logger.exception("Échec des mots exacts")
            return jsonify({"ok": False, "error": "Je n'ai pas pu écouter ce passage. Réessayez."}), 500
    journal(f"mots exacts : {len(r['segments'])} lignes en {r['secondes']} s")
    return jsonify({"ok": True, **r})


def _traitement_fichier(champ, suffixe, sortie_suffixe, traiter, mime, nom):
    f = request.files.get(champ)
    if not f:
        return jsonify({"ok": False, "error": "Aucun fichier reçu."}), 400
    with tempfile.TemporaryDirectory() as dossier:
        entree, sortie = os.path.join(dossier, "entree" + suffixe), os.path.join(dossier, "sortie" + sortie_suffixe)
        f.save(entree)
        try:
            info = traiter(entree, sortie)
        except (renforce.Indisponible, renforce.Occupe) as e:
            return jsonify({"ok": False, "code": "renforce" if isinstance(e, renforce.Indisponible) else "occupe", "error": str(e)}), 503
        except subprocess.TimeoutExpired:
            return jsonify({"ok": False, "error": "Passage trop long pour ce serveur : coupez-le en morceaux plus courts."}), 413
        except Exception:
            app.logger.exception("Échec du traitement " + nom)
            return jsonify({"ok": False, "error": "Traitement impossible sur ce fichier."}), 500
        donnees = open(sortie, "rb").read()
    journal(f"{nom} : {len(donnees) // 1000} Ko en {info.get('secondes')} s")
    rep = Response(donnees, mimetype=mime)
    rep.headers["X-Traitement"] = json.dumps(info)
    return rep


@app.route("/montage/stabiliser", methods=["POST"])
def montage_stabiliser():
    """Serveur renforcé : stabilise un passage vidéo (720p, 60 s au plus) et le renvoie en MP4."""
    debut = _nombre(request.form.get("debut"), 0, 36000, 0.0)
    fin = _nombre(request.form.get("fin"), 0, 36000, None)
    if fin is not None and fin - debut > 61:
        return jsonify({"ok": False, "error": "Stabilisez un passage de 60 s au plus : scindez d'abord le clip."}), 400
    force = request.form.get("force", "normale")
    return _traitement_fichier("video", ".mp4", ".mp4", lambda e, s: renforce.stabiliser(e, s, force, debut, fin), "video/mp4", "stabilisation")


@app.route("/montage/debruiter", methods=["POST"])
def montage_debruiter():
    """Serveur renforcé : nettoie la voix d'un passage (WAV, 2 min au plus) et la renvoie en WAV 48 kHz."""
    force = request.form.get("force", "normale")
    return _traitement_fichier("audio", ".wav", ".wav", lambda e, s: renforce.debruiter(e, s, force), "audio/wav", "débruitage")


@app.route("/montage/sans_mention", methods=["POST"])
def montage_sans_mention():
    """Le débit éventuel est fait par comptes.controler / comptes.apres."""
    return jsonify({"ok": True})


# ------------------------------------------------------------------ montage : assistant, sous-titres IA, voix de synthèse
MONTAGE_PAR_JOUR = int(os.environ.get("MONTAGE_IA_PAR_JOUR", "40"))
_quota_montage = {}
MT_TRANSITIONS = ["aucune", "fondu", "glisse", "pousse", "zoom", "volet", "flou"]
MT_AMBIANCES = ["lancement", "message", "guide", "appli", "explication"]
MT_FORMATS = ["9:16", "1:1", "4:5", "16:9"]
MT_STYLES_ST = ["simple", "bande", "pastille", "surligne"]
MT_FILTRES = ["aucun", "eclat", "chaud", "froid", "nb", "vintage", "cinema"]
MT_ACTIONS = ["supprimer_silences", "couper", "garder_intervalles", "ordonner", "ajouter_texte", "ajouter_transition", "musique",
              "volume", "format", "vitesse", "sous_titres_style", "mots_importants", "filtre", "aller_a", "version_courte",
              "bandeau", "titre_intro", "recadrer_sujet", "scinder_plans", "creer_sous_titres"]


def _quota_montage_ok():
    cle_q = _appareil_du_jour()
    if _quota_montage.get(cle_q, 0) >= MONTAGE_PAR_JOUR:
        return None
    return cle_q


def _nombre(v, mini, maxi, defaut=None):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return defaut
    if x != x:
        return defaut
    return max(mini, min(maxi, x))


def nettoyer_actions(brutes, duree, ids_clips, ids_segments):
    """Ne garde que des actions connues, avec des paramètres bornés : le navigateur les applique ensuite (annulables)."""
    out = []
    for a in (brutes or [])[:40]:
        if not isinstance(a, dict):
            continue
        t = a.get("type")
        if t not in MT_ACTIONS:
            continue
        r = {"type": t}
        if t == "supprimer_silences":
            r["seuil_db"] = _nombre(a.get("seuil_db"), -60, -20, -38)
            r["duree_min"] = _nombre(a.get("duree_min"), 0.2, 5, 0.6)
        elif t == "couper":
            d, f = _nombre(a.get("debut"), 0, duree), _nombre(a.get("fin"), 0, duree)
            if d is None or f is None or f - d < 0.05:
                continue
            r.update(debut=d, fin=f)
        elif t == "garder_intervalles":
            iv = []
            for x in (a.get("intervalles") or [])[:60]:
                if isinstance(x, (list, tuple)) and len(x) == 2:
                    d, f = _nombre(x[0], 0, duree), _nombre(x[1], 0, duree)
                    if d is not None and f is not None and f - d >= 0.2:
                        iv.append([d, f])
            if not iv:
                continue
            r["intervalles"] = iv
        elif t == "ordonner":
            ordre = [i for i in (a.get("ordre") or []) if i in ids_clips]
            if len(set(ordre)) != len(ids_clips):
                continue
            r["ordre"] = ordre
        elif t in ("ajouter_texte", "bandeau", "titre_intro"):
            texte = str(a.get("texte") or a.get("titre") or "").strip()[:120]
            if not texte:
                continue
            r["texte"] = texte
            r["sous"] = str(a.get("sous") or "").strip()[:80]
            r["debut"] = _nombre(a.get("debut"), 0, duree, 0)
            r["fin"] = _nombre(a.get("fin"), 0, duree + 10, min(duree, (r["debut"] or 0) + 3))
            if r["fin"] - r["debut"] < 0.4:
                r["fin"] = r["debut"] + 2.5
            r["duree"] = _nombre(a.get("duree"), 1, 8, 3)
            r["position"] = a.get("position") if a.get("position") in ("haut", "centre", "bas") else "centre"
            r["style"] = a.get("style") if a.get("style") in ("titre", "sous", "mot") else "titre"
        elif t == "ajouter_transition":
            r["transition"] = a.get("transition") if a.get("transition") in MT_TRANSITIONS else "fondu"
            r["duree"] = _nombre(a.get("duree"), 0.2, 1.5, 0.4)
        elif t == "musique":
            r["ambiance"] = a.get("ambiance") if a.get("ambiance") in MT_AMBIANCES else "message"
            r["volume"] = _nombre(a.get("volume"), 0.05, 1.5, 0.5)
            r["attenuation"] = bool(a.get("attenuation", True))
        elif t == "volume":
            r["cible"] = a.get("cible") if a.get("cible") in ("clips", "musique", "voix", "effet", "incrustations") else "musique"
            r["valeur"] = _nombre(a.get("valeur"), 0, 2, 1)
        elif t == "format":
            if a.get("format") not in MT_FORMATS:
                continue
            r["format"] = a["format"]
        elif t == "vitesse":
            r["clip"] = a.get("clip") if a.get("clip") in ids_clips else None
            r["valeur"] = _nombre(a.get("valeur"), 0.5, 2, 1)
        elif t == "sous_titres_style":
            if a.get("style") not in MT_STYLES_ST:
                continue
            r["style"] = a["style"]
        elif t == "mots_importants":
            m = {}
            for k, v in (a.get("mots") or {}).items() if isinstance(a.get("mots"), dict) else []:
                if k in ids_segments and isinstance(v, list):
                    m[k] = [int(i) for i in v if isinstance(i, (int, float)) and 0 <= i < 40][:6]
            if not m:
                continue
            r["mots"] = m
        elif t == "filtre":
            r["nom"] = a.get("nom") if a.get("nom") in MT_FILTRES else "eclat"
            r["partout"] = bool(a.get("partout", True))
        elif t == "aller_a":
            r["temps"] = _nombre(a.get("temps"), 0, duree, 0)
            r["raison"] = str(a.get("raison") or "")[:200]
        elif t == "version_courte":
            r["duree"] = _nombre(a.get("duree"), 5, 600, 60)
        elif t == "recadrer_sujet":
            r["clip"] = a.get("clip") if a.get("clip") in ids_clips else None
        out.append(r)
    return out


ACTIONS_SCHEMA = {"type": "object", "properties": {
    "type": {"type": "string", "enum": MT_ACTIONS},
    "seuil_db": {"type": "number"}, "duree_min": {"type": "number"},
    "debut": {"type": "number", "description": "secondes sur la frise"}, "fin": {"type": "number"},
    "intervalles": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}, "description": "passages [début, fin] à garder, dans l'ordre"},
    "ordre": {"type": "array", "items": {"type": "string"}, "description": "tous les identifiants de clips, dans le nouvel ordre"},
    "texte": {"type": "string"}, "sous": {"type": "string"}, "duree": {"type": "number"},
    "position": {"type": "string", "enum": ["haut", "centre", "bas"]}, "style": {"type": "string"},
    "transition": {"type": "string", "enum": MT_TRANSITIONS}, "ambiance": {"type": "string", "enum": MT_AMBIANCES},
    "volume": {"type": "number"}, "attenuation": {"type": "boolean"},
    "cible": {"type": "string", "enum": ["clips", "musique", "voix", "effet", "incrustations"]}, "valeur": {"type": "number"},
    "format": {"type": "string", "enum": MT_FORMATS}, "clip": {"type": "string"},
    "mots": {"type": "object", "description": "identifiant de sous-titre → positions (0 = premier mot) des mots importants"},
    "nom": {"type": "string", "enum": MT_FILTRES}, "partout": {"type": "boolean"},
    "temps": {"type": "number"}, "raison": {"type": "string"}},
    "required": ["type"]}


@app.route("/montage/assistant", methods=["POST"])
def montage_assistant():
    """Assistant de montage : la demande + un résumé du projet → des actions JSON contrôlées (jamais une vidéo figée)."""
    d = request.get_json(silent=True) or {}
    if not claude_disponible():
        return jsonify({"ok": False, "error": "L'assistant n'est pas activé sur ce serveur."}), 503
    mode = d.get("mode") if d.get("mode") in ("commande", "auto", "serie") else "commande"
    demande = str(d.get("demande", "")).strip()[:1200]
    if mode == "commande" and len(demande) < 3:
        return jsonify({"ok": False, "error": "Dites ce que vous voulez changer."}), 400
    resume = d.get("resume") or {}
    try:
        duree = float(resume.get("duree") or 0)
    except (TypeError, ValueError):
        duree = 0
    clips = [c for c in (resume.get("clips") or []) if isinstance(c, dict)][:80]
    segments = [s for s in (resume.get("segments") or []) if isinstance(s, dict)][:400]
    ids_clips = [str(c.get("id")) for c in clips]
    ids_segments = {str(s.get("id")) for s in segments}
    cle_q = _quota_montage_ok()
    if not cle_q:
        return jsonify({"ok": False, "error": "Limite de demandes atteinte pour aujourd'hui. Réessayez demain."}), 429
    projet = json.dumps({"format": resume.get("format"), "duree": round(duree, 2), "clips": clips,
                         "transcription": [{"id": s.get("id"), "debut": s.get("debut"), "fin": s.get("fin"), "texte": str(s.get("texte", ""))[:160]} for s in segments],
                         "textes": (resume.get("textes") or [])[:30], "musique": bool(resume.get("musique")),
                         "objectif": resume.get("objectif")}, ensure_ascii=False)[:60000]
    try:
        if mode == "serie":
            outil = {"name": "declinaisons", "description": "Passages à extraire et texte de publication.", "input_schema": {"type": "object", "properties": {
                "extraits": {"type": "array", "description": "3 passages [début, fin] d'environ 30 s, les plus forts, sans couper une phrase", "items": {"type": "array", "items": {"type": "number"}}},
                "version_60": {"type": "array", "description": "passages [début, fin] à garder, dans l'ordre, pour une version d'environ 60 s", "items": {"type": "array", "items": {"type": "number"}}},
                "titre_miniature": {"type": "string", "description": "3 à 6 mots accrocheurs pour la miniature"},
                "texte_publication": {"type": "string", "description": "texte de publication (4 à 6 lignes, 3 hashtags)"}},
                "required": ["extraits", "titre_miniature", "texte_publication"]}}
            consignes = ("Tu prépares les déclinaisons d'une vidéo pour les réseaux sociaux au Niger. Choisis dans la transcription horodatée "
                         "les passages les plus forts. Utilise uniquement les temps et les mots fournis ; n'invente ni chiffre ni nom ni contact.")
            r = appeler_claude(consignes, projet, outil, max_tokens=1200)
            iv = lambda l: [[_nombre(x[0], 0, duree), _nombre(x[1], 0, duree)] for x in (l or []) if isinstance(x, (list, tuple)) and len(x) == 2]
            ext = [x for x in iv(r.get("extraits")) if None not in x and x[1] - x[0] >= 3][:3]
            v60 = [x for x in iv(r.get("version_60")) if None not in x and x[1] - x[0] >= 0.5][:40]
            _quota_montage[cle_q] = _quota_montage.get(cle_q, 0) + 1
            return jsonify({"ok": True, "extraits": ext, "version_60": v60, "titre_miniature": str(r.get("titre_miniature", ""))[:60],
                            "texte_publication": str(r.get("texte_publication", ""))[:1200]})
        outil = {"name": "montage", "description": "Actions de montage à appliquer sur la frise.", "input_schema": {"type": "object", "properties": {
            "message": {"type": "string", "description": "Ce que tu proposes, en une ou deux phrases simples, en vouvoyant."},
            "actions": {"type": "array", "items": ACTIONS_SCHEMA}}, "required": ["message", "actions"]}}
        consignes = (
            "Tu es l'assistant de montage vidéo d'Affiche+ (commerçants, formateurs, institutions au Niger). Tu reçois un résumé du projet "
            "(clips sur la frise avec leurs temps en secondes, transcription horodatée si elle existe) et une demande. Réponds par des actions "
            "de la liste, appliquées dans l'ordre, que l'utilisateur pourra annuler. Règles : n'utilise que les identifiants et les temps fournis ; "
            "n'invente jamais de prix, de numéro, de nom ou de chiffre ; textes courts en français ; pour garder des passages, utilise "
            "garder_intervalles (temps de la frise) ; pour une version courte sans transcription, utilise version_courte ; pour retrouver un passage, "
            "utilise aller_a ; pour mettre en valeur des mots, mots_importants (identifiants de sous-titres) puis sous_titres_style « surligne » si utile ; "
            "s'il n'y a pas de transcription et qu'il en faut une, ajoute creer_sous_titres. Reste sobre : pas d'effets excessifs.")
        if mode == "auto":
            demande = (demande + "\n" if demande else "") + ("Fais une première version complète du montage en suivant l'objectif donné "
                                                            "(structure, durée visée, rythme, textes d'accroche et d'appel à l'action, transitions, musique).")
        r = appeler_claude(consignes, f"Projet : {projet}\n\nDemande : {demande}", outil, max_tokens=1800)
        actions = nettoyer_actions(r.get("actions"), duree, ids_clips, ids_segments)
        _quota_montage[cle_q] = _quota_montage.get(cle_q, 0) + 1
        journal(f"assistant de montage ({mode}) : {demande[:60]!r} → {len(actions)} actions")
        return jsonify({"ok": True, "message": str(r.get("message", ""))[:400], "actions": actions})
    except Exception:
        app.logger.exception("Échec de l'assistant de montage")
        return jsonify({"ok": False, "error": "L'assistant n'a pas pu répondre. Réessayez dans un instant."}), 500


ST_LANGUES = {"fr": "français", "en": "anglais", "ha": "haoussa (hausa)", "ar": "arabe"}


@app.route("/montage/sous_titres_ia", methods=["POST"])
def montage_sous_titres_ia():
    """Sous-titres : traduction, correction orthographique ou mots importants (texte seulement, segments gardés)."""
    d = request.get_json(silent=True) or {}
    if not claude_disponible():
        return jsonify({"ok": False, "error": "Cette fonction n'est pas activée sur ce serveur."}), 503
    mode = d.get("mode") if d.get("mode") in ("traduire", "corriger", "importants") else None
    langue = d.get("langue") if d.get("langue") in ST_LANGUES else "fr"
    segs = [{"id": str(s.get("id")), "texte": str(s.get("texte", ""))[:200]} for s in (d.get("segments") or []) if isinstance(s, dict)][:300]
    if not mode or not segs:
        return jsonify({"ok": False, "error": "Rien à traiter."}), 400
    cle_q = _quota_montage_ok()
    if not cle_q:
        return jsonify({"ok": False, "error": "Limite atteinte pour aujourd'hui. Réessayez demain."}), 429
    if mode == "importants":
        outil = {"name": "mots", "description": "Mots importants de chaque sous-titre.", "input_schema": {"type": "object", "properties": {
            "mots": {"type": "array", "items": {"type": "object", "properties": {"id": {"type": "string"}, "positions": {"type": "array", "items": {"type": "integer"}}}, "required": ["id", "positions"]}}},
            "required": ["mots"]}}
        consignes = "Pour chaque sous-titre, donne la position (0 = premier mot, mots séparés par des espaces) d'un ou deux mots clés au plus. Saute les sous-titres sans mot clé."
    else:
        outil = {"name": "textes", "description": "Sous-titres réécrits.", "input_schema": {"type": "object", "properties": {
            "segments": {"type": "array", "items": {"type": "object", "properties": {"id": {"type": "string"}, "texte": {"type": "string"}}, "required": ["id", "texte"]}}},
            "required": ["segments"]}}
        consignes = (f"Traduis chaque sous-titre en {ST_LANGUES[langue]}, court et naturel, même sens, sans rien ajouter. Garde les noms propres, chiffres et numéros."
                     if mode == "traduire" else
                     "Corrige l'orthographe, la grammaire et la ponctuation de chaque sous-titre sans changer le sens ni le style oral. Ne rajoute rien.")
    try:
        r = appeler_claude(consignes, json.dumps(segs, ensure_ascii=False), outil, max_tokens=4000)
        _quota_montage[cle_q] = _quota_montage.get(cle_q, 0) + 1
        ids = {s["id"] for s in segs}
        if mode == "importants":
            mots = {str(x.get("id")): [int(p) for p in (x.get("positions") or []) if isinstance(p, (int, float))][:3]
                    for x in (r.get("mots") or []) if isinstance(x, dict) and str(x.get("id")) in ids}
            return jsonify({"ok": True, "mots": mots})
        res = {str(x.get("id")): str(x.get("texte", ""))[:220] for x in (r.get("segments") or []) if isinstance(x, dict) and str(x.get("id")) in ids}
        return jsonify({"ok": True, "textes": res, "langue": langue,
                        "avertissement": "Relisez attentivement : la traduction en haoussa et en arabe n'est pas garantie." if langue in ("ha", "ar") and mode == "traduire" else ""})
    except Exception:
        app.logger.exception("Échec sous-titres IA")
        return jsonify({"ok": False, "error": "Traitement impossible pour le moment. Réessayez dans un instant."}), 500


GEMINI_TTS = os.environ.get("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
VOIX_TTS = ["Kore", "Aoede", "Charon", "Puck"]


@app.route("/montage/voix_synthese", methods=["POST"])
def montage_voix_synthese():
    """Voix off de synthèse (texte → WAV). Pas de clonage de voix."""
    import urllib.request
    d = request.get_json(silent=True) or {}
    if not GEMINI_CLE:
        return jsonify({"ok": False, "error": "La voix de synthèse n'est pas activée sur ce serveur."}), 503
    texte = str(d.get("texte", "")).strip()[:900]
    voix = d.get("voix") if d.get("voix") in VOIX_TTS else "Kore"
    if len(texte) < 2:
        return jsonify({"ok": False, "error": "Écrivez le texte à lire."}), 400
    cle_q = _quota_montage_ok()
    if not cle_q:
        return jsonify({"ok": False, "error": "Limite atteinte pour aujourd'hui. Réessayez demain."}), 429
    corps = {"contents": [{"parts": [{"text": texte}]}],
             "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voix}}}}}
    try:
        comptes.compter_ia()
        req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_TTS}:generateContent",
                                     data=json.dumps(corps).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": GEMINI_CLE})
        with urllib.request.urlopen(req, timeout=90) as r:
            rep = json.loads(r.read())
        part = next((p for c in rep.get("candidates", []) for p in (c.get("content") or {}).get("parts", []) if p.get("inlineData") or p.get("inline_data")), None)
        if not part:
            raise ValueError("pas d'audio")
        inl = part.get("inlineData") or part.get("inline_data")
        pcm = base64.b64decode(inl.get("data", ""))
        m = re.search(r"rate=(\d+)", inl.get("mimeType") or inl.get("mime_type") or "")
        taux = int(m.group(1)) if m else 24000
        import struct
        entete = b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, taux, taux * 2, 2, 16) + b"data" + struct.pack("<I", len(pcm))
        _quota_montage[cle_q] = _quota_montage.get(cle_q, 0) + 1
        journal(f"voix de synthèse ({voix}, {len(texte)} caractères)")
        from flask import Response
        return Response(entete + pcm, mimetype="audio/wav")
    except Exception:
        app.logger.exception("Échec voix de synthèse")
        return jsonify({"ok": False, "error": "La voix n'a pas pu être créée. Réessayez, ou enregistrez-vous au micro."}), 500


@app.route("/sw.js")
def service_worker():
    """Service worker à la racine : le montage s'ouvre même sans connexion."""
    with open(os.path.join(app.root_path, "static", "sw.js"), encoding="utf-8") as f:
        code = f.read().replace("__VERSION__", VERSION_APPLI)
    rep = Response(code, mimetype="application/javascript")
    rep.headers["Service-Worker-Allowed"] = "/"
    rep.headers["Cache-Control"] = "no-cache"
    return rep


@app.route("/legende", methods=["POST"])
def legende():
    """Texte prêt à coller sous l'affiche sur WhatsApp ou Facebook."""
    donnees = request.get_json(silent=True) or {}
    modele = MODELES.get(donnees.get("modele", ""))
    textes = {k: str(v)[:400] for k, v in (donnees.get("textes") or {}).items() if str(v).strip()}
    if not modele or not textes:
        return jsonify({"ok": False, "error": "Rien à décrire."}), 400
    if not claude_disponible():
        return jsonify({"ok": False, "error": "indisponible"}), 503
    outil = {"name": "legende", "description": "Textes de publication.", "input_schema": {"type": "object", "properties": {
        "statut": {"type": "string", "description": "Texte court pour un statut ou un groupe WhatsApp (3 à 5 lignes)."},
        "facebook": {"type": "string", "description": "Texte pour une publication Facebook (5 à 8 lignes, 3 à 5 hashtags à la fin)."}},
        "required": ["statut", "facebook"]}}
    consignes = ("Tu écris le texte qui accompagne une affiche publiée sur WhatsApp et Facebook par une entreprise au Niger. "
                 "Français simple et chaleureux, phrases courtes, 2 à 4 émojis bien choisis, un appel à l'action clair (appeler, écrire, passer). "
                 "Reprends exactement les informations fournies (prix, dates, numéros, adresse) : n'invente rien, aucune promesse ni chiffre en plus.\n"
                 + REGLES_FORMAT)
    contenu = json.dumps({"type_d_affiche": modele["nom"], "informations": {ch["label"]: textes[ch["cle"]] for ch in modele["champs"] if ch["cle"] in textes}},
                         ensure_ascii=False)
    try:
        r = appeler_claude(consignes, contenu, outil, max_tokens=700, modele=MODELE_CLAUDE)
        return jsonify({"ok": True, "statut": str(r.get("statut", ""))[:1200], "facebook": str(r.get("facebook", ""))[:2000]})
    except Exception as e:
        app.logger.exception("Échec de légende")
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/qr")
def code_qr():
    """Code QR (PNG) : discussion WhatsApp, site, page Facebook…"""
    from flask import send_file
    import qrcode
    texte = request.args.get("texte", "")[:500]
    if not texte:
        return jsonify({"ok": False, "error": "Rien à encoder."}), 400
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=16, border=2)
    qr.add_data(texte); qr.make(fit=True)
    image = qr.make_image(fill_color=request.args.get("couleur", "#111111")[:7] if re.match(r"^#[0-9a-fA-F]{6}$", request.args.get("couleur", "")) else "#111111",
                          back_color="white").convert("RGB")
    tampon = io.BytesIO(); image.save(tampon, format="PNG"); tampon.seek(0)
    return send_file(tampon, mimetype="image/png")


@app.route("/partage", methods=["POST"])
def recevoir_partage():
    """Cible de partage : WhatsApp (ou la galerie) → Affiche+. Garde le contenu 30 minutes."""
    from flask import redirect
    cle = uuid.uuid4().hex[:16]
    texte = " ".join(x for x in (request.form.get("title", ""), request.form.get("text", ""), request.form.get("url", "")) if x).strip()[:3000]
    image = None
    for f in request.files.getlist("image")[:1]:
        if f and f.filename:
            try:
                im = ImageOps.exif_transpose(securite.ouvrir_image(f.stream)).convert("RGB")
                im.thumbnail((1800, 1800))
                tampon = io.BytesIO(); im.save(tampon, format="JPEG", quality=90); image = tampon.getvalue()
            except Exception:
                pass
    for k in [k for k, v in PARTAGES.items() if time.time() - v["quand"] > 1800]:
        PARTAGES.pop(k, None)
    PARTAGES[cle] = {"quand": time.time(), "texte": texte, "image": image}
    return redirect(f"/?partage={cle}", code=303)


@app.route("/partage/<cle>")
def lire_partage(cle):
    p = PARTAGES.get(cle)
    if not p:
        return jsonify({"ok": False}), 404
    return jsonify({"ok": True, "texte": p["texte"], "image": f"/partage/{cle}/image" if p["image"] else None})


@app.route("/partage/<cle>/image")
def image_partage(cle):
    from flask import send_file
    p = PARTAGES.get(cle)
    if not p or not p["image"]:
        return "", 404
    return send_file(io.BytesIO(p["image"]), mimetype="image/jpeg")


# ---------- Traduire l'affiche ----------
LANGUES = {"en": "anglais", "fr": "français", "ha": "haoussa (orthographe latine standard du Niger)", "dje": "zarma (djerma)", "ar": "arabe"}


@app.route("/traduire", methods=["POST"])
def traduire():
    d = request.get_json(silent=True) or {}
    base = MODELES.get(d.get("modele", ""))
    langue = d.get("langue")
    if not base or langue not in LANGUES:
        return jsonify({"ok": False, "error": "Langue ou modèle inconnu."}), 400
    if not claude_disponible():
        return jsonify({"ok": False, "error": "La traduction n'est pas activée sur ce serveur."}), 503
    m = etendre(base, d.get("textes"))
    textes = {k: str(v)[:400] for k, v in (d.get("textes") or {}).items() if str(v).strip()}
    zones_ = {ch["cle"]: {"role": ch["label"], "max": ch["max"], "texte": textes[ch["cle"]]} for ch in m["champs"] if ch["cle"] in textes}
    if not zones_:
        return jsonify({"ok": False, "error": "Il n'y a pas encore de texte à traduire."}), 400
    outil = {"name": "traduction", "description": "Textes traduits, zone par zone.", "input_schema": {"type": "object", "properties": {
        "valeurs": {"type": "object", "properties": {k: {"type": "string"} for k in zones_}},
        "remarque": {"type": "string", "description": "Une phrase courte au client s'il faut vérifier quelque chose (mot difficile), sinon vide."}},
        "required": ["valeurs"]}}
    consignes = (f"Traduis les textes de cette affiche en {LANGUES[langue]}, pour des lecteurs au Niger. Garde le ton publicitaire, "
                 "des phrases courtes et naturelles, pas du mot à mot. Ne traduis pas : noms de marque, noms de personnes, numéros de téléphone, "
                 "adresses, prix, dates en chiffres, sites et comptes de réseaux sociaux. Garde les *astérisques* autour des mêmes mots. "
                 "Respecte la longueur maximale de chaque zone (un peu plus courte si possible).")
    try:
        r = appeler_claude(consignes, json.dumps(zones_, ensure_ascii=False), outil, max_tokens=2000)
    except Exception:
        app.logger.exception("Échec de traduction")
        return jsonify({"ok": False, "error": "Traduction impossible pour le moment. Réessayez."}), 500
    valeurs = {k: str(v)[: zones_[k]["max"] + 20] for k, v in (r.get("valeurs") or {}).items() if k in zones_ and str(v).strip()}
    journal(f"traduction en {langue} : {len(valeurs)} zone(s)")
    return jsonify({"ok": True, "valeurs": valeurs, "remarque": str(r.get("remarque", ""))[:300], "rtl": langue == "ar"})


# ---------- Discuter avec l'IA dans l'éditeur (« Ajuster ») ----------
PRIX_IA = int(os.environ.get("PRIX_IA", "100"))   # frais indiqué au client par utilisation de l'IA, en F CFA
MODELE_CHAT = os.environ.get("CLAUDE_MODEL_CHAT", MODELE_CLAUDE)
CHATS_PAR_JOUR = int(os.environ.get("CHATS_PAR_JOUR", "60"))
_quota_chat = {}
CONSIGNES_CHAT = """Tu es l'assistant de mise en page d'Affiche+, au Niger. Le client regarde son affiche dans l'éditeur et te dit,
en français simple, ce qu'il veut changer. Tu réponds par des ACTIONS précises sur l'affiche, et par une phrase courte et chaleureuse
qui dit ce que tu as fait (en vouvoyant).

Tu reçois : la taille de l'affiche en pixels, la liste des éléments visibles (clé, description, type, position x/y, largeur/hauteur),
les retouches déjà faites, les textes des zones (champ → valeur), les couleurs, et la conversation.

Actions possibles :
- « retouche » sur un élément (clé exacte de la liste) : x, y = décalage TOTAL en pixels depuis la place d'origine (reprends la valeur
  actuelle et ajoute-y le déplacement voulu) ; s = échelle (1 = taille d'origine, 0.2 à 4) ;
  sw, sh = étirer en largeur ou en hauteur seulement (formes, bandes, cadres, images ; 0.2 à 4) ; c = couleur du texte ou de la forme ;
  ta = alignement du texte (l, c, r) ; ls = espacement des lettres en em (-0.1 à 0.6) ; lh = interligne (0.7 à 2.5) ; arc = texte courbé en degrés (-180 à 180, positif = vers le haut) ;
  bz, bx, by = recadrer une photo dans sa place (zoom 1 à 4, position 0 à 1) ;
  ds = ombre portée (1 douce, 2 forte, 3 lueur blanche) ; bg = couleur de pastille derrière un texte ;
  f = couleur du fond du bloc ; h = 1 pour masquer, 0 pour réafficher ; r = rotation en degrés ; o = opacité 0.05 à 1 ;
  ff = police parmi Poppins, Montserrat, Anton, Archivo Black, Playfair Display, Lilita One, Caveat, Great Vibes ;
  fw = graisse 400 ou 900 ; fi = 1 italique ; m = "h", "v" ou "hv" pour retourner en miroir, "" pour annuler ;
  tc + tw = couleur et épaisseur du contour du texte ; to = 1 ombre douce, 2 relief ; td = [couleur haut, couleur bas] dégradé ;
  z = 1 premier plan, -1 arrière-plan ; reset = true pour remettre l'élément comme à l'origine.
- « texte » : change le texte d'une zone (champ = clé de zone exacte, valeur = nouveau texte, sans dépasser sa longueur max).
- « couleurs » : principale, accent (couleurs de toute l'affiche) et/ou fond (arrière-plan) en #RRGGBB.
- « ajout_texte » : ajoute un texte libre (texte, et facultatif : x, y = décalage depuis le centre, couleur, police).

Règles :
- Ne fais que ce qui est demandé. Pour « plus grand », multiplie l'échelle actuelle par 1,2 à 1,4 ; « un peu » = 1,1.
- Pour placer un élément (« en haut à droite »), calcule x, y à partir de sa position et de la taille de l'affiche, en gardant une marge de 5 %.
- N'invente jamais de prix, date, numéro ou nom : si la demande en a besoin et ne le donne pas, demande-le dans ta réponse sans agir.
- Garde les textes lisibles : bon contraste entre texte et fond.
- Si la demande est floue (plusieurs éléments possibles), pose une question courte au lieu d'agir.
- Couleurs toujours en #RRGGBB."""


@app.route("/chat_editeur", methods=["POST"])
def chat_editeur():
    d = request.get_json(silent=True) or {}
    modele = MODELES.get(d.get("modele", ""))
    if not modele:
        return jsonify({"ok": False, "error": "Modèle inconnu."}), 400
    if not claude_disponible():
        return jsonify({"ok": False, "error": "L'assistant n'est pas activé sur ce serveur."}), 503
    message = str(d.get("message", "")).strip()[:600]
    if not message:
        return jsonify({"ok": False, "error": "Écrivez ce que vous voulez changer."}), 400
    cle_q = _appareil_du_jour()
    if _quota_chat.get(cle_q, 0) >= CHATS_PAR_JOUR:
        return jsonify({"ok": False, "error": "Limite de messages à l'assistant atteinte pour aujourd'hui."}), 429
    m = etendre(modele, d.get("textes"))
    elements = []
    for e in (d.get("elements") or [])[:80]:
        try:
            elements.append({"cle": str(e["cle"])[:300], "description": str(e.get("description", ""))[:80], "type": str(e.get("type", ""))[:12],
                             "x": round(float(e.get("x", 0))), "y": round(float(e.get("y", 0))), "l": round(float(e.get("l", 0))), "h": round(float(e.get("h", 0)))})
        except (KeyError, TypeError, ValueError):
            continue
    cles_ok = {e["cle"] for e in elements} | {"@fond"}
    zones_ = {ch["cle"]: {"role": ch["label"], "max": ch["max"], "valeur": str((d.get("textes") or {}).get(ch["cle"], ""))[:400]} for ch in m["champs"]}
    historique = [{"de": str(h.get("de", ""))[:10], "texte": str(h.get("texte", ""))[:400]} for h in (d.get("historique") or [])[-8:]]
    proprietes_retouche = {k: {} for k in ("x", "y", "s", "sw", "sh", "c", "f", "h", "r", "o", "ff", "fw", "fi", "m", "tc", "tw", "to", "td", "z", "ta", "ls", "lh", "arc", "bz", "bx", "by", "ds", "bg", "reset")}
    outil = {"name": "modifier_affiche", "description": "Modifications à appliquer à l'affiche, et réponse au client.", "input_schema": {
        "type": "object", "properties": {
            "reponse": {"type": "string", "description": "Une ou deux phrases au client : ce qui a été fait, ou la question à poser."},
            "actions": {"type": "array", "items": {"type": "object", "properties": {
                "type": {"type": "string", "enum": ["retouche", "texte", "couleurs", "ajout_texte"]},
                "cle": {"type": "string", "description": "Pour « retouche » : clé exacte de l'élément."},
                "changements": {"type": "object", "properties": proprietes_retouche, "description": "Pour « retouche »."},
                "champ": {"type": "string", "description": "Pour « texte » : clé de la zone."},
                "valeur": {"type": "string", "description": "Pour « texte » : nouveau texte."},
                "principale": {"type": "string"}, "accent": {"type": "string"}, "fond": {"type": "string"},
                "texte": {"type": "string", "description": "Pour « ajout_texte »."},
                "x": {"type": "number"}, "y": {"type": "number"}, "couleur": {"type": "string"}, "police": {"type": "string"}},
                "required": ["type"]}}},
        "required": ["reponse", "actions"]}}
    contenu = json.dumps({"affiche": {"nom": m["nom"], "largeur": m["largeur"], "hauteur": m["hauteur"]},
                          "elements": elements, "retouches_actuelles": d.get("retouches") or {}, "zones": zones_,
                          "couleurs": d.get("couleurs") or m["couleurs"], "conversation": historique, "demande": message}, ensure_ascii=False)
    try:
        r = appeler_claude(CONSIGNES_CHAT, contenu[:60000], outil, max_tokens=1500, modele=MODELE_CHAT)
    except Exception:
        app.logger.exception("Échec de l'assistant")
        return jsonify({"ok": False, "error": "L'assistant ne répond pas pour le moment. Réessayez."}), 500
    actions = []
    maxi = {ch["cle"]: ch["max"] for ch in m["champs"]}
    for a in (r.get("actions") or [])[:30]:
        t = a.get("type")
        if t == "retouche" and a.get("cle") in cles_ok:
            ch = dict(a.get("changements") or {})
            reset = bool(ch.pop("reset", False))
            if ch.get("m") == "":
                ch.pop("m")
            if ch.get("h") in (0, False):
                ch.pop("h")
            v = lire_retouches({a["cle"]: ch}).get(a["cle"], {})
            actions.append({"type": "retouche", "cle": a["cle"], "changements": v, "reset": reset,
                            "retirer": [k for k in ("h", "m") if k in (a.get("changements") or {}) and k not in v]})
        elif t == "texte" and a.get("champ") in maxi:
            actions.append({"type": "texte", "champ": a["champ"], "valeur": str(a.get("valeur", ""))[: maxi[a["champ"]] + 20]})
        elif t == "couleurs":
            c = {k: a[k].upper() for k in ("principale", "accent", "fond") if re.match(r"^#[0-9a-fA-F]{6}$", str(a.get(k, "")))}
            if c:
                actions.append({"type": "couleurs", **c})
        elif t == "ajout_texte" and str(a.get("texte", "")).strip():
            v = {"type": "ajout_texte", "texte": str(a["texte"]).strip()[:240]}
            for k in ("x", "y"):
                try:
                    v[k] = max(-3000, min(3000, round(float(a.get(k) or 0))))
                except (TypeError, ValueError):
                    pass
            if re.match(r"^#[0-9a-fA-F]{6}$", str(a.get("couleur", ""))):
                v["couleur"] = a["couleur"]
            if a.get("police") in POLICES_EDITEUR:
                v["police"] = a["police"]
            actions.append(v)
    _quota_chat[cle_q] = _quota_chat.get(cle_q, 0) + 1
    journal(f"assistant éditeur : {message[:60]!r} → {len(actions)} action(s)")
    return jsonify({"ok": True, "reponse": str(r.get("reponse", ""))[:600], "actions": actions})


@app.route("/sante")
def sante():
    """Public : le service répond, rien d'autre (utilisable comme contrôle de santé Render).
    Diagnostic complet (clé Claude, appel Claude, fabrication d'une petite image) : /sante?complet=1, administrateur seulement."""
    if request.args.get("complet") != "1":
        return jsonify({"ok": True})
    refus = comptes.refus_diagnostic()
    if refus:
        return refus
    rapport = {"cle_claude": bool(os.environ.get("ANTHROPIC_API_KEY")), "modele_claude": MODELE_CLAUDE,
               "detourage": MODELE_DETOURAGE if DETOURAGE_IA else "désactivé"}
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
