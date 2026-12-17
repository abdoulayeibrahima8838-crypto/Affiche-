"""Vidéos modèles (motion design) : banque de vidéos que le client remplit comme une affiche.

Chaque vidéo est un dossier videos/<id>/ :
  - modele.json : champs, photos, couleurs, durée, consignes pour l'IA (« skill caché ») ;
  - gabarit.html : animation pilotée par une seule horloge (window.__t(secondes)).
Le rendu avance l'horloge image par image dans Chromium, et envoie les images à ffmpeg.
"""
import base64
import io
import json
import os
import re
import subprocess
import threading
import time
import uuid
from types import SimpleNamespace

from flask import Blueprint, Response, jsonify, request
from jinja2 import Environment, FileSystemLoader, select_autoescape

bp = Blueprint("videos", __name__)

RACINE = os.path.dirname(os.path.abspath(__file__))
DOSSIER = os.path.join(RACINE, "videos")
DOSSIER_SORTIE = os.path.join(RACINE, "static", "generated")
env = Environment(loader=FileSystemLoader(DOSSIER), autoescape=select_autoescape(["html"]))

POINTS_VIDEO = int(os.environ.get("POINTS_VIDEO", "40"))  # 4 000 F
# Qualité : « hd » = 1080×1920 à 25 images/s ; « legere » = 720×1280 à 20 images/s (petit serveur).
# Par défaut : légère sur Render (processeur partagé), HD ailleurs.
QUALITE = os.environ.get("VIDEO_QUALITE") or ("legere" if os.environ.get("RENDER") else "hd")
QUALITES = {"hd": (1080, 25), "legere": (720, 20)}
TRAVAUX = {}
_une_a_la_fois = threading.Semaphore(1)  # mémoire : une fabrication à la fois


def charger():
    videos = {}
    if not os.path.isdir(DOSSIER):
        return videos
    for nom in sorted(os.listdir(DOSSIER)):
        chemin = os.path.join(DOSSIER, nom, "modele.json")
        if nom.startswith("_") or not os.path.isfile(chemin):
            continue
        with open(chemin, encoding="utf-8") as f:
            m = json.load(f)
        videos[m["id"]] = m
    return videos


VIDEOS = charger()


def infos(m):
    return {k: m.get(k) for k in ("id", "nom", "description", "domaine", "largeur", "hauteur", "duree", "couleurs",
                                  "champs", "photos", "etapes", "apercu_video")}


def lire_textes(m, source):
    """Textes reçus ; une clé absente prend l'exemple du modèle (aperçu de la galerie)."""
    t = {}
    for ch in m["champs"]:
        v = source.get(ch["cle"]) if isinstance(source, dict) else None
        t[ch["cle"]] = (ch["exemple"] if v is None else str(v)).strip()[: ch["max"] + 20]
    return t


def lire_couleurs(m, source):
    c = dict(m["couleurs"])
    for nom in c:
        v = str((source or {}).get(nom, ""))
        if re.fullmatch(r"#[0-9a-fA-F]{6}", v):
            c[nom] = v
    return c


IMAGE_DATA = re.compile(r"^data:image/(png|jpeg|jpg|webp);base64,([A-Za-z0-9+/=]+)$")


def lire_photos(m, source, preparer=None):
    """Photos envoyées en data URI. Au rendu final, elles sont redressées et réduites (preparer_photo)."""
    p = {}
    for ph in m["photos"]:
        v = str((source or {}).get(ph["cle"], ""))
        r = IMAGE_DATA.match(v)
        if not r:
            continue
        if preparer:
            try:
                p[ph["cle"]] = preparer(SimpleNamespace(stream=io.BytesIO(base64.b64decode(r.group(2))), filename="photo"))
            except Exception:
                continue
        else:
            p[ph["cle"]] = v
    return p


_RESSOURCES = {}


def ressource(nom):
    """Image fixe de static/videos/ en data URI (le rendu n'a pas accès au réseau)."""
    if nom not in _RESSOURCES:
        with open(os.path.join(RACINE, "static", "videos", nom), "rb") as f:
            _RESSOURCES[nom] = "data:image/png;base64," + base64.b64encode(f.read()).decode()
    return _RESSOURCES[nom]


def html_video(m, textes, photos, couleurs, par_url=False):
    import app as A  # import tardif : app importe ce module
    familles = tuple(f for f in m.get("polices", ["Montserrat", "Poppins"]) if f in A.POLICES)
    gabarit = env.get_template(f"{m['id']}/gabarit.html")
    return gabarit.render(t=textes, p=photos, c=couleurs, ressource=ressource,
                          polices=A.css_polices_url(familles) if par_url else A.css_polices(familles))


def corps_json():
    d = request.get_json(silent=True)
    return d if isinstance(d, dict) else {}


# ---------------------------------------------------------------- routes
@bp.route("/videos")
def liste():
    import comptes
    return jsonify({"videos": [infos(m) for m in VIDEOS.values()], "points": POINTS_VIDEO, "comptes": comptes.BASE_OK})


@bp.route("/video/apercu", methods=["POST"])
def apercu():
    """Page de l'animation, jouée en boucle dans le navigateur (aperçu instantané, gratuit)."""
    d = corps_json()
    m = VIDEOS.get(str(d.get("id", "")))
    if not m:
        return jsonify({"ok": False, "error": "Vidéo inconnue."}), 404
    html = html_video(m, lire_textes(m, d.get("textes")), lire_photos(m, d.get("photos")), lire_couleurs(m, d.get("couleurs")), par_url=True)
    html = html.replace("</body>", "<script>document.fonts.ready.then(()=>window.__jouer())</script></body>", 1)
    return Response(html, mimetype="text/html")


@bp.route("/video/fabriquer", methods=["POST"])
def fabriquer():
    import app as A
    import comptes
    d = corps_json()
    m = VIDEOS.get(str(d.get("id", "")))
    if not m:
        return jsonify({"ok": False, "error": "Vidéo inconnue."}), 404
    textes = lire_textes(m, d.get("textes"))
    absents = [ch["label"] for ch in m["champs"] if ch.get("requis") and not textes[ch["cle"]]]
    if absents:
        return jsonify({"ok": False, "error": "À remplir : " + ", ".join(absents)}), 400
    debit = None
    if comptes.BASE_OK:
        c = comptes.compte_courant()
        if not c:
            return comptes.erreur("connexion", "La vidéo demande un compte : créez-le en 1 minute (10 points offerts).", 401)
        if not comptes.debiter(c["id"], POINTS_VIDEO, "Vidéo « " + m["nom"] + " »"):
            return comptes.erreur("points", f"Il faut {POINTS_VIDEO} points pour fabriquer cette vidéo ; votre solde est de {c['points']}.", 402)
        debit = c["id"]
    photos = lire_photos(m, d.get("photos"), preparer=A.preparer_photo)
    html = html_video(m, textes, photos, lire_couleurs(m, d.get("couleurs")))
    cle = uuid.uuid4().hex[:12]
    TRAVAUX[cle] = {"etat": "attente", "avance": 0, "debut": time.time(), "debit": debit}
    for k in [k for k, v in TRAVAUX.items() if time.time() - v["debut"] > 3 * 3600]:
        TRAVAUX.pop(k, None)
    threading.Thread(target=_travail, args=(cle, m, html), daemon=True).start()
    return jsonify({"ok": True, "travail": cle, "qualite": QUALITE})


@bp.route("/video/etat/<cle>")
def etat(cle):
    j = TRAVAUX.get(cle)
    if not j:
        return jsonify({"etat": "erreur", "erreur": "Le serveur a redémarré pendant la fabrication. Relancez-la."}), 404
    return jsonify({k: v for k, v in j.items() if k not in ("debut", "debit")})


# ---------------------------------------------------------------- fabrication
def _travail(cle, m, html):
    import app as A
    job = TRAVAUX[cle]
    try:
        with _une_a_la_fois:
            job["etat"] = "en_cours"
            nom = f"{uuid.uuid4().hex}.mp4"
            chemin = os.path.join(DOSSIER_SORTIE, nom)
            debut = time.time()
            rendre_video(m, html, chemin, QUALITE, lambda k: job.update(avance=round(k * 100)))
            A.journal(f"vidéo {m['id']} ({QUALITE}) prête en {time.time() - debut:.0f} s")
            job.update(etat="fini", avance=100, url=f"/static/generated/{nom}")
    except Exception as e:
        A.app.logger.exception("Échec de la vidéo")
        if job.get("debit"):
            try:
                import comptes
                comptes.crediter(job["debit"], POINTS_VIDEO, "Remboursement : vidéo non aboutie")
            except Exception:
                pass
        job.update(etat="erreur", erreur=f"La vidéo n'a pas abouti ({e}). Vos points sont rendus. Réessayez.")


def rendre_video(m, html, chemin, qualite="hd", progression=None):
    """Avance l'horloge de l'animation image par image et encode en MP4 H.264 avec la musique."""
    import imageio_ffmpeg
    from playwright.sync_api import sync_playwright

    largeur, fps = QUALITES.get(qualite, QUALITES["hd"])
    echelle = largeur / m["largeur"]
    hauteur = round(m["hauteur"] * echelle) // 2 * 2
    duree = float(m.get("duree", 30))
    n = int(duree * fps)
    musique = m.get("musique")
    musique = os.path.join(RACINE, musique.lstrip("/")) if musique else None
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
           "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-"]
    if musique and os.path.isfile(musique):
        cmd += ["-i", musique, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "128k",
                "-af", f"afade=t=out:st={duree - 2:.2f}:d=2"]
    cmd += ["-vf", f"scale={largeur}:{hauteur}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-t", f"{duree:.2f}", chemin]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--no-zygote"])
            try:
                page = nav.new_page(viewport={"width": m["largeur"], "height": m["hauteur"]}, device_scale_factor=echelle)
                page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(("data:", "about:")) else r.abort())
                page.set_default_timeout(120000)
                page.set_content(html, wait_until="load")
                page.evaluate("document.fonts.ready")
                cdp = page.context.new_cdp_session(page)
                for i in range(n):
                    page.evaluate(f"window.__t({i / fps:.4f})")
                    img = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 88, "optimizeForSpeed": True})
                    proc.stdin.write(base64.b64decode(img["data"]))
                    if progression and i % fps == 0:
                        progression(i / n)
            finally:
                nav.close()
        proc.stdin.close()
        if proc.wait(timeout=300) != 0:
            raise RuntimeError("encodage impossible")
    except Exception:
        proc.kill()
        if os.path.exists(chemin):
            os.unlink(chemin)
        raise
