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
FILE_MAX = int(os.environ.get("VIDEOS_FILE_MAX", "5"))  # en cours + en attente (leurs photos restent en mémoire)
VIDEO_MAX_S = float(os.environ.get("VIDEO_MAX_S", "2700"))
_verrou_file = threading.Lock()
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
    return dict(sorted(videos.items(), key=lambda kv: (kv[1].get("ordre", 1), kv[0])))


VIDEOS = charger()


def infos(m):
    return {k: m.get(k) for k in ("id", "nom", "description", "domaine", "largeur", "hauteur", "duree", "couleurs",
                                  "champs", "photos", "etapes", "apercu_video", "formats", "options")}


def lire_format(m, source):
    """Format choisi (« vertical », « horizontal »…) si la vidéo en propose plusieurs ; sinon celui du modèle."""
    formats = m.get("formats") or {}
    f = str(source or "")
    if f not in formats:
        f = m.get("format") or next(iter(formats), "")
    largeur, hauteur = formats.get(f, (m["largeur"], m["hauteur"]))
    return f, largeur, hauteur


def lire_options(m, source):
    """Choix dans une liste (pictogramme d'une scène…), validés contre le modèle."""
    o = {}
    for op in m.get("options") or []:
        v = str((source or {}).get(op["cle"], ""))
        o[op["cle"]] = v if v in [c["valeur"] for c in op["choix"]] else op["defaut"]
    return o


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


def reserver(cle):
    """Prend une place dans la file de fabrication ; faux si elle est pleine."""
    with _verrou_file:
        for k in [k for k, v in TRAVAUX.items() if time.time() - v["debut"] > 3 * 3600]:
            TRAVAUX.pop(k, None)
        if sum(1 for v in list(TRAVAUX.values()) if v["etat"] in ("attente", "en_cours")) >= FILE_MAX:
            return False
        TRAVAUX[cle] = {"etat": "attente", "avance": 0, "debut": time.time(), "debit": None}
        return True


_RESSOURCES = {}


def ressource(nom):
    """Image fixe de static/videos/ en data URI (le rendu n'a pas accès au réseau)."""
    if nom not in _RESSOURCES:
        with open(os.path.join(RACINE, "static", "videos", nom), "rb") as f:
            _RESSOURCES[nom] = "data:image/png;base64," + base64.b64encode(f.read()).decode()
    return _RESSOURCES[nom]


def colorer(texte):
    """« un *mot* fort » → « un <em>mot</em> fort » (texte échappé)."""
    from markupsafe import Markup, escape
    t = str(escape(espaces_fines(texte)))
    return Markup(re.sub(r"\*([^*]+)\*", r"<em>\1</em>", t))


def espaces_fines(texte):
    """Typographie française : espace insécable avant ! ? : ; » et après «."""
    t = re.sub(r"\s+([!?:;»])", "\u00a0\\1", str(texte or ""))
    return re.sub(r"«\s+", "«\u00a0", t)


def html_video(m, textes, photos, couleurs, par_url=False, fmt=None, options=None):
    import app as A  # import tardif : app importe ce module
    familles = tuple(f for f in m.get("polices", ["Montserrat", "Poppins"]) if f in A.POLICES)
    gabarit = env.get_template(f"{m['id']}/gabarit.html")
    f, largeur, hauteur = lire_format(m, fmt)
    return gabarit.render(t=textes, p=photos, c=couleurs, ressource=ressource, colorer=colorer,
                          o=options if options is not None else lire_options(m, {}),
                          fmt=f, L=largeur, H=hauteur, duree=m.get("duree", 30),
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
    html = html_video(m, lire_textes(m, d.get("textes")), lire_photos(m, d.get("photos")), lire_couleurs(m, d.get("couleurs")), par_url=True,
                      fmt=d.get("format"), options=lire_options(m, d.get("options")))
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
    cle = uuid.uuid4().hex[:12]
    if not reserver(cle):  # avant tout débit
        return jsonify({"ok": False, "error": "Le serveur termine un autre traitement : réessayez dans une minute."}), 503
    try:
        photos = lire_photos(m, d.get("photos"), preparer=A.preparer_photo)
        fmt, largeur, hauteur = lire_format(m, d.get("format"))
        html = html_video(m, textes, photos, lire_couleurs(m, d.get("couleurs")), fmt=fmt, options=lire_options(m, d.get("options")))
        if comptes.BASE_OK:
            if not comptes.debiter(c["id"], POINTS_VIDEO, "Vidéo « " + m["nom"] + " »", ref="video:" + cle):
                TRAVAUX.pop(cle, None)
                return comptes.erreur("points", f"Il faut {POINTS_VIDEO} points pour fabriquer cette vidéo ; votre solde est de {c['points']}.", 402)
            debit = c["id"]
            _noter_travail(cle, debit, "en_cours")
        TRAVAUX[cle]["debit"] = debit
    except Exception:
        TRAVAUX.pop(cle, None)
        raise
    threading.Thread(target=_travail, args=(cle, dict(m, largeur=largeur, hauteur=hauteur), html), daemon=True).start()
    return jsonify({"ok": True, "travail": cle, "qualite": QUALITE})


@bp.route("/video/etat/<cle>")
def etat(cle):
    j = TRAVAUX.get(cle)
    if not j:
        rendu = _etat_travail(cle) == "perdu"
        return jsonify({"etat": "erreur", "erreur": "Le serveur a redémarré pendant la fabrication."
                        + (" Vos points sont rendus." if rendu else "") + " Relancez-la."}), 404
    return jsonify({k: v for k, v in j.items() if k not in ("debut", "debit")})


@bp.route("/video/proposer", methods=["POST"])
def proposer():
    """Le client décrit sa vidéo en une phrase ; l'IA remplit les textes selon les consignes cachées du modèle."""
    import app as A
    d = corps_json()
    m = VIDEOS.get(str(d.get("id", "")))
    if not m:
        return jsonify({"ok": False, "error": "Vidéo inconnue."}), 404
    if not A.claude_disponible():
        return jsonify({"ok": False, "error": "La proposition automatique n'est pas activée sur ce serveur."}), 503
    demande = str(d.get("demande", "")).strip()[:1500]
    if len(demande) < 8:
        return jsonify({"ok": False, "error": "Dites en une ou deux phrases ce que la vidéo doit annoncer."}), 400
    cle_q = A._appareil_du_jour()
    if A._quota_adaptation.get(cle_q, 0) >= A.ADAPTATIONS_PAR_JOUR:
        return jsonify({"ok": False, "error": "Limite de propositions atteinte pour aujourd'hui. Réessayez demain."}), 429
    actuels = lire_textes(m, d.get("textes") or {})
    champs = {ch["cle"]: {"type": "string", "description": f"{ch['label']} ({ch['max']} caractères au plus). {ch.get('aide', '')}"[:400]}
              for ch in m["champs"]}
    outil = {"name": "textes_video", "description": "Textes de la vidéo, champ par champ.",
             "input_schema": {"type": "object", "properties": {"textes": {"type": "object", "properties": champs}},
                              "required": ["textes"]}}
    consignes = (m.get("consignes_ia", "") + "\n\nRègles communes : écris en français simple pour un public du Niger ; "
                 "respecte la longueur maximale de chaque champ ; n'invente JAMAIS de prix, numéro de téléphone, nom de personne, "
                 "chiffre, date ou adresse : s'ils ne sont pas dans la demande, reprends la valeur actuelle du champ ; "
                 "un champ facultatif sans objet peut être laissé vide.")
    try:
        r = A.appeler_claude(consignes, json.dumps({"demande": demande, "textes_actuels": actuels}, ensure_ascii=False), outil, max_tokens=1500)
        brut = r.get("textes") or {}
        textes = {}
        for ch in m["champs"]:
            v = brut.get(ch["cle"])
            if isinstance(v, str):
                textes[ch["cle"]] = v.strip()[: ch["max"]]
        # garde-fous : aucun chiffre (prix, numéro, quantité) qui ne vient pas du client ;
        # les champs de contact, prix et site ne changent que si la demande contient la valeur
        chiffres_ok = set(re.findall(r"\d+", re.sub(r"(?<=\d)[\s.\u00a0\u202f](?=\d)", "", demande)))
        compact = re.sub(r"\W", "", demande).lower()
        for ch in m["champs"]:
            k = ch["cle"]
            if k not in textes or textes[k] == actuels.get(k):
                continue
            v = textes[k]
            nombres = set(re.findall(r"\d+", re.sub(r"(?<=\d)[\s.\u00a0\u202f](?=\d)", "", v)))
            avant = set(re.findall(r"\d+", re.sub(r"(?<=\d)[\s.\u00a0\u202f](?=\d)", "", actuels.get(k, ""))))
            sensible = re.search(r"telephone|contact|prix|chiffre|valeur|site|numero|bouton", k)
            if any(len(x) >= 2 and x not in chiffres_ok and x not in avant for x in nombres) or \
                    (sensible and v and re.sub(r"\W", "", v).lower() not in compact):
                textes[k] = actuels.get(k, "")
        A._quota_adaptation[cle_q] = A._quota_adaptation.get(cle_q, 0) + 1
        A.journal(f"proposition vidéo : {m['id']} pour {demande[:60]!r}")
        return jsonify({"ok": True, "textes": textes})
    except Exception:
        A.app.logger.exception("Échec de proposition vidéo")
        return jsonify({"ok": False, "error": "Proposition impossible pour le moment. Réessayez dans un instant."}), 500


# ---------------------------------------------------------------- reprise après redémarrage
def _noter_travail(cle, compte, etat):
    """Garde trace des vidéos payées, pour rendre les points si le serveur redémarre en pleine fabrication."""
    try:
        import comptes
        if not comptes.BASE_OK:
            return
        if comptes.requete("UPDATE videos_travaux SET etat = ? WHERE cle = ?", (etat, cle)) != 1:
            comptes.requete("INSERT INTO videos_travaux (cle, compte, quand, etat) VALUES (?, ?, ?, ?)", (cle, compte, int(time.time()), etat))
    except Exception:
        pass


def _etat_travail(cle):
    try:
        import comptes
        if comptes.BASE_OK:
            r = comptes.requete("SELECT etat FROM videos_travaux WHERE cle = ?", (cle,), un=True)
            return r[0] if r else None
    except Exception:
        pass
    return None


def reprendre_apres_redemarrage():
    """Au démarrage (un seul processus) : toute vidéo restée « en cours » est perdue ; ses points sont rendus."""
    try:
        import comptes
        if not comptes.BASE_OK:
            return 0
        comptes.requete("CREATE TABLE IF NOT EXISTS videos_travaux (cle TEXT PRIMARY KEY, compte INTEGER NOT NULL, quand BIGINT NOT NULL, etat TEXT NOT NULL)")
        n = 0
        for cle, compte in comptes.requete("SELECT cle, compte FROM videos_travaux WHERE etat = 'en_cours'", tous=True):
            if comptes.requete("UPDATE videos_travaux SET etat = 'perdu' WHERE cle = ? AND etat = 'en_cours'", (cle,)) == 1:
                comptes.crediter(compte, POINTS_VIDEO, "Remboursement : serveur redémarré pendant la vidéo", ref="video:" + cle)
                n += 1
        comptes.requete("DELETE FROM videos_travaux WHERE quand < ?", (int(time.time()) - 30 * 86400,))
        if n:
            print(f"[videos] {n} vidéo(s) interrompue(s) : points rendus", flush=True)
        return n
    except Exception as e:
        print(f"[videos] reprise impossible : {e}", flush=True)
        return 0


# ---------------------------------------------------------------- fabrication
reprendre_apres_redemarrage()  # un seul processus gunicorn : sans risque de toucher une vidéo en cours


def _travail(cle, m, html):
    import app as A
    job = TRAVAUX[cle]
    try:
        with _une_a_la_fois:
            job["etat"] = "en_cours"
            nom = f"{uuid.uuid4().hex}.mp4"
            chemin = os.path.join(DOSSIER_SORTIE, nom)
            debut = time.time()
            # même navigateur que les affiches : en ouvrir un second dépassait les 512 Mo du serveur
            A.rendeur().video(lambda nav: images_video(nav, m, html, chemin, QUALITE, lambda k: job.update(avance=round(k * 100))), VIDEO_MAX_S)
            A.journal(f"vidéo {m['id']} ({QUALITE}) prête en {time.time() - debut:.0f} s")
            job.update(etat="fini", avance=100, url=f"/static/generated/{nom}")
            if job.get("debit"):
                _noter_travail(cle, job["debit"], "fini")
    except Exception as e:
        A.app.logger.exception("Échec de la vidéo")
        if job.get("debit"):
            try:
                import comptes
                comptes.crediter(job["debit"], POINTS_VIDEO, "Remboursement : vidéo non aboutie", ref="video:" + cle)
                _noter_travail(cle, job["debit"], "rembourse")
            except Exception:
                pass
        job.update(etat="erreur", erreur=f"La vidéo n'a pas abouti ({e}). Vos points sont rendus. Réessayez.")


def images_video(nav, m, html, chemin, qualite="hd", progression=None):
    """Avance l'horloge de l'animation image par image et encode en MP4 H.264 avec la musique.
    Générateur : rend la main après chaque image, pour que les affiches demandées pendant ce temps passent."""
    import imageio_ffmpeg
    import securite

    court, fps = QUALITES.get(qualite, QUALITES["hd"])  # côté court de la vidéo produite
    echelle = court / min(m["largeur"], m["hauteur"])
    largeur = round(m["largeur"] * echelle) // 2 * 2
    hauteur = round(m["hauteur"] * echelle) // 2 * 2
    duree = float(m.get("duree", 30))
    n = int(duree * fps)
    musique = m.get("musique")
    musique = os.path.join(RACINE, musique.lstrip("/")) if musique else None
    # Deux temps, pour ne jamais avoir la page et l'encodeur ensemble en mémoire : images sur le disque, puis MP4.
    images = chemin + ".images"
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-threads", "1",
           "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", images]
    if musique and os.path.isfile(musique):
        cmd += ["-i", musique, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "128k",
                "-af", f"afade=t=out:st={duree - 2:.2f}:d=2"]
    cmd += ["-vf", f"scale={largeur}:{hauteur}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-threads", "1", "-x264-params", "rc-lookahead=5:sync-lookahead=0:bframes=2:ref=1",  # mémoire : peu d'images en attente
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-t", f"{duree:.2f}", chemin]
    proc = None
    page = None
    fini = False
    try:
        page = securite.nouvelle_page(nav, m["largeur"], m["hauteur"], echelle)
        page.set_default_timeout(120000)
        page.set_content(html, wait_until="load")
        page.evaluate("document.fonts.ready")
        cdp = page.context.new_cdp_session(page)
        with open(images, "wb") as f:
            for i in range(n):
                page.evaluate(f"window.__t({i / fps:.4f})")
                img = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 88, "optimizeForSpeed": True})
                f.write(base64.b64decode(img["data"]))
                if progression and i % fps == 0:
                    progression(0.9 * i / n)
                yield i
        page.context.close()
        page = None
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL)
        limite = time.time() + 900
        while proc.poll() is None:
            if time.time() > limite:
                raise RuntimeError("encodage trop long")
            time.sleep(0.2)
            yield n
        if proc.returncode != 0:
            raise RuntimeError("encodage impossible")
        fini = True
    finally:
        if page:
            try:
                page.context.close()
            except Exception:
                pass
        if os.path.exists(images):
            os.unlink(images)
        if not fini:
            if proc:
                proc.kill()
                proc.wait()
            if os.path.exists(chemin):
                os.unlink(chemin)
