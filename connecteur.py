"""Connecteur Claude d'Affiche+ : un serveur MCP distant (Streamable HTTP) sur /mcp.

Claude (application ou site) s'y connecte comme « connecteur personnalisé » et peut alors
choisir un modèle, écrire les textes, créer l'affiche ou la vidéo, la retoucher et la traduire.

ACCÈS
  - Réservé au propriétaire : chaque appel doit porter l'en-tête « Authorization: Bearer <MCP_JETON> ».
    MCP_JETON est une variable d'environnement (Render > Environment). Sans elle, /mcp répond 503 (désactivé).
  - Extension prévue (non faite) : OAuth par compte Affiche+, pour ouvrir le connecteur aux clients.
    Il suffira de remplacer _controle_acces() par la vérification d'un jeton OAuth lié à un compte,
    et _compte_payeur() par le compte du jeton (voir les deux fonctions).

PROTOCOLE
  Serveur « double époque » :
  - moderne (2026-07-28) : sans poignée de main, version et identité dans _meta de chaque requête,
    en-têtes MCP-Protocol-Version / Mcp-Method / Mcp-Name vérifiés, server/discover, resultType ;
  - ancien (2025-11-25 à 2024-11-05) : initialize, notifications/initialized, ping.
  Réponses toujours en application/json (pas de flux SSE). Aucune session : GET et DELETE → 405.

POINTS
  Sans base de comptes (DATABASE_URL absente) : gratuit, comme le site.
  Avec la base : débités sur le compte administrateur (premier numéro de ADMIN_TELEPHONES qui a un compte),
  aux mêmes tarifs que le site (affiche 20, proposition 2, retouche ou traduction 1, vidéo 40).
  Une affiche retouchée ou traduite dans les 24 h n'est pas payée deux fois.
"""
import base64
import hmac
import io
import ipaddress
import json
import os
import re
import secrets
import socket
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from collections import deque
from types import SimpleNamespace

from flask import Blueprint, Response, request, send_file
from PIL import Image, ImageOps

bp = Blueprint("connecteur", __name__)

VERSIONS_MODERNES = ("2026-07-28",)
VERSIONS_ANCIENNES = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
VERSIONS = VERSIONS_MODERNES + VERSIONS_ANCIENNES
CLE_VERSION = "io.modelcontextprotocol/protocolVersion"
CLE_SERVEUR = "io.modelcontextprotocol/serverInfo"
SERVEUR = {"name": "affiche-plus", "title": "Affiche+", "version": "1.0.0"}

DOSSIER = os.environ.get("MCP_DOSSIER") or os.path.join(tempfile.gettempdir(), "affiche_mcp")
DUREE_FICHIERS = 24 * 3600          # affiches, photos et liens de l'éditeur
DUREE_ENVOI = 3600                  # lien d'envoi de photo
ATTENTE_RENDU = float(os.environ.get("MCP_ATTENTE", "50"))  # au-delà : « en cours », voir etat_affiche
URLS_LOCALES = os.environ.get("MCP_URLS_LOCALES") == "1"     # essais seulement : accepte http://localhost
TAILLE_MAX_PHOTO = 15 * 1024 * 1024
IA_PAR_JOUR = int(os.environ.get("MCP_IA_PAR_JOUR", "150"))
REQUETES_PAR_MINUTE = int(os.environ.get("MCP_REQUETES_MINUTE", "120"))

INSTRUCTIONS = (
    "Affiche+ crée des affiches publicitaires et des vidéos animées pour des commerces et institutions au Niger. "
    "Démarche : 1) lister_modeles (ou proposer_textes avec la demande du client, qui choisit le modèle et écrit les textes) ; "
    "2) decrire_modele pour connaître les zones de texte et les photos ; 3) creer_affiche ; 4) retoucher_affiche ou traduire_affiche. "
    "Règle absolue : n'invente jamais un prix, un numéro de téléphone, une date, une adresse, un nom ou un chiffre ; "
    "demande-les à l'utilisateur s'ils manquent. Respecte la longueur maximale de chaque zone. "
    "Photos : une adresse https d'image, ou lien_envoi_photo pour que l'utilisateur envoie une photo depuis son téléphone. "
    "Vidéos : lister_modeles_video, creer_video (fabrication de 1 à 10 minutes), puis etat_video."
)


class ErreurOutil(Exception):
    """Erreur expliquée au modèle (résultat avec isError), pour qu'il corrige et réessaie."""


def _A():
    import app as A  # import tardif : app importe ce module
    return A


# ---------------------------------------------------------------- accès, débit, origine

_appels = {}
_echecs = {}
_verrou = threading.Lock()


def _ip():
    return (request.headers.get("X-Forwarded-For", request.remote_addr or "") or "").split(",")[0].strip()


def _trop(registre, cle, limite, fenetre):
    """Compte les appels dans la fenêtre ; vrai si la limite est dépassée."""
    maintenant = time.time()
    with _verrou:
        file = registre.setdefault(cle, deque())
        while file and maintenant - file[0] > fenetre:
            file.popleft()
        if len(file) >= limite:
            return True
        file.append(maintenant)
        return False


def _origine_ok():
    origine = request.headers.get("Origin")
    if not origine:
        return True  # appels de serveur à serveur (Claude) : pas d'en-tête Origin
    hote = (urllib.parse.urlsplit(origine).hostname or "").lower()
    permis = {"claude.ai", "claude.com", "anthropic.com", "localhost", "127.0.0.1", (request.host or "").split(":")[0].lower()}
    permis |= {h.strip().lower() for h in os.environ.get("MCP_ORIGINES", "").split(",") if h.strip()}
    return hote in permis or any(hote.endswith("." + p) for p in ("claude.ai", "claude.com", "anthropic.com"))


def _reponse(corps, statut=200, entetes=None):
    r = Response(json.dumps(corps, ensure_ascii=False) if corps is not None else "", status=statut,
                 mimetype="application/json" if corps is not None else None)
    for k, v in (entetes or {}).items():
        r.headers[k] = v
    return r


def _erreur_rpc(id_, code, message, statut=200, data=None):
    e = {"code": code, "message": message}
    if data is not None:
        e["data"] = data
    return _reponse({"jsonrpc": "2.0", "id": id_, "error": e}, statut)


def _controle_acces():
    """Jeton fixe du propriétaire. (Extension future : jeton OAuth d'un compte Affiche+.)"""
    jeton = os.environ.get("MCP_JETON", "").strip()
    if not jeton:
        return _erreur_rpc(None, -32000, "Connecteur désactivé : la variable MCP_JETON n'est pas définie sur le serveur.", 503)
    ip = _ip()
    if _trop(_appels, ip, REQUETES_PAR_MINUTE, 60):
        return _erreur_rpc(None, -32000, "Trop de requêtes : patientez une minute.", 429, )
    if not _origine_ok():
        return _erreur_rpc(None, -32000, "Origine non autorisée.", 403)
    entete = request.headers.get("Authorization", "")
    donne = entete[7:].strip() if entete[:7].lower() == "bearer " else ""
    if donne and hmac.compare_digest(donne.encode(), jeton.encode()):
        return None
    if _trop(_echecs, ip, 20, 600):
        return _erreur_rpc(None, -32000, "Trop d'essais refusés : réessayez dans 10 minutes.", 429)
    r = _erreur_rpc(None, -32001, "Accès refusé : jeton absent ou incorrect.", 401)
    r.headers["WWW-Authenticate"] = 'Bearer realm="Affiche+", error="invalid_token"'
    return r


# ---------------------------------------------------------------- points

def _compte_payeur():
    """Compte qui paie les appels du connecteur : l'administrateur. (Extension future : le compte du jeton OAuth.)"""
    import comptes
    if not comptes.BASE_OK:
        return None
    for suffixe in sorted(comptes.ADMINS):
        r = comptes.requete("SELECT id FROM comptes WHERE telephone LIKE ?", ("%" + suffixe,), un=True)
        if r:
            return r[0]
    raise ErreurOutil("Les comptes Affiche+ sont actifs : créez votre compte Affiche+ avec le numéro administrateur "
                      "(ADMIN_TELEPHONES) pour que le connecteur paie en points.")


def _payer(points, motif, ref=None):
    """Débite le compte payeur ; renvoie son identifiant (pour rembourser), ou None si les comptes sont coupés."""
    import comptes
    if not comptes.BASE_OK or points <= 0:
        return None
    uid = _compte_payeur()
    if not comptes.debiter(uid, points, "Connecteur Claude : " + motif, ref):
        solde = (comptes.charger(uid) or {}).get("points", 0)
        raise ErreurOutil(f"Solde insuffisant : il faut {points} points, le compte en a {solde}. Rechargez le compte dans Affiche+.")
    return uid


def _rembourser(uid, points, motif):
    if uid:
        try:
            import comptes
            comptes.crediter(uid, points, "Remboursement connecteur : " + motif)
        except Exception:
            pass


def _cout(route):
    import comptes
    return comptes.COUTS_IA.get(route, 1)


_quota_ia = {}


def _quota():
    jour = time.strftime("%Y-%m-%d")
    with _verrou:
        n = _quota_ia.get(jour, 0)
        if n >= IA_PAR_JOUR:
            raise ErreurOutil("Limite quotidienne d'appels à l'IA du connecteur atteinte. Réessayez demain.")
        _quota_ia.clear()
        _quota_ia[jour] = n + 1


# ---------------------------------------------------------------- fichiers temporaires

RE_CLE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def _chemin(sous, nom):
    d = os.path.join(DOSSIER, sous)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, nom)


def _ecrire(sous, cle, donnees):
    chemin = _chemin(sous, cle + ".json")
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False)
    os.replace(tmp, chemin)


def _lire(sous, cle):
    if not RE_CLE.match(str(cle or "")):
        return None
    try:
        with open(_chemin(sous, cle + ".json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _nouvelle_cle(prefixe=""):
    return prefixe + secrets.token_urlsafe(18).replace("-", "x").replace("_", "y")


def _garder_fichier(donnees, extension):
    """Range un fichier téléchargeable (24 h) ; renvoie son nom public."""
    nom = _nouvelle_cle() + "." + extension
    with open(_chemin("fichiers", nom), "wb") as f:
        f.write(donnees)
    return nom


_dernier_menage = [0.0]


def _menage():
    """Efface ce qui a dépassé sa durée (au plus une fois toutes les 10 minutes)."""
    maintenant = time.time()
    if maintenant - _dernier_menage[0] < 600:
        return
    _dernier_menage[0] = maintenant
    for sous, duree in (("fichiers", DUREE_FICHIERS), ("affiches", DUREE_FICHIERS), ("editeurs", DUREE_FICHIERS),
                        ("photos", DUREE_FICHIERS), ("envois", DUREE_ENVOI + 600)):
        d = os.path.join(DOSSIER, sous)
        if not os.path.isdir(d):
            continue
        for nom in os.listdir(d):
            p = os.path.join(d, nom)
            try:
                if maintenant - os.path.getmtime(p) > duree:
                    os.unlink(p)
            except OSError:
                pass


def _base():
    v = os.environ.get("MCP_URL_PUBLIQUE") or os.environ.get("RENDER_EXTERNAL_URL")
    if v:
        return v.rstrip("/")
    proto = request.headers.get("X-Forwarded-Proto", request.scheme)
    return f"{proto}://{request.host}"


# ---------------------------------------------------------------- photos

class _Redirections(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _verifier_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _verifier_url(url):
    p = urllib.parse.urlsplit(url)
    if p.scheme not in (("https", "http") if URLS_LOCALES else ("https",)) or not p.hostname:
        raise ErreurOutil("Photo : seules les adresses https:// d'une image sont acceptées.")
    if URLS_LOCALES:
        return
    try:
        infos = socket.getaddrinfo(p.hostname, p.port or 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise ErreurOutil(f"Photo : adresse introuvable ({p.hostname}).")
    for info in infos:
        if not ipaddress.ip_address(info[4][0]).is_global:
            raise ErreurOutil("Photo : cette adresse n'est pas autorisée.")


def _telecharger(url):
    _verifier_url(url)
    ouvreur = urllib.request.build_opener(_Redirections)
    req = urllib.request.Request(url, headers={"User-Agent": "AffichePlus/1.0 (connecteur Claude)", "Accept": "image/*"})
    try:
        with ouvreur.open(req, timeout=15) as r:
            donnees = r.read(TAILLE_MAX_PHOTO + 1)
    except ErreurOutil:
        raise
    except Exception as e:
        raise ErreurOutil(f"Photo : téléchargement impossible ({type(e).__name__}).")
    if len(donnees) > TAILLE_MAX_PHOTO:
        raise ErreurOutil("Photo : fichier trop lourd (15 Mo au plus).")
    return donnees


def _photo_brute(source):
    """Une photo donnée par l'outil : identifiant d'envoi (« ph… ») ou adresse https."""
    source = str(source or "").strip()
    if source.startswith("ph") and RE_CLE.match(source):
        meta = _lire("photos", source)
        if not meta:
            raise ErreurOutil(f"Photo {source} inconnue ou expirée : créez un nouveau lien avec lien_envoi_photo.")
        if not meta.get("fichier"):
            raise ErreurOutil(f"La photo {source} n'a pas encore été envoyée : demandez à l'utilisateur d'ouvrir le lien d'envoi, "
                              "de choisir sa photo et d'attendre « Photo reçue », puis réessayez.")
        with open(_chemin("photos", meta["fichier"]), "rb") as f:
            return f.read()
    if source.lower().startswith(("https://", "http://")):
        return _telecharger(source)
    raise ErreurOutil(f"Photo « {source[:60]} » : donnez une adresse https d'image ou un identifiant obtenu avec lien_envoi_photo.")


def _preparer_png(donnees, retirer):
    """Redresse, réduit, retire le fond si demandé ; renvoie un PNG."""
    A = _A()
    try:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(donnees)))
        im.load()
    except Exception:
        raise ErreurOutil("Ce lien ne mène pas à une image lisible (JPEG, PNG, WebP ou HEIC).")
    im.thumbnail((1600, 1600))
    im = im.convert("RGBA")
    if retirer == "ia" and A.DETOURAGE_IA:
        im = A.detourer_ia(im)
    elif retirer:
        im = A.retirer_fond_uni(im)
    im = A.rogner_transparence(im)
    tampon = io.BytesIO()
    im.save(tampon, format="PNG")
    return tampon.getvalue()


def _mode_fond(ph, choix):
    if choix == "non":
        return None
    if choix == "oui" or ph.get("detourer"):
        return "ia" if ph.get("detourer") else "uni"
    return "uni" if "logo" in ph["cle"] else None


def _photos(modele_photos, sources, choix_fond):
    """{cle: source} → ({cle: PNG}, ignorées)."""
    if sources is None:
        return {}, []
    if not isinstance(sources, dict):
        raise ErreurOutil("« photos » doit être un objet { emplacement: adresse ou identifiant }.")
    connues = {p["cle"]: p for p in modele_photos}
    sortie, ignorees = {}, []
    for cle, source in sources.items():
        if cle not in connues:
            ignorees.append(cle)
            continue
        if not str(source or "").strip():
            continue
        sortie[cle] = _preparer_png(_photo_brute(source), _mode_fond(connues[cle], choix_fond))
    return sortie, ignorees


def _data_uri(png):
    return "data:image/png;base64," + base64.b64encode(png).decode()


# ---------------------------------------------------------------- affiches

def _modele(id_modele):
    A = _A()
    m = A.MODELES.get(str(id_modele or ""))
    if not m:
        raise ErreurOutil(f"Modèle « {id_modele} » inconnu : utilisez lister_modeles pour voir les identifiants.")
    return m


def _format(m):
    l, h = m["largeur"], m["hauteur"]
    return ("carré" if l == h else "paysage" if l > h else "portrait") + f" {l}×{h}"


def _couleurs(m, source):
    c = dict(m["couleurs"])
    if source is None:
        return c
    if not isinstance(source, dict):
        raise ErreurOutil("« couleurs » doit être un objet, par exemple {\"principale\": \"#0F2244\"}.")
    for nom, v in source.items():
        if nom not in ("principale", "accent"):
            continue
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(v)):
            raise ErreurOutil(f"Couleur {nom} « {v} » : écrivez-la en #RRGGBB.")
        c[nom] = str(v).upper()
    return c


def _textes(m, source):
    """Textes de l'outil, validés : zones obligatoires, longueurs, clés inconnues."""
    A = _A()
    if not isinstance(source, dict):
        raise ErreurOutil("« textes » doit être un objet { zone: texte }.")
    source = {str(k): "" if v is None else str(v) for k, v in source.items()}
    me = A.etendre(m, source)
    connues = {ch["cle"]: ch for ch in me["champs"]}
    inconnues = [k for k in source if k not in connues]
    textes = A.lire_textes(me, source)
    absents = [f"{ch['cle']} ({ch['label']}, ex. « {ch.get('exemple', '')} »)" for ch in me["champs"] if ch.get("requis") and not textes[ch["cle"]]]
    if absents:
        raise ErreurOutil("Zones obligatoires vides : " + " ; ".join(absents) + ". Remplissez-les (sans inventer de prix, numéro ou date) et réessayez.")
    trop_longs = [f"{k} ({len(v)} caractères pour {connues[k]['max']} au plus)" for k, v in textes.items() if v and len(v) > connues[k]["max"] + 10]
    return me, textes, inconnues, trop_longs


def _apercu_jpeg(chemin_png):
    im = Image.open(chemin_png).convert("RGB")
    im.thumbnail((1200, 1200))
    q = 85
    while True:
        t = io.BytesIO()
        im.save(t, format="JPEG", quality=q)
        if t.tell() <= 950_000 or q <= 45:
            return t.getvalue()
        q -= 10


TRAVAUX = {}


def _lancer_rendu(id_affiche, m, textes, couleurs, photos_png):
    """Rendu dans un fil ; l'appel attend au plus ATTENTE_RENDU secondes."""
    A = _A()
    evt = threading.Event()
    TRAVAUX[id_affiche] = evt

    def travail():
        meta = _lire("affiches", id_affiche) or {}
        try:
            photos = {k: A.preparer_photo(SimpleNamespace(stream=io.BytesIO(v), filename="photo.png")) for k, v in photos_png.items()}
            html = A.html_affiche(m, textes, photos, couleurs)
            chemin = _chemin("rendus", id_affiche + ".png")
            A.rendre_png(html, m["largeur"], m["hauteur"], chemin)
            with open(chemin, "rb") as f:
                png = f.read()
            meta.update(etat="fini", png=_garder_fichier(png, "png"), apercu=_garder_fichier(_apercu_jpeg(chemin), "jpg"))
            os.unlink(chemin)
        except Exception as e:
            A.app.logger.exception("Connecteur : rendu impossible")
            meta.update(etat="erreur", erreur=f"La création n'a pas abouti ({type(e).__name__}). Réessayez.")
            if meta.get("paye_par"):
                _rembourser(meta["paye_par"], meta.get("prix", 0), "affiche non aboutie")
                meta["paye_par"] = None
        _ecrire("affiches", id_affiche, meta)
        evt.set()
        TRAVAUX.pop(id_affiche, None)

    threading.Thread(target=travail, daemon=True).start()
    evt.wait(ATTENTE_RENDU)


def _nouvelle_affiche(m, textes, couleurs, photos_png, parent=None, motif="affiche"):
    """Enregistre puis rend une affiche ; paie 20 points sauf retouche d'une affiche payée depuis moins de 24 h."""
    A = _A()
    import comptes
    id_affiche = _nouvelle_cle("af")
    gratuite = bool(parent and parent.get("paye_jusqua", 0) > time.time())
    prix = 0 if gratuite else comptes.POINTS_AFFICHE
    paye_par = _payer(prix, f"{motif} « {m['nom']} »", "affiche:" + id_affiche)
    photos_fichiers = {k: _garder_fichier(v, "png") for k, v in photos_png.items()}
    meta = {"id": id_affiche, "modele": m["id"], "textes": textes, "couleurs": couleurs, "photos": photos_fichiers,
            "etat": "en_cours", "cree": time.time(), "prix": prix, "paye_par": paye_par,
            "paye_jusqua": parent["paye_jusqua"] if gratuite else time.time() + DUREE_FICHIERS,
            "editeur": _nouvelle_cle()}
    _ecrire("affiches", id_affiche, meta)
    _ecrire("editeurs", meta["editeur"], {"affiche": id_affiche})
    A.journal(f"connecteur : {motif} {m['id']} ({len(photos_png)} photo(s))")
    _lancer_rendu(id_affiche, m, textes, couleurs, photos_png)
    return _resultat_affiche(id_affiche)


def _resultat_affiche(id_affiche, note=None):
    meta = _lire("affiches", id_affiche)
    if not meta:
        raise ErreurOutil(f"Affiche « {id_affiche} » inconnue ou expirée (24 h) : recréez-la avec creer_affiche.")
    base = _base()
    infos = {"id_affiche": id_affiche, "etat": meta["etat"], "modele": meta["modele"]}
    if meta["etat"] == "en_cours":
        infos["conseil"] = "La création prend plus longtemps (serveur qui se réveille) : appelez etat_affiche dans 30 secondes."
        return _ok(f"Affiche {id_affiche} en cours de création. Appelez etat_affiche dans 30 secondes.", infos)
    if meta["etat"] == "erreur":
        raise ErreurOutil(meta.get("erreur") or "La création n'a pas abouti.")
    infos.update(lien_png=f"{base}/mcp/fichiers/{meta['png']}", lien_editeur=f"{base}/?mcp={meta['editeur']}",
                 expire="24 heures", textes=meta["textes"], couleurs=meta["couleurs"])
    with open(_chemin("fichiers", meta["apercu"]), "rb") as f:
        apercu = base64.b64encode(f.read()).decode()
    texte = (f"Affiche prête ({meta['modele']}). Image pleine résolution (PNG, valable 24 h) : {infos['lien_png']}\n"
             f"Ouvrir et ajuster dans l'éditeur Affiche+ : {infos['lien_editeur']}\nIdentifiant pour retoucher ou traduire : {id_affiche}")
    if note:
        texte = note + "\n" + texte
    return {"content": [{"type": "image", "data": apercu, "mimeType": "image/jpeg"},
                        {"type": "text", "text": texte}],
            "structuredContent": infos}


def _ok(texte, donnees):
    return {"content": [{"type": "text", "text": texte + "\n" + json.dumps(donnees, ensure_ascii=False)}], "structuredContent": donnees}


# ---------------------------------------------------------------- outils

def o_lister_modeles(a):
    A = _A()
    domaine = _norm(a.get("domaine"))
    recherche = _norm(a.get("recherche"))
    limite = max(1, min(100, int(a.get("limite") or 40)))
    base = _base()
    tous = [m for m in A.MODELES.values() if not m.get("perso")]
    domaines = sorted({m.get("domaine", "") for m in tous if m.get("domaine")})
    choisis = []
    for m in sorted(tous, key=lambda m: (m.get("domaine", ""), m["nom"])):
        if domaine and domaine not in _norm(m.get("domaine")):
            continue
        if recherche and not all(mot in _norm(" ".join((m["nom"], m.get("domaine", ""), m.get("categorie", ""), m["description"]))) for mot in recherche.split()):
            continue
        choisis.append({"id": m["id"], "nom": m["nom"], "domaine": m.get("domaine", ""), "format": _format(m),
                        "description": m["description"][:180], "zones_obligatoires": [c["cle"] for c in m["champs"] if c.get("requis")],
                        "photos": len(m["photos"]), "apercu": f"{base}/static/modeles/{m['id']}.png"})
    donnees = {"total": len(choisis), "modeles": choisis[:limite], "domaines": domaines}
    return _ok(f"{len(choisis)} modèle(s) trouvé(s) sur {len(tous)}" + (f", {limite} affichés." if len(choisis) > limite else "."), donnees)


def _norm(t):
    import unicodedata
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn").strip()


def o_decrire_modele(a):
    m = _modele(a.get("id_modele"))
    donnees = {
        "id": m["id"], "nom": m["nom"], "domaine": m.get("domaine", ""), "format": _format(m), "description": m["description"],
        "zones": [{"cle": c["cle"], "role": c["label"], "max": c["max"], "obligatoire": bool(c.get("requis")),
                   "exemple": c.get("exemple", ""), "aide": c.get("aide", "")} for c in m["champs"]],
        "listes": [{"prefixe": li["prefixe"], "suffixes": li["suffixes"], "lignes_de_base": li["base"], "lignes_max": li["max"],
                    "note": f"Lignes en plus : {li['prefixe']}{li['base'] + 1}{li['suffixes'][0]}…"} for li in m.get("listes", [])],
        "photos": [{"cle": p["cle"], "role": p["label"], "fond_retire": bool(p.get("detourer")), "aide": p.get("aide", "")} for p in m["photos"]],
        "couleurs": m["couleurs"], "apercu": f"{_base()}/static/modeles/{m['id']}.png",
        "astuce": "Un texte entre *astérisques* est mis en valeur dans la plupart des modèles.",
    }
    return _ok(f"Modèle {m['nom']} ({_format(m)}) : {len(m['champs'])} zone(s), {len(m['photos'])} photo(s).", donnees)


def o_proposer_textes(a):
    A = _A()
    demande = str(a.get("demande") or "").strip()[:1500]
    if len(demande) < 8:
        raise ErreurOutil("Décrivez l'affiche en une ou deux phrases (au moins 8 caractères).")
    if not A.claude_disponible():
        raise ErreurOutil("La proposition automatique n'est pas activée sur ce serveur (clé Claude absente).")
    _quota()
    cout = _cout("/proposer")
    uid = _payer(cout, "proposition de textes")
    try:
        if a.get("id_modele"):
            choix = [{"id": _modele(a["id_modele"])["id"], "raison": "Modèle demandé."}]
        else:
            choix = A.choisir_modeles(demande)
        if not choix:
            raise ErreurOutil("Aucun modèle adapté trouvé : précisez la demande ou choisissez un modèle avec lister_modeles.")
        base_m = A.MODELES[choix[0]["id"]]
        m = A.etendre(base_m, tout=True)
        actuels = a.get("textes_actuels") if isinstance(a.get("textes_actuels"), dict) else {}
        textes = A.lire_textes(m, actuels)
        r = A.adapter_textes(m, textes, demande, [k for k in actuels if k in textes], True)
    except ErreurOutil:
        _rembourser(uid, cout, "proposition")
        raise
    except Exception as e:
        _rembourser(uid, cout, "proposition")
        raise ErreurOutil(f"Proposition impossible pour le moment ({type(e).__name__}). Réessayez.")
    donnees = {"id_modele": base_m["id"], "nom": base_m["nom"], "raison": choix[0].get("raison", ""),
               "autres_modeles": [c["id"] for c in choix[1:]], "compris": r.get("compris", ""),
               "textes": {k: v for k, v in r["valeurs"].items() if v}, "a_completer": r.get("a_completer", []),
               "conseils_photos": r.get("photos", []), "couleurs": r.get("couleurs", {}),
               "suite": "Montrez ces textes à l'utilisateur, complétez avec lui ce qui manque, puis appelez creer_affiche."}
    return _ok(f"Modèle proposé : {base_m['nom']} ({base_m['id']}).", donnees)


def o_creer_affiche(a):
    m = _modele(a.get("id_modele"))
    me, textes, inconnues, trop_longs = _textes(m, a.get("textes"))
    couleurs = _couleurs(m, a.get("couleurs"))
    choix = a.get("retirer_fond") or "auto"
    if choix not in ("auto", "oui", "non"):
        raise ErreurOutil("« retirer_fond » vaut auto, oui ou non.")
    photos, ignorees = _photos(m["photos"], a.get("photos"), choix)
    notes = []
    if inconnues:
        notes.append("Zones inconnues ignorées : " + ", ".join(inconnues[:10]) + " (voir decrire_modele).")
    if ignorees:
        notes.append("Emplacements photo inconnus ignorés : " + ", ".join(ignorees[:10]) + ".")
    if trop_longs:
        notes.append("Textes trop longs (ils seront rapetissés) : " + ", ".join(trop_longs[:6]) + ".")
    return _nouvelle_affiche(me, textes, couleurs, photos) if not notes else _ajouter_note(_nouvelle_affiche(me, textes, couleurs, photos), " ".join(notes))


def _ajouter_note(resultat, note):
    for bloc in resultat["content"]:
        if bloc["type"] == "text":
            bloc["text"] = note + "\n" + bloc["text"]
            break
    resultat["structuredContent"]["remarques"] = note
    return resultat


def o_etat_affiche(a):
    id_affiche = str(a.get("id_affiche") or "")
    evt = TRAVAUX.get(id_affiche)
    if evt:
        evt.wait(min(ATTENTE_RENDU, 40))
    return _resultat_affiche(id_affiche)


def _parent(id_affiche):
    meta = _lire("affiches", str(id_affiche or ""))
    if not meta:
        raise ErreurOutil(f"Affiche « {id_affiche} » inconnue ou expirée (24 h).")
    if meta["etat"] != "fini":
        raise ErreurOutil("Cette affiche n'est pas encore prête : appelez etat_affiche d'abord.")
    photos = {}
    for k, nom in (meta.get("photos") or {}).items():
        try:
            with open(_chemin("fichiers", nom), "rb") as f:
                photos[k] = f.read()
        except OSError:
            pass
    return meta, _modele(meta["modele"]), photos


def o_retoucher_affiche(a):
    A = _A()
    meta, base_m, photos = _parent(a.get("id_affiche"))
    consigne = str(a.get("consigne") or "").strip()[:800]
    if len(consigne) < 3:
        raise ErreurOutil("Dites ce qu'il faut changer (texte, couleur…).")
    if not A.claude_disponible():
        raise ErreurOutil("Les retouches par l'IA ne sont pas activées sur ce serveur.")
    _quota()
    m = A.etendre(base_m, tout=True)
    zones = {ch["cle"]: {"role": ch["label"], "max": ch["max"], "texte": meta["textes"].get(ch["cle"], "")} for ch in m["champs"]}
    outil = {"name": "retouche", "description": "Changements à faire sur l'affiche.", "input_schema": {"type": "object", "properties": {
        "reponse": {"type": "string", "description": "Une phrase courte : ce qui a été changé, ou la question à poser."},
        "textes": {"type": "object", "properties": {k: {"type": "string"} for k in zones},
                   "description": "Seulement les zones à changer, avec leur nouveau texte."},
        "principale": {"type": "string", "description": "Nouvelle couleur principale #RRGGBB, si demandée."},
        "accent": {"type": "string", "description": "Nouvelle couleur d'accent #RRGGBB, si demandée."},
        "question": {"type": "boolean", "description": "Vrai s'il manque une information réelle : on ne change rien."}},
        "required": ["reponse"]}}
    consignes = ("Tu retouches une affiche d'Affiche+ (Niger) selon la demande. Tu ne peux changer que les textes des zones et les deux couleurs. "
                 "Ne change que ce qui est demandé. Respecte la longueur maximale de chaque zone. "
                 "N'invente jamais de prix, date, numéro, adresse, nom ou chiffre : s'il en faut un et qu'il n'est pas donné, "
                 "mets question à vrai et demande-le. Couleurs en #RRGGBB, bien contrastées. "
                 "Une demande de déplacement ou de taille d'un élément n'est pas possible ici : dis-le et conseille l'éditeur Affiche+.")
    cout = _cout("/chat_editeur")
    uid = _payer(cout, "retouche")
    try:
        r = A.appeler_claude(consignes, json.dumps({"zones": zones, "couleurs": meta["couleurs"], "demande": consigne}, ensure_ascii=False),
                             outil, max_tokens=1200, modele=A.MODELE_CHAT)
    except Exception as e:
        _rembourser(uid, cout, "retouche")
        raise ErreurOutil(f"Retouche impossible pour le moment ({type(e).__name__}). Réessayez.")
    textes = dict(meta["textes"])
    changees = {}
    for k, v in (r.get("textes") or {}).items():
        if k in zones and isinstance(v, str) and v.strip() != textes.get(k, ""):
            textes[k] = changees[k] = v.strip()[: zones[k]["max"] + 10]
    couleurs = dict(meta["couleurs"])
    for nom in ("principale", "accent"):
        if re.fullmatch(r"#[0-9a-fA-F]{6}", str(r.get(nom, ""))) and r[nom].upper() != couleurs.get(nom, "").upper():
            couleurs[nom] = changees[nom] = r[nom].upper()
    reponse = str(r.get("reponse", ""))[:400]
    if r.get("question") or not changees:
        return _ok(reponse or "Rien n'a été changé.", {"id_affiche": meta["id"], "changements": {}, "lien_editeur": f"{_base()}/?mcp={meta['editeur']}"})
    me = A.etendre(base_m, textes)
    return _ajouter_note(_nouvelle_affiche(me, A.lire_textes(me, textes), couleurs, photos, parent=meta, motif="retouche"),
                         reponse + " Nouvelle version créée (l'ancienne reste disponible).")


def o_traduire_affiche(a):
    A = _A()
    meta, base_m, photos = _parent(a.get("id_affiche"))
    langue = a.get("langue")
    if langue not in A.LANGUES:
        raise ErreurOutil("Langue : en (anglais), fr (français), ha (haoussa), dje (zarma) ou ar (arabe).")
    if not A.claude_disponible():
        raise ErreurOutil("La traduction n'est pas activée sur ce serveur.")
    m = A.etendre(base_m, meta["textes"])
    zones = {ch["cle"]: {"role": ch["label"], "max": ch["max"], "texte": meta["textes"][ch["cle"]]} for ch in m["champs"] if meta["textes"].get(ch["cle"], "").strip()}
    if not zones:
        raise ErreurOutil("Cette affiche n'a pas de texte à traduire.")
    _quota()
    outil = {"name": "traduction", "description": "Textes traduits, zone par zone.", "input_schema": {"type": "object", "properties": {
        "valeurs": {"type": "object", "properties": {k: {"type": "string"} for k in zones}},
        "remarque": {"type": "string", "description": "Une phrase courte s'il faut vérifier un mot difficile, sinon vide."}},
        "required": ["valeurs"]}}
    consignes = (f"Traduis les textes de cette affiche en {A.LANGUES[langue]}, pour des lecteurs au Niger. Garde le ton publicitaire, "
                 "des phrases courtes et naturelles, pas du mot à mot. Ne traduis pas : noms de marque, noms de personnes, numéros de téléphone, "
                 "adresses, prix, dates en chiffres, sites et comptes de réseaux sociaux. Garde les *astérisques* autour des mêmes mots. "
                 "Respecte la longueur maximale de chaque zone (un peu plus courte si possible).")
    cout = _cout("/traduire")
    uid = _payer(cout, f"traduction ({langue})")
    try:
        r = A.appeler_claude(consignes, json.dumps(zones, ensure_ascii=False), outil, max_tokens=2000)
    except Exception as e:
        _rembourser(uid, cout, "traduction")
        raise ErreurOutil(f"Traduction impossible pour le moment ({type(e).__name__}). Réessayez.")
    textes = dict(meta["textes"])
    for k, v in (r.get("valeurs") or {}).items():
        if k in zones and str(v).strip():
            textes[k] = str(v).strip()[: zones[k]["max"] + 20]
    note = "Traduction faite : faites relire par un locuteur avant publication."
    if langue in ("ha", "dje", "ar"):
        note += " Le haoussa, le zarma et l'arabe doivent toujours être relus."
    if str(r.get("remarque", "")).strip():
        note += " " + str(r["remarque"])[:200]
    return _ajouter_note(_nouvelle_affiche(m, A.lire_textes(m, textes), meta["couleurs"], photos, parent=meta, motif=f"traduction {langue}"), note)


def o_lien_envoi_photo(a):
    cle, photo_id = _nouvelle_cle(), _nouvelle_cle("ph")
    _ecrire("envois", cle, {"photo": photo_id, "expire": time.time() + DUREE_ENVOI, "utilise": False,
                            "consigne": str(a.get("consigne") or "")[:120]})
    _ecrire("photos", photo_id, {"fichier": None})
    url = f"{_base()}/mcp/envoi/{cle}"
    return _ok(f"Donnez ce lien à l'utilisateur ; il choisit une photo sur son téléphone (lien valable 1 heure, une seule photo) : {url}\n"
               f"Quand il confirme l'envoi, utilisez l'identifiant {photo_id} dans « photos » de creer_affiche ou creer_video.",
               {"url": url, "photo_id": photo_id, "valable_minutes": 60})


def o_lister_modeles_video(a):
    import videos
    liste = []
    for m in videos.VIDEOS.values():
        liste.append({"id": m["id"], "nom": m["nom"], "description": m.get("description", "")[:200], "duree_secondes": m.get("duree", 30),
                      "formats": list((m.get("formats") or {}).keys()) or [_format(m)],
                      "zones": [{"cle": c["cle"], "role": c["label"], "max": c["max"], "obligatoire": bool(c.get("requis")),
                                 "exemple": c.get("exemple", "")} for c in m["champs"]],
                      "photos": [{"cle": p["cle"], "role": p["label"]} for p in m.get("photos", [])],
                      "options": [{"cle": o["cle"], "choix": [c["valeur"] for c in o["choix"]], "defaut": o["defaut"]} for o in m.get("options") or []],
                      "couleurs": m["couleurs"]})
    return _ok(f"{len(liste)} vidéo(s) modèle.", {"videos": liste, "points": videos.POINTS_VIDEO})


def o_creer_video(a):
    import videos
    A = _A()
    m = videos.VIDEOS.get(str(a.get("id_video") or ""))
    if not m:
        raise ErreurOutil("Vidéo inconnue : utilisez lister_modeles_video.")
    source = a.get("textes")
    if not isinstance(source, dict):
        raise ErreurOutil("« textes » doit être un objet { zone: texte }.")
    textes = videos.lire_textes(m, {ch["cle"]: str(source.get(ch["cle"]) or "") for ch in m["champs"]})
    absents = [f"{ch['cle']} ({ch['label']})" for ch in m["champs"] if ch.get("requis") and not textes[ch["cle"]]]
    if absents:
        raise ErreurOutil("Zones obligatoires vides : " + " ; ".join(absents) + ".")
    couleurs_src = a.get("couleurs") or {}
    if not isinstance(couleurs_src, dict) or any(not re.fullmatch(r"#[0-9a-fA-F]{6}", str(v)) for v in couleurs_src.values()):
        raise ErreurOutil("« couleurs » : un objet de couleurs #RRGGBB (voir lister_modeles_video).")
    pngs, _ = _photos([{**p, "detourer": p.get("detourer")} for p in m.get("photos", [])], a.get("photos"), a.get("retirer_fond") or "auto")
    photos = videos.lire_photos(m, {k: _data_uri(v) for k, v in pngs.items()}, preparer=A.preparer_photo)
    fmt, largeur, hauteur = videos.lire_format(m, a.get("format"))
    html = videos.html_video(m, textes, photos, videos.lire_couleurs(m, couleurs_src), fmt=fmt, options=videos.lire_options(m, a.get("options") or {}))
    cle = _nouvelle_cle("vd")[:24]
    uid = _payer(videos.POINTS_VIDEO, f"vidéo « {m['nom']} »", "video:" + cle)
    if uid:
        videos._noter_travail(cle, uid, "en_cours")
    videos.TRAVAUX[cle] = {"etat": "attente", "avance": 0, "debut": time.time(), "debit": uid}
    threading.Thread(target=videos._travail, args=(cle, dict(m, largeur=largeur, hauteur=hauteur), html), daemon=True).start()
    A.journal(f"connecteur : vidéo {m['id']} ({fmt or 'format du modèle'})")
    return _ok(f"Fabrication lancée (vidéo de {m.get('duree', 30)} s, qualité {videos.QUALITE}) : comptez 1 à 10 minutes. "
               f"Appelez etat_video avec l'identifiant {cle}.", {"id_travail": cle, "etat": "attente"})


def o_etat_video(a):
    import videos
    cle = str(a.get("id_travail") or "")
    j = videos.TRAVAUX.get(cle)
    if not j:
        raise ErreurOutil("Travail inconnu : le serveur a peut-être redémarré pendant la fabrication. Relancez creer_video.")
    donnees = {"id_travail": cle, "etat": j["etat"], "avance_pourcent": j.get("avance", 0)}
    if j["etat"] == "fini":
        donnees["lien_mp4"] = _base() + j["url"]
        return _ok(f"Vidéo prête : {donnees['lien_mp4']}", donnees)
    if j["etat"] == "erreur":
        raise ErreurOutil(j.get("erreur") or "La vidéo n'a pas abouti.")
    return _ok(f"Vidéo en cours ({donnees['avance_pourcent']} %). Réessayez etat_video dans une minute.", donnees)


# ---------------------------------------------------------------- définitions des outils

_TEXTE = {"type": "string"}
_HEX = {"type": "string", "pattern": "^#[0-9a-fA-F]{6}$"}
_LECTURE = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
_ECRITURE = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}

OUTILS = [
    ("lister_modeles", "Lister les modèles d'affiche",
     "Liste les modèles d'affiche d'Affiche+ (identifiant, nom, domaine, format, zones obligatoires, nombre de photos, image d'aperçu). "
     "Filtrez par domaine ou par mots (ex. « restaurant », « formation », « promo »).",
     {"type": "object", "properties": {"domaine": {"type": "string", "description": "Domaine, ou une partie (ex. « École »)."},
                                       "recherche": {"type": "string", "description": "Mots à chercher dans le nom et la description."},
                                       "limite": {"type": "integer", "minimum": 1, "maximum": 100, "description": "Nombre maximal de modèles (40 par défaut)."}},
      "additionalProperties": False}, _LECTURE, o_lister_modeles),
    ("decrire_modele", "Décrire un modèle",
     "Donne les zones de texte d'un modèle (clé, rôle, longueur maximale, obligatoire, exemple), ses emplacements photo, ses listes et ses couleurs.",
     {"type": "object", "properties": {"id_modele": {"type": "string", "description": "Identifiant du modèle (lister_modeles)."}},
      "required": ["id_modele"], "additionalProperties": False}, _LECTURE, o_decrire_modele),
    ("proposer_textes", "Proposer les textes",
     "À partir de la demande du client en une ou deux phrases, choisit le modèle le plus adapté (sauf si id_modele est donné) "
     "et écrit les textes de chaque zone, sans inventer de prix, numéro, date ou nom. Renvoie aussi ce qu'il reste à compléter. "
     "Coûte 2 points quand les comptes sont actifs.",
     {"type": "object", "properties": {"demande": {"type": "string", "minLength": 8, "maxLength": 1500, "description": "La demande du client, avec ses informations réelles."},
                                       "id_modele": {"type": "string", "description": "Facultatif : imposer ce modèle."},
                                       "textes_actuels": {"type": "object", "additionalProperties": _TEXTE, "description": "Facultatif : textes déjà connus à garder."}},
      "required": ["demande"], "additionalProperties": False}, _ECRITURE, o_proposer_textes),
    ("creer_affiche", "Créer l'affiche",
     "Crée l'affiche en image à partir d'un modèle, des textes de ses zones, des couleurs et des photos. "
     "Renvoie l'aperçu, un lien PNG pleine résolution (24 h), un lien pour l'ouvrir dans l'éditeur Affiche+ et un identifiant pour la retoucher. "
     "N'inventez jamais prix, numéros, dates ou noms : utilisez ceux donnés par l'utilisateur. "
     "Photos : adresse https d'une image, ou identifiant obtenu avec lien_envoi_photo. Coûte 20 points quand les comptes sont actifs.",
     {"type": "object", "properties": {
         "id_modele": {"type": "string", "description": "Identifiant du modèle."},
         "textes": {"type": "object", "additionalProperties": _TEXTE, "description": "{ clé de zone: texte } (voir decrire_modele). *mot* = mis en valeur."},
         "couleurs": {"type": "object", "properties": {"principale": _HEX, "accent": _HEX}, "additionalProperties": False,
                      "description": "Facultatif : couleurs #RRGGBB."},
         "photos": {"type": "object", "additionalProperties": _TEXTE, "description": "Facultatif : { emplacement photo: adresse https ou identifiant ph… }."},
         "retirer_fond": {"type": "string", "enum": ["auto", "oui", "non"], "description": "auto (défaut) : selon le modèle et pour les logos."}},
      "required": ["id_modele", "textes"], "additionalProperties": False}, {**_ECRITURE, "openWorldHint": True}, o_creer_affiche),
    ("etat_affiche", "État d'une affiche",
     "Renvoie l'affiche quand sa création a pris plus de temps (serveur qui se réveille).",
     {"type": "object", "properties": {"id_affiche": {"type": "string"}}, "required": ["id_affiche"], "additionalProperties": False},
     _LECTURE, o_etat_affiche),
    ("retoucher_affiche", "Retoucher l'affiche",
     "Change les textes ou les couleurs d'une affiche créée, selon une consigne en français (ex. « mets le prix à 2 500 F », « fond bleu nuit »). "
     "Crée une nouvelle version. Les déplacements et tailles se font dans l'éditeur Affiche+ (lien_editeur). Coûte 1 point.",
     {"type": "object", "properties": {"id_affiche": {"type": "string"}, "consigne": {"type": "string", "maxLength": 800}},
      "required": ["id_affiche", "consigne"], "additionalProperties": False}, _ECRITURE, o_retoucher_affiche),
    ("traduire_affiche", "Traduire l'affiche",
     "Traduit les textes d'une affiche (anglais, français, haoussa, zarma, arabe) et crée la version traduite. À faire relire. Coûte 1 point.",
     {"type": "object", "properties": {"id_affiche": {"type": "string"},
                                       "langue": {"type": "string", "enum": ["en", "fr", "ha", "dje", "ar"]}},
      "required": ["id_affiche", "langue"], "additionalProperties": False}, _ECRITURE, o_traduire_affiche),
    ("lien_envoi_photo", "Lien pour envoyer une photo",
     "Crée un lien (valable 1 heure, une seule photo) que l'utilisateur ouvre sur son téléphone pour envoyer une photo ou un logo. "
     "Renvoie l'identifiant à utiliser ensuite dans « photos ».",
     {"type": "object", "properties": {"consigne": {"type": "string", "maxLength": 120, "description": "Facultatif : ce qu'il faut envoyer (affiché sur la page)."}},
      "additionalProperties": False}, _ECRITURE, o_lien_envoi_photo),
    ("lister_modeles_video", "Lister les vidéos modèles",
     "Liste les vidéos animées (motion design) : zones de texte, photos, formats, options et couleurs.",
     {"type": "object", "properties": {}, "additionalProperties": False}, _LECTURE, o_lister_modeles_video),
    ("creer_video", "Créer une vidéo",
     "Lance la fabrication d'une vidéo modèle en MP4 (1 à 10 minutes). Renvoie un identifiant à suivre avec etat_video. "
     "N'inventez aucun prix, numéro ou nom. Coûte 40 points quand les comptes sont actifs.",
     {"type": "object", "properties": {
         "id_video": {"type": "string"},
         "textes": {"type": "object", "additionalProperties": _TEXTE},
         "couleurs": {"type": "object", "additionalProperties": _HEX},
         "format": {"type": "string", "description": "Facultatif : un des formats de la vidéo (ex. vertical, horizontal)."},
         "options": {"type": "object", "additionalProperties": _TEXTE},
         "photos": {"type": "object", "additionalProperties": _TEXTE},
         "retirer_fond": {"type": "string", "enum": ["auto", "oui", "non"]}},
      "required": ["id_video", "textes"], "additionalProperties": False}, {**_ECRITURE, "openWorldHint": True}, o_creer_video),
    ("etat_video", "État d'une vidéo",
     "Avancement de la fabrication, puis lien MP4 quand elle est prête.",
     {"type": "object", "properties": {"id_travail": {"type": "string"}}, "required": ["id_travail"], "additionalProperties": False},
     _LECTURE, o_etat_video),
]
PAR_NOM = {o[0]: o for o in OUTILS}


def _definitions():
    return [{"name": nom, "title": titre, "description": desc, "inputSchema": schema, "annotations": {"title": titre, **annot}}
            for nom, titre, desc, schema, annot, _ in OUTILS]


def _verifier_arguments(schema, args):
    """Contrôle simple : objet, champs obligatoires, types de base, champs inconnus."""
    if not isinstance(args, dict):
        raise ErreurOutil("Les arguments doivent former un objet JSON.")
    props = schema.get("properties", {})
    absents = [k for k in schema.get("required", []) if k not in args or args[k] in (None, "")]
    if absents:
        raise ErreurOutil("Arguments manquants : " + ", ".join(absents) + ".")
    inconnus = [k for k in args if k not in props]
    if inconnus and schema.get("additionalProperties") is False:
        raise ErreurOutil("Arguments inconnus : " + ", ".join(inconnus) + ".")
    types = {"string": str, "object": dict, "integer": int, "boolean": bool}
    for k, v in args.items():
        t = props.get(k, {}).get("type")
        if v is not None and t in types and not (isinstance(v, types[t]) and not (t == "integer" and isinstance(v, bool))):
            raise ErreurOutil(f"L'argument « {k} » doit être de type {t}.")
        if t == "string" and isinstance(v, str) and "enum" in props[k] and v not in props[k]["enum"]:
            raise ErreurOutil(f"« {k} » vaut : " + ", ".join(props[k]["enum"]) + ".")


def _appeler_outil(nom, args):
    A = _A()
    o = PAR_NOM[nom]
    debut = time.time()
    try:
        _verifier_arguments(o[3], args)
        res = o[5](args)
        res.setdefault("isError", False)
    except ErreurOutil as e:
        res = {"content": [{"type": "text", "text": str(e)}], "isError": True}
    except Exception as e:
        A.app.logger.exception("Connecteur : outil %s", nom)
        res = {"content": [{"type": "text", "text": f"Erreur interne ({type(e).__name__}). Réessayez dans un instant."}], "isError": True}
    A.journal(f"connecteur : {nom} en {time.time() - debut:.1f} s{' (erreur)' if res.get('isError') else ''}")
    return res


# ---------------------------------------------------------------- point d'accès MCP

def _decoder_entete(v):
    if v and v.startswith("=?base64?") and v.endswith("?="):
        try:
            return base64.b64decode(v[9:-2]).decode()
        except Exception:
            return None
    return v


@bp.route("/mcp", methods=["GET", "DELETE"])
def mcp_autres():
    r = _reponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32000, "message": "Méthode HTTP non prise en charge : utilisez POST."}}, 405)
    r.headers["Allow"] = "POST"
    return r


@bp.route("/mcp", methods=["POST"])
def mcp():
    refus = _controle_acces()
    if refus:
        return refus
    _menage()
    corps = request.get_json(silent=True, force=True)
    if isinstance(corps, list):  # lots de messages (versions 2025-03-26) : traités un par un
        reponses = [r for r in (_traiter(m, lot=True) for m in corps) if r is not None]
        return _reponse(reponses) if reponses else _reponse(None, 202)
    if not isinstance(corps, dict):
        return _erreur_rpc(None, -32700, "Corps JSON-RPC illisible.", 400)
    res = _traiter(corps)
    if res is None:
        return _reponse(None, 202)
    if isinstance(res, Response):
        return res
    return _reponse(res)


def _traiter(msg, lot=False):
    """Un message JSON-RPC → dict de réponse, Response (erreur HTTP), ou None (notification/réponse reçue)."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Requête JSON-RPC invalide."}}
    if "method" not in msg:
        return None  # une réponse du client : rien à faire
    methode, id_, params = msg["method"], msg.get("id"), msg.get("params") or {}
    if not isinstance(params, dict):
        params = {}
    notification = "id" not in msg
    meta = params.get("_meta") if isinstance(params.get("_meta"), dict) else {}
    version = meta.get(CLE_VERSION)
    entete = request.headers.get("MCP-Protocol-Version")

    def erreur(code, texte, statut=200, data=None):
        if lot:
            return {"jsonrpc": "2.0", "id": id_, "error": {"code": code, "message": texte, **({"data": data} if data else {})}}
        return _erreur_rpc(id_, code, texte, statut, data)

    if notification:
        return None  # notifications/initialized, notifications/cancelled… : acceptées

    moderne = version is not None and methode != "initialize"
    if moderne:
        if version not in VERSIONS_MODERNES:
            return erreur(-32022, "Unsupported protocol version", 400, {"supported": list(VERSIONS), "requested": version})
        if entete != version:
            return erreur(-32020, f"Header mismatch: MCP-Protocol-Version '{entete}' ne correspond pas à '{version}'.", 400)
        if request.headers.get("Mcp-Method") != methode:
            return erreur(-32020, f"Header mismatch: Mcp-Method '{request.headers.get('Mcp-Method')}' ne correspond pas à '{methode}'.", 400)
        if methode == "tools/call" and _decoder_entete(request.headers.get("Mcp-Name")) != params.get("name"):
            return erreur(-32020, "Header mismatch: Mcp-Name ne correspond pas au nom de l'outil.", 400)
    elif entete and entete not in VERSIONS_ANCIENNES and methode != "initialize":
        if entete in VERSIONS_MODERNES:
            return erreur(-32020, "Header mismatch: _meta io.modelcontextprotocol/protocolVersion absent.", 400)
        return erreur(-32022, "Unsupported protocol version", 400, {"supported": list(VERSIONS), "requested": entete})

    def resultat(r):
        if moderne:
            r = {"resultType": "complete", **r, "_meta": {CLE_SERVEUR: SERVEUR}}
        return {"jsonrpc": "2.0", "id": id_, "result": r}

    capacites = {"tools": {"listChanged": False}}
    if methode == "initialize":
        demandee = str(params.get("protocolVersion") or "")
        choisie = demandee if demandee in VERSIONS_ANCIENNES else VERSIONS_ANCIENNES[0]
        return resultat({"protocolVersion": choisie, "capabilities": capacites, "serverInfo": SERVEUR, "instructions": INSTRUCTIONS})
    if methode == "server/discover":
        return resultat({"supportedVersions": list(VERSIONS), "capabilities": capacites, "instructions": INSTRUCTIONS,
                         "ttlMs": 3600000, "cacheScope": "private", **({} if moderne else {"serverInfo": SERVEUR})})
    if methode == "ping" and not moderne:
        return resultat({})
    if methode == "tools/list":
        r = {"tools": _definitions()}
        if moderne:
            r.update(ttlMs=300000, cacheScope="private")
        return resultat(r)
    if methode == "tools/call":
        nom = params.get("name")
        if nom not in PAR_NOM:
            return erreur(-32602, f"Outil inconnu : {nom}")
        return resultat(_appeler_outil(nom, params.get("arguments") or {}))
    return erreur(-32601, f"Méthode non prise en charge : {methode}", 404 if moderne else 200)


# ---------------------------------------------------------------- pages publiques (liens donnés par les outils)

@bp.route("/mcp/fichiers/<nom>")
def fichier(nom):
    if not re.fullmatch(r"[A-Za-z0-9]{20,40}\.(png|jpg)", nom or ""):
        return "Lien invalide.", 404
    chemin = _chemin("fichiers", nom)
    if not os.path.isfile(chemin) or time.time() - os.path.getmtime(chemin) > DUREE_FICHIERS:
        return "Ce lien a expiré (24 heures). Recréez l'affiche depuis Claude.", 404
    return send_file(chemin, mimetype="image/png" if nom.endswith(".png") else "image/jpeg",
                     download_name="affiche." + nom.rsplit(".", 1)[1], max_age=3600)


@bp.route("/mcp/editeur/<cle>")
def editeur(cle):
    """Données d'une affiche créée depuis Claude, pour l'ouvrir dans l'éditeur (lien /?mcp=…)."""
    lien = _lire("editeurs", cle)
    meta = _lire("affiches", (lien or {}).get("affiche"))
    if not meta:
        return _reponse({"ok": False, "error": "Ce lien a expiré (24 heures)."}, 404)
    return _reponse({"ok": True, "modele": meta["modele"], "textes": meta["textes"], "couleurs": meta["couleurs"],
                     "photos": {k: f"/mcp/fichiers/{v}" for k, v in (meta.get("photos") or {}).items()}})


PAGE_ENVOI = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Envoyer une photo · Affiche+</title><style>
body{{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#f4f5f8;color:#16181d;margin:0;display:flex;min-height:100vh;align-items:center;justify-content:center}}
.carte{{background:#fff;border-radius:18px;padding:26px 22px;max-width:360px;width:88%;box-shadow:0 6px 24px rgba(0,0,0,.08);text-align:center}}
h1{{font-size:20px;margin:0 0 6px}} p{{color:#555;font-size:15px;line-height:1.45;margin:6px 0 16px}}
label{{display:block;background:#1d4ed8;color:#fff;border-radius:12px;padding:14px;font-weight:600;cursor:pointer}}
input{{display:none}} button{{margin-top:12px;width:100%;border:0;border-radius:12px;padding:14px;font-weight:600;font-size:15px;background:#16a34a;color:#fff}}
img{{max-width:100%;border-radius:10px;margin-top:12px}} .ok{{color:#16a34a;font-size:42px}}</style></head><body><div class="carte">{corps}</div>
<script>const i=document.querySelector('input[type=file]');if(i)i.onchange=()=>{{const f=i.files[0];if(!f)return;
const v=document.getElementById('vue');v.src=URL.createObjectURL(f);v.hidden=false;document.querySelector('button').hidden=false;}};</script></body></html>"""


@bp.route("/mcp/envoi/<cle>", methods=["GET", "POST"])
def envoi(cle):
    from markupsafe import escape
    meta = _lire("envois", cle)
    if not meta or meta["expire"] < time.time():
        return PAGE_ENVOI.format(corps="<h1>Lien expiré</h1><p>Demandez à Claude un nouveau lien d'envoi.</p>"), 404
    if meta["utilise"]:
        return PAGE_ENVOI.format(corps="<div class='ok'>✓</div><h1>Photo déjà reçue</h1><p>Vous pouvez revenir dans Claude.</p>")
    if request.method == "GET":
        consigne = escape(meta.get("consigne") or "Choisissez la photo ou le logo à mettre sur votre affiche.")
        return PAGE_ENVOI.format(corps=(
            f"<h1>Envoyer une photo</h1><p>{consigne}</p><form method='post' enctype='multipart/form-data'>"
            "<label>Choisir une photo<input type='file' name='photo' accept='image/*' required></label>"
            "<img id='vue' hidden alt=''><button type='submit' hidden>Envoyer</button></form>"))
    f = request.files.get("photo")
    if not f or not f.filename:
        return PAGE_ENVOI.format(corps="<h1>Aucune photo</h1><p>Revenez en arrière et choisissez une photo.</p>"), 400
    try:
        im = ImageOps.exif_transpose(Image.open(f.stream))
        im.thumbnail((2400, 2400))
        tampon = io.BytesIO()
        if im.mode in ("RGBA", "LA", "P") and "A" in im.convert("RGBA").getbands() and im.convert("RGBA").getchannel("A").getextrema()[0] < 255:
            im.convert("RGBA").save(tampon, format="PNG")
            ext = "png"
        else:
            im.convert("RGB").save(tampon, format="JPEG", quality=92)
            ext = "jpg"
    except Exception:
        return PAGE_ENVOI.format(corps="<h1>Fichier illisible</h1><p>Envoyez une photo JPEG, PNG ou HEIC.</p>"), 400
    nom = meta["photo"] + "." + ext
    with open(_chemin("photos", nom), "wb") as sortie:
        sortie.write(tampon.getvalue())
    _ecrire("photos", meta["photo"], {"fichier": nom})
    meta["utilise"] = True
    _ecrire("envois", cle, meta)
    _A().journal("connecteur : photo reçue par lien d'envoi")
    return PAGE_ENVOI.format(corps="<div class='ok'>✓</div><h1>Photo reçue</h1><p>Vous pouvez revenir dans Claude et lui dire que c'est envoyé.</p>")
