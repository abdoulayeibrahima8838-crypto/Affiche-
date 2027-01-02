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

import qualite_photo
import securite
from adresse_visiteur import adresse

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
    "2) decrire_modele pour connaître les zones de texte, les photos (et celles à demander en priorité) et les éléments ; 3) creer_affiche ; "
    "4) retoucher_affiche (textes, couleurs), traduire_affiche, ou modifier_mise_en_page (déplacer, agrandir, tourner, masquer un élément ; "
    "ajouter un texte, une forme, une image ou un drapeau). Hors modèle (collage de nombreuses photos, mise en page sur mesure) : "
    "composer_affiche_libre avec un HTML/CSS. "
    "Règle absolue : n'invente jamais un prix, un numéro de téléphone, une date, une adresse, un nom ou un chiffre ; "
    "demande-les à l'utilisateur s'ils manquent, et propose-lui les zones facultatives non remplies (logo, téléphone…) indiquées dans la réponse. "
    "Longueur conseillée = max de la zone ; au-delà, le texte est rapetissé (1,5 × max au plus). "
    "Photos : les pièces jointes de la conversation ne peuvent pas être transmises au connecteur ; utilisez une adresse https d'image, "
    "chercher_images (images libres de droits, créditez l'auteur), chercher_drapeau, ou lien_envoi_photo (jusqu'à 10 photos d'un coup, "
    "puis photos_recues, qui signale les photos floues, sombres ou trop petites). Passez id_modele à lien_envoi_photo : le lien se limite au nombre "
    "de photos du modèle (photos_max dans decrire_modele). Les modèles collage_3, collage_5, collage_7 et fete_nationale_collage (10 photos) "
    "acceptent plusieurs photos ; creer_affiche accepte aussi une liste de photos dans l'ordre et l'option ameliorer. "
    "Chaque réponse de création donne le coût, la taille réelle du PNG (l'image montrée est un aperçu réduit) et les éléments modifiables. "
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
    return adresse(request, "")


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
    for numero in sorted(comptes.ADMINS):
        r = comptes.requete("SELECT id FROM comptes WHERE telephone = ?", (numero,), un=True)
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
        im = ImageOps.exif_transpose(securite.ouvrir_image(io.BytesIO(donnees)))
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


_SECONDAIRES = ("logo", "partenaire", "repere", "qr")


def _secondaire(cle):
    return any(x in cle for x in _SECONDAIRES)


def _photos_max(m):
    return len(m.get("photos") or [])


def _qualite(source, donnees):
    """Mesures d'une photo : gardées à l'envoi (lien) ou calculées sur le fichier téléchargé."""
    source = str(source or "").strip()
    if source.startswith("ph") and RE_CLE.match(source):
        q = (_lire("photos", source) or {}).get("qualite")
        if q:
            return q
    return qualite_photo.analyser_octets(donnees)


def _photos(modele_photos, sources, choix_fond, ameliorer=None, rapport=None):
    """{cle: source} ou [sources dans l'ordre] → ({cle: PNG}, ignorées).
    rapport (liste) reçoit, par photo : emplacement, source, défauts de qualité, amélioration faite ; et les photos sans place."""
    if sources is None:
        return {}, []
    connues = {p["cle"]: p for p in modele_photos}
    sortie, ignorees = {}, []
    if isinstance(sources, list):
        # liste ordonnée : photos principales d'abord, dans l'ordre du modèle ; le reste n'a pas de place
        places = [p["cle"] for p in modele_photos if not _secondaire(p["cle"])] or [p["cle"] for p in modele_photos]
        liste = [str(x or "").strip() for x in sources if str(x or "").strip()]
        sources = dict(zip(places, liste))
        for k, src in enumerate(liste[len(places):], start=len(places) + 1):
            ignorees.append(f"photo n° {k} ({src[:24]}) : pas de place")
            if rapport is not None:
                rapport.append({"source": src, "sans_place": True})
    elif not isinstance(sources, dict):
        raise ErreurOutil("« photos » : un objet { emplacement: adresse ou identifiant } ou une liste dans l'ordre.")
    tout = ameliorer is True
    choix_amelio = set(ameliorer) if isinstance(ameliorer, list) else set()
    for cle, source in sources.items():
        if cle not in connues:
            ignorees.append(cle)
            continue
        if not str(source or "").strip():
            continue
        brut = _photo_brute(source)
        logo = _secondaire(cle)
        mesures = _qualite(source, brut)
        defs = qualite_photo.defauts(mesures, logo=logo)
        fait = False
        if (tout or cle in choix_amelio) and not logo:
            try:
                im = ImageOps.exif_transpose(securite.ouvrir_image(io.BytesIO(brut)))
                im.load()
                im.thumbnail((2000, 2000))
                im = qualite_photo.ameliorer(im, mesures)
                tampon = io.BytesIO()
                im.save(tampon, format="PNG")
                brut, fait = tampon.getvalue(), True
            except Exception:
                pass
        sortie[cle] = _preparer_png(brut, _mode_fond(connues[cle], choix_fond))
        if rapport is not None:
            rapport.append({"emplacement": cle, "source": str(source).strip()[:200], "defauts": defs, "amelioree": fait,
                            "mesures": mesures})
    return sortie, ignorees


def _notes_photos(rapport, m):
    """Phrases sur la qualité des photos et les photos d'un lien d'envoi restées sans place."""
    notes, donnees = [], {}
    mauvaises = [r for r in rapport if r.get("defauts")]
    if mauvaises:
        notes.append("Qualité des photos : " + " ; ".join(f"{r['emplacement']} ({r['source'][:20]}) : {', '.join(r['defauts'])}"
                                                         + (" — améliorée" if r.get("amelioree") else "") for r in mauvaises)
                     + ". " + qualite_photo.conseil([d for r in mauvaises for d in r["defauts"]]))
    ameliorees = [r["emplacement"] for r in rapport if r.get("amelioree")]
    if ameliorees:
        notes.append("Amélioration automatique appliquée à : " + ", ".join(ameliorees) + ".")
    # photos reçues par un lien d'envoi mais pas utilisées
    utilisees = {r["source"] for r in rapport if r.get("emplacement")}
    envois = {(_lire("photos", r["source"]) or {}).get("envoi") for r in rapport if r.get("emplacement") and str(r["source"]).startswith("ph")}
    oubliees = []
    for e in filter(None, envois):
        for pid in (_lire("envois", e) or {}).get("photos", []):
            if pid not in utilisees and (_lire("photos", pid) or {}).get("fichier"):
                oubliees.append(pid)
    oubliees += [r["source"] for r in rapport if r.get("sans_place")]
    if oubliees:
        notes.append(f"Photos reçues mais non utilisées ({len(oubliees)}) : " + ", ".join(dict.fromkeys(oubliees)) +
                     f". Ce modèle accepte {_photos_max(m)} photo(s) au plus : choisissez lesquelles garder, prenez un modèle collage "
                     "(fete_nationale_collage : 10 photos), ajoutez-les avec modifier_mise_en_page (ajouter_image) ou utilisez composer_affiche_libre.")
    donnees["qualite_photos"] = [dict(r) for r in rapport if r.get("emplacement")]
    if oubliees:
        donnees["photos_non_utilisees"] = list(dict.fromkeys(oubliees))
    return " ".join(notes), donnees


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
    def lg(v):  # les astérisques de mise en valeur ne s'affichent pas
        return len(v.replace("*", ""))
    refuses = [f"{k} ({lg(v)} caractères ; {connues[k]['max']} conseillés, {int(connues[k]['max'] * 1.5)} au plus)"
               for k, v in textes.items() if v and lg(v) > connues[k]["max"] * 1.5]
    if refuses:
        raise ErreurOutil("Textes beaucoup trop longs : " + " ; ".join(refuses) + ". Raccourcissez-les et réessayez.")
    trop_longs = [f"{k} ({lg(v)} caractères pour {connues[k]['max']} conseillés)" for k, v in textes.items() if v and lg(v) > connues[k]["max"]]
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

# Éléments de l'affiche qu'on peut déplacer, agrandir, masquer… (mêmes clés que l'éditeur Affiche+)
LECTURE_ELEMENTS = """() => {
  const A = document.getElementById('affiche'); if (!A) return [];
  const rA = A.getBoundingClientRect(), aire = rA.width * rA.height, out = [];
  document.querySelectorAll('[data-ri]').forEach(e => {  // modèle (#affiche) et ajouts (#calques)
    if (e.closest('[data-vide]') || e.ownerSVGElement) return;  // l'intérieur d'un dessin se déplace avec lui
    const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden') return;
    const r = e.getBoundingClientRect(); if (r.width < 14 || r.height < 14) return;
    let texte = ''; for (const n of e.childNodes) if (n.nodeType === 3) texte += n.textContent;
    texte = texte.replace(/\\s+/g, ' ').trim();
    const image = e.tagName === 'IMG' || (cs.backgroundImage || '').indexOf('url(') >= 0 || e.tagName.toLowerCase() === 'image';
    let type = texte ? 'texte' : image ? 'image' : (e.tagName.toLowerCase() === 'svg' ? 'dessin' : 'forme');
    if ((type === 'forme' || type === 'dessin') && r.width * r.height < aire * 0.012) return;
    const o = { cle: e.getAttribute('data-ri'), type, x: Math.round(r.left - rA.left), y: Math.round(r.top - rA.top), l: Math.round(r.width), h: Math.round(r.height) };
    if (texte) o.texte = texte.slice(0, 60);
    if (e.hasAttribute('data-calque')) o.ajout = true;
    if (e.getAttribute('data-photo')) o.photo = e.getAttribute('data-photo');
    out.push(o);
  });
  const rang = { texte: 0, image: 1, dessin: 2, forme: 3 };
  out.sort((a, b) => rang[a.type] - rang[b.type] || (b.l * b.h) - (a.l * a.h));
  return out.slice(0, 80);
}"""


def _script_retouches_vide():
    import retouches as RT
    return (RT.SCRIPT % "{}").replace("<script>", "", 1).rsplit("</script>", 1)[0]


def _sources_calques(meta):
    A = _A()
    sources = {}
    for cle, src in (meta.get("calques_sources") or {}).items():
        if src.get("drapeau"):
            uri = A.drapeau_uri(src["drapeau"])
        else:
            try:
                with open(_chemin("fichiers", src["fichier"]), "rb") as f:
                    uri = A.preparer_photo(SimpleNamespace(stream=io.BytesIO(f.read()), filename="photo.png"))
            except (OSError, KeyError):
                uri = ""
        if uri:
            sources[cle] = uri
    return sources


def _construire_html(meta, m, photos_png):
    """HTML final : modèle (ou composition libre) + images et textes ajoutés + retouches de mise en page."""
    A = _A()
    retouches = meta.get("retouches") or {}
    calques = meta.get("calques") or []
    largeur, hauteur = meta.get("largeur") or m["largeur"], meta.get("hauteur") or m["hauteur"]
    photos = {k: A.preparer_photo(SimpleNamespace(stream=io.BytesIO(v), filename="photo.png")) for k, v in photos_png.items()}
    if meta.get("libre"):
        html = _document_libre(meta["libre"], largeur, hauteur, photos, meta.get("couleurs") or {})
        polices_modele = {"polices": list(A.POLICES)}
    else:
        html = A.html_affiche(m, meta["textes"], photos, meta["couleurs"])
        polices_modele = m
    if calques:
        html = A.appliquer_calques(html, calques, _sources_calques(meta), largeur, hauteur)
    html = A.ajouter_polices(html, polices_modele, A.polices_utilisees(retouches, calques))
    html = A.appliquer_retouches(html, retouches)
    return html, largeur, hauteur, bool(retouches)


def _lancer_rendu(id_affiche, m, photos_png):
    """Rendu dans un fil ; l'appel attend au plus ATTENTE_RENDU secondes."""
    A = _A()
    evt = threading.Event()
    TRAVAUX[id_affiche] = evt

    def travail():
        meta = _lire("affiches", id_affiche) or {}
        try:
            html, largeur, hauteur, avec_script = _construire_html(meta, m, photos_png)
            chemin = _chemin("rendus", id_affiche + ".png")
            elements = A.rendre_png(html, largeur, hauteur, chemin, apres=LECTURE_ELEMENTS,
                                    avant_apres=None if avec_script else [_script_retouches_vide()])
            with open(chemin, "rb") as f:
                png = f.read()
            with Image.open(chemin) as im:
                taille = list(im.size)
            meta.update(etat="fini", png=_garder_fichier(png, "png"), apercu=_garder_fichier(_apercu_jpeg(chemin), "jpg"),
                        taille_png=taille, elements=elements or [])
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


def _nouvelle_affiche(m, textes, couleurs, photos_png, parent=None, motif="affiche", extra=None):
    """Enregistre puis rend une affiche ; paie 20 points sauf retouche d'une affiche payée depuis moins de 24 h."""
    A = _A()
    import comptes
    id_affiche = _nouvelle_cle("af")
    gratuite = bool(parent and parent.get("paye_jusqua", 0) > time.time())
    prix = 0 if gratuite else comptes.POINTS_AFFICHE
    paye_par = _payer(prix, f"{motif} « {m['nom']} »", "affiche:" + id_affiche)
    photos_fichiers = {k: _garder_fichier(v, "png") for k, v in photos_png.items()}
    meta = {"id": id_affiche, "modele": m["id"], "textes": textes, "couleurs": couleurs, "photos": photos_fichiers,
            "etat": "en_cours", "cree": time.time(), "prix": prix, "paye_par": paye_par, "gratuite": gratuite,
            "paye_jusqua": parent["paye_jusqua"] if gratuite else time.time() + DUREE_FICHIERS,
            "editeur": _nouvelle_cle()}
    for cle in ("retouches", "calques", "calques_sources", "libre", "largeur", "hauteur"):
        if extra and extra.get(cle) is not None:
            meta[cle] = extra[cle]
        elif parent and parent.get(cle) is not None and not (extra and cle in extra):
            meta[cle] = parent[cle]
    _ecrire("affiches", id_affiche, meta)
    if not meta.get("libre"):
        _ecrire("editeurs", meta["editeur"], {"affiche": id_affiche})
    A.journal(f"connecteur : {motif} {m['id']} ({len(photos_png)} photo(s))")
    _lancer_rendu(id_affiche, m, photos_png)
    return _resultat_affiche(id_affiche)


def _cout_texte(meta):
    """Phrase sur le coût de la création."""
    import comptes
    if not comptes.BASE_OK:
        return "Coût : gratuit actuellement (20 points par affiche quand les comptes Affiche+ seront actifs ; retouches gratuites pendant 24 h)."
    if meta.get("gratuite") or not meta.get("prix"):
        return "Coût : aucun (retouche d'une affiche déjà payée il y a moins de 24 h)."
    solde = (comptes.charger(meta["paye_par"]) or {}).get("points") if meta.get("paye_par") else None
    return f"Coût : {meta['prix']} points débités" + (f" ; solde : {solde} points." if solde is not None else ".")


def _manquants(meta, m):
    """Zones facultatives et photos non remplies, à proposer à l'utilisateur."""
    if meta.get("libre"):
        return []
    A = _A()
    me = A.etendre(m, meta.get("textes") or {})
    textes = meta.get("textes") or {}
    zones = [f"{c['cle']} ({c['label']})" for c in me["champs"] if not c.get("requis") and not str(textes.get(c["cle"], "")).strip()
             and c.get("exemple")]
    photos = [f"{p['cle']} ({p['label']})" for p in m["photos"] if p["cle"] not in (meta.get("photos") or {})]
    return zones[:12] + ["photo " + x for x in photos[:8]]


def _modele_de(meta):
    """Modèle d'une affiche : celui du catalogue, ou un modèle minimal pour une composition libre."""
    if meta.get("libre"):
        return {"id": "libre", "nom": "Composition libre", "photos": [], "champs": [], "largeur": meta["largeur"],
                "hauteur": meta["hauteur"], "couleurs": meta.get("couleurs") or {}, "polices": []}
    return _modele(meta["modele"])


def _elements_texte(elements, n=40):
    lignes = []
    for e in (elements or [])[:n]:
        quoi = f" « {e['texte']} »" if e.get("texte") else (f" (photo {e['photo']})" if e.get("photo") else "")
        lignes.append(f"- {e['cle']} : {e['type']}{' ajouté' if e.get('ajout') else ''}{quoi} à x={e['x']}, y={e['y']}, {e['l']}×{e['h']} px")
    return "\n".join(lignes)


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
    m = _modele_de(meta)
    l_png, h_png = meta.get("taille_png") or [m["largeur"] * 2, m["hauteur"] * 2]
    manquants = _manquants(meta, m)
    cout = _cout_texte(meta)
    infos.update(lien_png=f"{base}/mcp/fichiers/{meta['png']}", expire="24 heures", textes=meta["textes"], couleurs=meta["couleurs"],
                 format=f"{m['largeur']}×{m['hauteur']}", png=f"{l_png}×{h_png} px (pleine résolution, ×2)",
                 apercu="image réduite (environ 1 Mo au plus) ; le PNG est en pleine résolution",
                 zones_non_remplies=manquants, cout=cout, elements=meta.get("elements") or [])
    if not meta.get("libre"):
        infos["lien_editeur"] = f"{base}/?mcp={meta['editeur']}"
    with open(_chemin("fichiers", meta["apercu"]), "rb") as f:
        apercu = base64.b64encode(f.read()).decode()
    texte = (f"Affiche prête ({m['nom']}, format {m['largeur']}×{m['hauteur']}). L'image ci-dessus est un aperçu réduit ; "
             f"PNG pleine résolution {l_png}×{h_png} px (valable 24 h) : {infos['lien_png']}\n")
    if infos.get("lien_editeur"):
        texte += f"Ouvrir et ajuster dans l'éditeur Affiche+ : {infos['lien_editeur']}\n"
    texte += f"Identifiant pour retoucher, traduire ou modifier la mise en page : {id_affiche}\n{cout}\n"
    if manquants:
        texte += ("Zones facultatives non remplies : " + ", ".join(manquants) +
                  ". Proposez à l'utilisateur de les compléter (logo, téléphone, adresse…) s'il le souhaite ; ne les inventez pas.\n")
    if meta.get("elements"):
        texte += "Éléments modifiables avec modifier_mise_en_page (clé : type, position, taille) :\n" + _elements_texte(meta["elements"])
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


_ELEMENTS_MODELES = {}


def _elements_modele(m):
    """Éléments ciblables d'un modèle (rendu de l'exemple, gardé en mémoire)."""
    if m["id"] in _ELEMENTS_MODELES:
        return _ELEMENTS_MODELES[m["id"]]
    A = _A()
    try:
        me = A.etendre(m) if m.get("listes") else m
        textes = {c["cle"]: c.get("exemple", "") for c in me["champs"]}
        html = A.html_affiche(me, textes, {}, me["couleurs"])
        chemin = _chemin("rendus", _nouvelle_cle("el") + ".png")
        elements = A.rendre_png(html, me["largeur"], me["hauteur"], chemin, echelle=1, apres=LECTURE_ELEMENTS,
                                avant_apres=[_script_retouches_vide()]) or []
        try:
            os.unlink(chemin)
        except OSError:
            pass
    except Exception:
        A.app.logger.exception("Connecteur : éléments du modèle illisibles")
        return []
    _ELEMENTS_MODELES[m["id"]] = elements
    return elements


def o_decrire_modele(a):
    m = _modele(a.get("id_modele"))
    A = _A()
    secondaires = ("logo", "partenaire", "repere", "qr")
    photos = [{"cle": p["cle"], "role": p["label"], "fond_retire": bool(p.get("detourer")), "aide": p.get("aide", ""),
               "recommandee": not any(x in p["cle"] for x in secondaires),
               "si_absente": {"motif": "remplacée par un motif aux couleurs de l'affiche", "decor": "remplacée par un décor"}.get(p.get("repli"), "laissée vide")}
              for p in m["photos"]]
    donnees = {
        "id": m["id"], "nom": m["nom"], "domaine": m.get("domaine", ""), "format": _format(m), "description": m["description"],
        "zones": [{"cle": c["cle"], "role": c["label"], "max": c["max"], "max_accepte": int(c["max"] * 1.5), "obligatoire": bool(c.get("requis")),
                   "mise_en_valeur": A.zone_mise_en_valeur(m, c["cle"]),
                   "exemple": c.get("exemple", ""), "aide": c.get("aide", "")} for c in m["champs"]],
        "listes": [{"prefixe": li["prefixe"], "suffixes": li["suffixes"], "lignes_de_base": li["base"], "lignes_max": li["max"],
                    "note": f"Lignes en plus : {li['prefixe']}{li['base'] + 1}{li['suffixes'][0]}…"} for li in m.get("listes", [])],
        "photos": photos, "nombre_photos": len(m["photos"]), "photos_max": _photos_max(m),
        "photos_principales_max": sum(1 for p in photos if p["recommandee"]),
        "photos_en_plus": f"jusqu'à {MAX_AJOUTS} images, textes, formes ou drapeaux en plus avec modifier_mise_en_page après la création",
        "couleurs": m["couleurs"], "apercu": f"{_base()}/static/modeles/{m['id']}.png",
        "astuce": ("Dans les zones marquées mise_en_valeur, un mot entre *astérisques* prend la couleur d'accent ; ailleurs les astérisques sont retirés. "
                   "Une zone facultative laissée vide disparaît avec son icône."),
        "elements": _elements_modele(m),
    }
    recommandees = [p["cle"] for p in photos if p["recommandee"]]
    return _ok(f"Modèle {m['nom']} ({_format(m)}) : {len(m['champs'])} zone(s), {len(m['photos'])} emplacement(s) photo "
               f"(photos_max = {_photos_max(m)} : au-delà, les photos ne sont pas utilisées)"
               + (f" (à demander en priorité : {', '.join(recommandees)})" if recommandees else "")
               + ". Longueur conseillée = max ; jusqu'à 1,5 × max accepté (le texte est alors rapetissé).", donnees)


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
    rapport = []
    photos, ignorees = _photos(m["photos"], a.get("photos"), choix, a.get("ameliorer"), rapport)
    notes = []
    if inconnues:
        notes.append("Zones inconnues ignorées : " + ", ".join(inconnues[:10]) + " (voir decrire_modele).")
    inconnus = [x for x in ignorees if "pas de place" not in x]
    if inconnus:
        notes.append("Emplacements photo inconnus ignorés : " + ", ".join(inconnus[:10]) + ".")
    if trop_longs:
        notes.append("Textes trop longs (ils seront rapetissés) : " + ", ".join(trop_longs[:6]) + ".")
    note_ph, donnees_ph = _notes_photos(rapport, m)
    if note_ph:
        notes.append(note_ph)
    resultat = _nouvelle_affiche(me, textes, couleurs, photos)
    if donnees_ph.get("qualite_photos") or donnees_ph.get("photos_non_utilisees"):
        resultat["structuredContent"].update(donnees_ph)
    return _ajouter_note(resultat, " ".join(notes)) if notes else resultat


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
    return meta, _modele_de(meta), photos


def _pas_libre(meta, quoi):
    if meta.get("libre"):
        raise ErreurOutil(f"Cette affiche est une composition libre : {quoi} n'est pas possible. Utilisez modifier_mise_en_page, "
                          "ou recomposez-la avec composer_affiche_libre.")


def o_retoucher_affiche(a):
    A = _A()
    meta, base_m, photos = _parent(a.get("id_affiche"))
    _pas_libre(meta, "la retouche des textes par consigne")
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
                 "Une demande de déplacement, de taille ou d'ajout d'élément n'est pas possible ici : dis-le et conseille l'outil modifier_mise_en_page.")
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
            textes[k] = changees[k] = v.strip()[: int(zones[k]["max"] * 1.5)]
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
    _pas_libre(meta, "la traduction automatique")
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
    m = _modele(a.get("id_modele")) if a.get("id_modele") else None
    plafond = max(1, min(10, _photos_max(m))) if m else 10
    nombre = max(1, min(plafond, int(a.get("nombre") or plafond)))
    if m and not a.get("consigne"):
        a = dict(a, consigne=f"Pour l'affiche « {m['nom']} » : {nombre} photo{'s' if nombre > 1 else ''} au plus.")
    cle = _nouvelle_cle()
    ids = [_nouvelle_cle("ph") for _ in range(nombre)]
    _ecrire("envois", cle, {"photos": ids, "recues": 0, "expire": time.time() + DUREE_ENVOI, "utilise": False,
                            "consigne": str(a.get("consigne") or "")[:120]})
    for pid in ids:
        _ecrire("photos", pid, {"fichier": None, "envoi": cle})
    url = f"{_base()}/mcp/envoi/{cle}"
    texte = ((f"Le modèle {m['id']} accepte {plafond} photo(s) au plus : le lien est limité à {nombre}.\n" if m else "") +
             f"Donnez ce lien à l'utilisateur : il choisit jusqu'à {nombre} photo(s) sur son téléphone, en une ou plusieurs fois "
             f"(lien valable 1 heure) : {url}\nIdentifiants des photos, dans l'ordre d'envoi : " + ", ".join(ids) +
             ".\nQuand il confirme l'envoi, appelez photos_recues avec l'identifiant d'envoi " + cle +
             " pour savoir combien sont arrivées, puis utilisez ces identifiants dans « photos » (creer_affiche, creer_video), "
             "dans modifier_mise_en_page (ajouter_image) ou composer_affiche_libre.")
    return _ok(texte, {"url": url, "id_envoi": cle, "photo_ids": ids, "photo_id": ids[0], "valable_minutes": 60, "photos_max": nombre})


def o_photos_recues(a):
    meta = _lire("envois", str(a.get("id_envoi") or ""))
    if not meta:
        raise ErreurOutil("Envoi inconnu ou expiré : créez un nouveau lien avec lien_envoi_photo.")
    recues = [pid for pid in meta.get("photos", [meta.get("photo")]) if (_lire("photos", pid) or {}).get("fichier")]
    attente = [pid for pid in meta.get("photos", []) if pid not in recues]
    expire = max(0, int((meta["expire"] - time.time()) / 60))
    qualite, alertes = {}, []
    for k, pid in enumerate(recues, start=1):
        mes = (_lire("photos", pid) or {}).get("qualite")
        defs = qualite_photo.defauts(mes) if mes else []
        qualite[pid] = {"defauts": defs, "mesures": mes}
        if defs:
            alertes.append(f"photo {k} ({pid}) : {', '.join(defs)}")
    texte = (f"{len(recues)} photo(s) reçue(s)" + (" : " + ", ".join(recues) if recues else "") +
             (f". Encore {len(attente)} place(s) libre(s) sur ce lien (valable {expire} min)." if attente and expire else "."))
    if alertes:
        texte += ("\nQualité à signaler à l'utilisateur : " + " ; ".join(alertes) + ". "
                  + qualite_photo.conseil([d for q in qualite.values() for d in q["defauts"]])
                  + " Il peut renvoyer une meilleure photo, ou utiliser ameliorer=true dans creer_affiche.")
    elif recues:
        texte += "\nQualité : rien à signaler (netteté, lumière, contraste et taille corrects)."
    return _ok(texte, {"recues": recues, "places_libres": len(attente) if expire else 0, "minutes_restantes": expire, "qualite": qualite})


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
    if not videos.reserver(cle):
        raise ErreurOutil("Le serveur termine un autre traitement : réessayez dans une minute.")
    try:
        uid = _payer(videos.POINTS_VIDEO, f"vidéo « {m['nom']} »", "video:" + cle)
    except Exception:
        videos.TRAVAUX.pop(cle, None)
        raise
    if uid:
        videos._noter_travail(cle, uid, "en_cours")
    videos.TRAVAUX[cle]["debit"] = uid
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

# ---------------------------------------------------------------- mise en page libre (déplacer, agrandir, ajouter)

MAX_AJOUTS = 12
ACTIONS_MEP = ("deplacer", "redimensionner", "tourner", "masquer", "afficher", "couleur", "opacite", "premier_plan", "arriere_plan",
               "ajouter_texte", "ajouter_forme", "ajouter_image", "ajouter_drapeau", "supprimer_ajout", "reinitialiser")


def _nombre(op, cle, defaut=None, bas=None, haut=None):
    v = op.get(cle, defaut)
    if v is None:
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise ErreurOutil(f"« {cle} » doit être un nombre.")
    if bas is not None:
        v = max(bas, v)
    if haut is not None:
        v = min(haut, v)
    return v


def o_modifier_mise_en_page(a):
    A = _A()
    import retouches as RT
    meta, m, photos = _parent(a.get("id_affiche"))
    ops = a.get("operations")
    if not isinstance(ops, list) or not ops:
        raise ErreurOutil("« operations » : donnez une liste d'opérations, par exemple [{\"action\": \"deplacer\", \"element\": \"…\", \"dx\": 40}].")
    if len(ops) > 30:
        raise ErreurOutil("30 opérations au plus par appel.")
    largeur, hauteur = meta.get("largeur") or m["largeur"], meta.get("hauteur") or m["hauteur"]
    R = json.loads(json.dumps(meta.get("retouches") or {}))
    C = json.loads(json.dumps(meta.get("calques") or []))
    sources = dict(meta.get("calques_sources") or {})
    boites = {e["cle"]: e for e in meta.get("elements") or []}
    faits = []

    def nouveau_n():
        n = 1
        while any(c["n"] == n for c in C):
            n += 1
        return n

    def placer(r, op, defaut_x=None, defaut_y=None):
        cx = _nombre(op, "x", defaut_x if defaut_x is not None else largeur / 2)
        cy = _nombre(op, "y", defaut_y if defaut_y is not None else hauteur / 2)
        r["x"], r["y"] = round(cx - largeur / 2), round(cy - hauteur / 2)

    for i, op in enumerate(ops, 1):
        if not isinstance(op, dict) or op.get("action") not in ACTIONS_MEP:
            raise ErreurOutil(f"Opération {i} : « action » vaut " + ", ".join(ACTIONS_MEP) + ".")
        act = op["action"]
        cle = str(op.get("element") or "").strip()
        if act.startswith("ajouter_"):
            if len(C) >= MAX_AJOUTS:
                raise ErreurOutil(f"{MAX_AJOUTS} ajouts au plus sur une affiche.")
            n = nouveau_n()
            r = {}
            if act == "ajouter_texte":
                texte = str(op.get("texte") or "").strip()[:240]
                if not texte:
                    raise ErreurOutil(f"Opération {i} : « texte » est vide.")
                C.append({"n": n, "l": 0.35, "t": texte})
                taille = _nombre(op, "taille", round(largeur * 0.06), 12, 400)
                s = round(taille / round(largeur * 0.06), 3)
                if s != 1:
                    r["s"] = max(0.2, min(4.0, s))
                if op.get("police"):
                    if op["police"] not in RT.POLICES_EDITEUR:
                        raise ErreurOutil("Police : " + ", ".join(RT.POLICES_EDITEUR) + ".")
                    r["ff"] = op["police"]
                if op.get("graisse") in (400, 500, 700, 800, 900):
                    r["fw"] = op["graisse"]
                r["c"] = op.get("couleur") or "#FFFFFF"
                if op.get("fond"):
                    r["bg"] = op["fond"]
            elif act == "ajouter_forme":
                forme = str(op.get("forme") or "")
                if forme not in RT.ELEMENTS_BIBLIO:
                    raise ErreurOutil("Forme inconnue. Formes possibles : " + ", ".join(list(RT.ELEMENTS_BIBLIO)[:60]) + "…")
                C.append({"n": n, "l": round(max(0.05, min(1.0, _nombre(op, "largeur", largeur * 0.22) / largeur)), 3), "el": forme})
                r["c"] = op.get("couleur") or (meta.get("couleurs") or {}).get("principale") or "#E3141F"
            else:  # image ou drapeau
                if act == "ajouter_drapeau":
                    code = str(op.get("pays") or "").strip().lower()
                    if not A.drapeau_uri(code):
                        raise ErreurOutil(f"Drapeau « {code} » inconnu : utilisez chercher_drapeau pour trouver le code du pays.")
                    sources[f"calque_{n}"] = {"drapeau": code}
                    l_def = largeur * 0.3
                else:
                    brut = _photo_brute(op.get("photo"))
                    png = _preparer_png(brut, "ia" if op.get("retirer_fond") is True else None)
                    sources[f"calque_{n}"] = {"fichier": _garder_fichier(png, "png")}
                    l_def = largeur * 0.35
                C.append({"n": n, "l": round(max(0.05, min(1.0, _nombre(op, "largeur", l_def) / largeur)), 3)})
            placer(r, op)
            if op.get("angle") is not None:
                r["r"] = round(_nombre(op, "angle", 0, -180, 180))
            R[f"calque:{n}"] = r
            faits.append(f"{act.replace('_', ' ')} (élément calque:{n})")
            continue
        if not cle:
            raise ErreurOutil(f"Opération {i} : indiquez « element » (une clé de la liste des éléments).")
        if act == "reinitialiser":
            if cle == "tout":
                R = {k: v for k, v in R.items() if k.startswith("calque:")}
            else:
                R.pop(cle, None)
            faits.append(f"réinitialiser {cle}")
            continue
        if cle not in boites and cle not in R:
            raise ErreurOutil(f"Élément « {cle} » inconnu sur cette affiche : prenez une clé de la liste « elements » (etat_affiche).")
        if act == "supprimer_ajout":
            if not cle.startswith("calque:"):
                raise ErreurOutil("supprimer_ajout ne concerne que les éléments ajoutés (calque:N) ; pour un élément du modèle, utilisez masquer.")
            n = int(cle.split(":")[1])
            C = [c for c in C if c["n"] != n]
            R.pop(cle, None)
            sources.pop(f"calque_{n}", None)
            faits.append(f"supprimer {cle}")
            continue
        r = R.setdefault(cle, {})
        b = boites.get(cle)
        if act == "deplacer":
            if op.get("dx") is not None or op.get("dy") is not None:
                r["x"] = round(r.get("x", 0) + _nombre(op, "dx", 0))
                r["y"] = round(r.get("y", 0) + _nombre(op, "dy", 0))
            elif b and (op.get("x") is not None or op.get("y") is not None):
                r["x"] = round(r.get("x", 0) + _nombre(op, "x", b["x"]) - b["x"])
                r["y"] = round(r.get("y", 0) + _nombre(op, "y", b["y"]) - b["y"])
            else:
                raise ErreurOutil(f"Opération {i} : donnez dx/dy (décalage) ou x/y (nouvelle position du coin haut-gauche).")
        elif act == "redimensionner":
            if op.get("echelle") is not None:
                f = _nombre(op, "echelle", 1, 0.1, 6)
            elif op.get("largeur") is not None and b:
                f = _nombre(op, "largeur", b["l"], 10, 4000) / max(1, b["l"])
            else:
                raise ErreurOutil(f"Opération {i} : donnez « echelle » (ex. 1.3) ou « largeur » en pixels.")
            r["s"] = round(max(0.2, min(4.0, r.get("s", 1) * f)), 3)
        elif act == "tourner":
            r["r"] = round(_nombre(op, "angle", 0, -180, 180))
        elif act == "masquer":
            r["h"] = 1
        elif act == "afficher":
            r.pop("h", None)
        elif act == "couleur":
            if op.get("couleur"):
                r["c"] = op["couleur"]
            if op.get("fond"):
                r["f"] = op["fond"]
        elif act == "opacite":
            r["o"] = _nombre(op, "opacite", 1, 0.05, 1)
        elif act == "premier_plan":
            r["z"] = 1
        elif act == "arriere_plan":
            r["z"] = -1
        faits.append(f"{act.replace('_', ' ')} {cle}")
    R = RT.lire_retouches(R)
    C = RT.lire_calques(C) if C else []
    # lire_calques garde texte, élément et largeur ; on garde les sources des images
    sources = {k: v for k, v in sources.items() if any(f"calque_{c['n']}" == k for c in C)}
    me = A.etendre(m, meta["textes"]) if not meta.get("libre") else m
    return _ajouter_note(_nouvelle_affiche(me, meta["textes"], meta["couleurs"], photos, parent=meta, motif="mise en page",
                                           extra={"retouches": R, "calques": C, "calques_sources": sources}),
                         "Mise en page modifiée : " + " ; ".join(faits) + ". Nouvelle version créée (l'ancienne reste disponible).")


# ---------------------------------------------------------------- composition libre (HTML/CSS contrôlé)

FORMATS_LIBRES = {"carre": (1080, 1080), "portrait": (1080, 1350), "story": (1080, 1920), "paysage": (1920, 1080),
                  "a4": (1240, 1754), "banniere": (1500, 500)}
BALISES_LIBRES = {"div", "span", "p", "h1", "h2", "h3", "h4", "h5", "h6", "b", "strong", "i", "em", "u", "s", "small", "sup", "sub", "br", "hr",
                  "img", "ul", "ol", "li", "section", "header", "footer", "article", "aside", "figure", "figcaption", "blockquote", "mark",
                  "table", "thead", "tbody", "tr", "td", "th", "style",
                  "svg", "g", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "text", "tspan", "defs", "lineargradient",
                  "radialgradient", "stop", "clippath", "mask", "pattern", "image", "use", "filter", "fegaussianblur", "feoffset", "femerge",
                  "femergenode", "fecolormatrix", "feblend", "feflood", "fecomposite", "fedropshadow", "textpath",
                  "main", "nav", "address", "time", "dl", "dt", "dd", "q", "cite", "code", "pre", "wbr", "del", "ins", "center", "symbol", "marker",
                  "feturbulence", "fedisplacementmap", "femorphology", "fetile", "fecomponenttransfer", "fefuncr", "fefuncg", "fefuncb",
                  "fefunca", "caption", "tfoot", "colgroup", "col"}
BALISES_VIDES = {"br", "img", "hr", "wbr", "col"}
# balises bannies sans contenu ni fermeture : on les saute, sans supprimer ce qui les suit
BANNIES_VIDES = {"link", "meta", "base", "input", "embed", "frame"}
# balises supprimées avec tout leur contenu
BALISES_BANNIES = {"script", "iframe", "object", "embed", "noscript", "template", "foreignobject", "audio", "video", "canvas", "form",
                   "textarea", "select", "button", "input", "title", "link", "meta", "base", "animate", "animatetransform", "animatemotion",
                   "set", "frame", "frameset", "applet", "portal", "math"}
ATTRIBUTS_LIBRES = {"class", "id", "style", "width", "height", "viewbox", "preserveaspectratio", "xmlns", "fill", "stroke", "stroke-width",
                    "stroke-linecap", "stroke-linejoin", "stroke-dasharray", "stroke-dashoffset", "stroke-opacity", "fill-opacity", "fill-rule",
                    "clip-rule", "opacity", "d", "cx", "cy", "r", "rx", "ry", "x", "y", "x1", "y1", "x2", "y2", "fx", "fy", "points",
                    "transform", "offset", "stop-color", "stop-opacity", "gradientunits", "gradienttransform", "patternunits",
                    "patterntransform", "font-family", "font-size", "font-weight", "font-style", "text-anchor", "dominant-baseline",
                    "letter-spacing", "clip-path", "mask", "filter", "stddeviation", "dx", "dy", "in", "in2", "result", "values", "type",
                    "mode", "flood-color", "flood-opacity", "operator", "startoffset", "alt", "colspan", "rowspan", "src", "href",
                    "xlink:href", "maskunits", "clippathunits", "filterunits", "primitiveunits", "spreadmethod", "lang", "dir",
                    "maskcontentunits", "patterncontentunits", "stroke-miterlimit", "vector-effect", "paint-order", "shape-rendering",
                    "text-rendering", "color", "display", "visibility", "overflow", "text-decoration", "word-spacing", "font-variant",
                    "alignment-baseline", "baseline-shift", "textlength", "lengthadjust", "rotate", "pathlength", "basefrequency",
                    "numoctaves", "seed", "scale", "stitchtiles", "xchannelselector", "ychannelselector", "radius", "k1", "k2", "k3", "k4",
                    "slope", "intercept", "amplitude", "exponent", "tablevalues", "edgemode", "markerwidth", "markerheight", "markerunits",
                    "marker-start", "marker-mid", "marker-end", "refx", "refy", "orient", "align", "valign", "role",
                    # attributs data- lus par nos scripts sans danger ; les autres (data-arc-h, data-ro…) pourraient y injecter du HTML
                    "data-z", "data-contact", "data-photo"}
RE_DATA_IMAGE = re.compile(r"^data:image/(png|jpeg|jpg|gif|webp|svg\+xml)[;,]", re.I)


def _url_libre(v, noms_photos, ancre=False):
    """Adresse permise dans une composition : photo:NOM, drapeau:xx, image data:, ou #ancre (SVG). Sinon None."""
    v = (v or "").strip().strip("'\"").strip()
    if ancre and v.startswith("#") and re.fullmatch(r"#[A-Za-z][\w.-]*", v):
        return v
    if v.lower().startswith("photo:"):
        nom = v[6:]
        return f"__PHOTO__{nom}__" if nom in noms_photos else None
    if v.lower().startswith("drapeau:"):
        return _A().drapeau_uri(v[8:]) or None
    if RE_DATA_IMAGE.match(v) and len(v) < 3_000_000 and not re.search(r"[\s\"'<>]", v.split(",", 1)[0]):
        return v
    return None


def _css_libre(css, noms_photos):
    """CSS sans import, sans police externe et sans adresse, sauf celles de _url_libre."""
    css = (css or "").replace("\x00", "")
    morceaux, i = [], 0
    while (d := css.find("/*", i)) >= 0:  # commentaires
        morceaux.append(css[i:d])
        f = css.find("*/", d + 2)
        i = f + 2 if f >= 0 else len(css)
    css = ("".join(morceaux) + css[i:]).replace("\\", "")  # pas d'échappements : ils masqueraient « url( »
    # 1) chaque url(…) est contrôlée et mise de côté
    gardees, sortie, i = [], [], 0
    motif = re.compile(r"url\(\s*", re.I)
    while mo := motif.search(css, i):
        sortie.append(css[i:mo.start()])
        q = css[mo.end():mo.end() + 1]
        if q and q in "\"'":
            fin_v = css.find(q, mo.end() + 1)
            valeur, fin = css[mo.end() + 1:fin_v], css.find(")", fin_v) if fin_v >= 0 else -1
        else:
            fin = css.find(")", mo.end())
            valeur = css[mo.end():fin]
        if fin < 0:  # url( jamais refermée : la suite est illisible
            i = len(css)
            break
        cible = _url_libre(valeur, noms_photos, ancre=True)
        if cible:
            for a, b in (('"', "%22"), ("<", "%3C"), (">", "%3E"), ("\n", " "), ("\r", " ")):
                cible = cible.replace(a, b)
            gardees.append(f'url("{cible}")')
            sortie.append(f"\x00{len(gardees) - 1}\x00")
        else:
            sortie.append("none")
        i = fin + 1
    css = "".join(sortie) + css[i:]
    # 2) le reste, jusqu'à ce que plus rien ne change (un retrait peut en recomposer un autre)
    css = css.replace("<", "")  # « <style> » dans un SVG est lu comme du HTML : aucune balise ne doit y survivre
    for _ in range(20):
        avant = css
        css = re.sub(r"@(import|namespace|charset)[^;]*;?", "", css, flags=re.I)
        css = re.sub(r"@font-face\s*(\{[^}]*\}?)?", "", css, flags=re.I)
        css = re.sub(r"(expression|image-set|(?<![\w-])src|(?<![\w-])image|url)\s*\(|javascript:|behavior\s*:|-moz-binding", "none(", css, flags=re.I)
        if css == avant:
            break
    else:
        return ""
    return re.sub("\x00(\\d+)\x00", lambda mo: gardees[int(mo.group(1))], css)


def nettoyer_page(source, images):
    """Page complète fournie par un visiteur → (contenu sûr de <body>, attributs sûrs de <body>). images : {nom: adresse de l'image}."""
    corps, attributs = _nettoyer_html(source, set(images), page=True)
    for nom in sorted(images, key=len, reverse=True):
        corps, attributs = (x.replace(f"__PHOTO__{nom}__", images[nom]) for x in (corps, attributs))
    return corps, attributs


def _nettoyer_html(source, noms_photos, page=False):
    """Garde une composition visuelle sûre : aucune balise active, aucun script, aucune adresse externe."""
    from html.parser import HTMLParser
    from html import escape

    class Filtre(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.sortie, self.bannie, self.dans_style, self.css, self.page = [], 0, False, [], ""

        def handle_starttag(self, tag, attrs, fermee=False):
            t = tag.lower()
            if t in BANNIES_VIDES:
                return
            if self.bannie or t in BALISES_BANNIES:
                if not fermee and t in BALISES_BANNIES:
                    self.bannie += 1
                return
            if t == "style":
                self.dans_style, self.css = True, []
                return
            if t not in BALISES_LIBRES and t != "body":
                return
            garde = []
            for nom, val in attrs:
                n = nom.lower()
                val = "" if val is None else str(val)
                if n.startswith("on") or n not in ATTRIBUTS_LIBRES:
                    continue
                if n == "style":
                    val = _css_libre(val, noms_photos)
                elif n in ("src", "href", "xlink:href"):
                    if t in ("img", "image"):  # images : photo:NOM, drapeau:xx ou data:image
                        val = _url_libre(val, noms_photos)
                    else:  # liens internes du SVG seulement (#id)
                        val = val.strip() if re.fullmatch(r"#[A-Za-z][\w.-]*", val.strip()) else None
                    if not val:
                        continue
                else:
                    val = val.replace("\\", "")
                    if re.search(r"javascript:|url\s*\((?!\s*['\"]?#)|image-set\s*\(|(?<![\w-])src\s*\(", val, re.I):
                        continue
                garde.append(f' {n}="{escape(val, quote=True)}"')
            if t == "body":
                self.page = self.page or "".join(x for x in garde if x.startswith((" class=", " style=", " id=")))
                return
            self.sortie.append(f"<{t}{''.join(garde)}{' /' if fermee else ''}>")

        def handle_startendtag(self, tag, attrs):
            self.handle_starttag(tag, attrs, fermee=True)

        def handle_endtag(self, tag):
            t = tag.lower()
            if t in BANNIES_VIDES:
                return
            if t in BALISES_BANNIES:
                self.bannie = max(0, self.bannie - 1)
                return
            if self.bannie:
                return
            if t == "style" and self.dans_style:
                self.dans_style = False
                self.sortie.append("<style>" + _css_libre("".join(self.css), noms_photos) + "</style>")
                return
            if t in BALISES_LIBRES and t not in BALISES_VIDES:
                self.sortie.append(f"</{t}>")

        def handle_data(self, data):
            if self.bannie:
                return
            if self.dans_style:
                self.css.append(data)
            else:
                self.sortie.append(escape(data, quote=False))

    f = Filtre()
    f.feed(source or "")
    f.close()
    return ("".join(f.sortie), f.page) if page else "".join(f.sortie)


def _document_libre(corps, largeur, hauteur, photos, couleurs):
    A = _A()
    for nom, uri in photos.items():
        corps = corps.replace(f"__PHOTO__{nom}__", uri)
    corps = re.sub(r"__PHOTO__[^_\s\"']{1,40}__", "", corps)
    p, ac = couleurs.get("principale", "#1E3A8A"), couleurs.get("accent", "#F2B01E")
    return ("<!DOCTYPE html><html lang=\"fr\"><head><meta charset=\"UTF-8\"><style>" + A.css_polices(tuple(A.POLICES)) +
            f"* {{ box-sizing: border-box; margin: 0; padding: 0; }} body {{ width: {largeur}px; height: {hauteur}px; }}"
            f"#affiche {{ position: relative; width: {largeur}px; height: {hauteur}px; overflow: hidden; font-family: 'Poppins', sans-serif; "
            f"--principale: {p}; --accent: {ac}; --largeur: {largeur}px; --hauteur: {hauteur}px; }}"
            ".fit { overflow: hidden; min-width: 0; }</style></head><body><div id=\"affiche\">" + corps + "</div></body></html>")


def o_composer_affiche_libre(a):
    fmt = str(a.get("format") or "portrait")
    if fmt not in FORMATS_LIBRES:
        raise ErreurOutil("Format : " + ", ".join(f"{k} ({l}×{h})" for k, (l, h) in FORMATS_LIBRES.items()) + ".")
    largeur, hauteur = FORMATS_LIBRES[fmt]
    sources = a.get("photos") or {}
    if not isinstance(sources, dict) or len(sources) > 12:
        raise ErreurOutil("« photos » : objet { nom: adresse https ou identifiant ph… }, 12 au plus.")
    retirer = set(a.get("retirer_fond") or [])
    photos_png = {}
    for nom, src in sources.items():
        if not re.fullmatch(r"[A-Za-z0-9-]{1,30}", str(nom)):
            raise ErreurOutil(f"Nom de photo « {nom} » : lettres, chiffres et tirets seulement (ex. « p1 »).")
        photos_png[nom] = _preparer_png(_photo_brute(src), "ia" if nom in retirer else None)
    html = str(a.get("html") or "")
    if len(html) > 400_000:
        raise ErreurOutil("HTML trop long (400 000 caractères au plus).")
    corps = _nettoyer_html(html, set(photos_png))
    if not re.sub(r"<[^>]+>", "", corps).strip() and "<img" not in corps and "<svg" not in corps:
        raise ErreurOutil("La composition est vide après nettoyage (balises non permises ?). Utilisez des div, span, img, svg et du CSS.")
    couleurs = {"principale": "#1E3A8A", "accent": "#F2B01E"}
    for k, v in (a.get("couleurs") or {}).items():
        if k in couleurs and re.fullmatch(r"#[0-9a-fA-F]{6}", str(v)):
            couleurs[k] = v.upper()
    m = {"id": "libre", "nom": "Composition libre", "photos": [], "champs": [], "largeur": largeur, "hauteur": hauteur, "couleurs": couleurs}
    return _nouvelle_affiche(m, {}, couleurs, photos_png, motif="composition libre",
                             extra={"libre": corps, "largeur": largeur, "hauteur": hauteur})


# ---------------------------------------------------------------- drapeaux et images libres

_DRAPEAUX = []


def _drapeaux():
    if not _DRAPEAUX:
        with open(os.path.join(_A().DOSSIER_DRAPEAUX, "drapeaux.json"), encoding="utf-8") as f:
            _DRAPEAUX.extend(json.load(f))
    return _DRAPEAUX


def o_chercher_drapeau(a):
    q = _norm(a.get("pays"))
    if not q:
        raise ErreurOutil("Indiquez le pays (nom ou code), par exemple « Niger » ou « ne ».")
    res = [d for d in _drapeaux() if d["code"] == q or q in _norm(d["nom"]) or q in _norm(d["en"])][:10]
    if not res:
        raise ErreurOutil(f"Aucun drapeau pour « {a.get('pays')} ». Essayez le nom en français ou en anglais.")
    base = _base()
    sortie = [{"code": d["code"], "pays": d["nom"], "image": f"{base}/static/drapeaux/{d['code']}.svg"} for d in res]
    texte = ("Drapeaux trouvés : " + ", ".join(f"{d['pays']} ({d['code']})" for d in sortie) +
             ". Utilisation : modifier_mise_en_page avec {\"action\": \"ajouter_drapeau\", \"pays\": \"" + sortie[0]["code"] + "\"} ; "
             "composer_affiche_libre avec <img src=\"drapeau:" + sortie[0]["code"] + "\"> ; modèle fete_nationale_collage, zone « drapeau ». "
             "Source : flag-icons (licence MIT).")
    return _ok(texte, {"drapeaux": sortie, "licence": "MIT (flag-icons)"})


LICENCES_OK = ("cc0", "pdm", "by", "by-sa", "public domain", "cc by", "cc-by", "cc by-sa", "cc-by-sa", "pd")


def _json_web(url, entetes=None):
    req = urllib.request.Request(url, headers={"User-Agent": "AffichePlus/1.0 (https://affiche-plus.onrender.com; connecteur Claude)",
                                               "Accept": "application/json", **(entetes or {})})
    with urllib.request.urlopen(req, timeout=12) as r:
        return json.loads(r.read(3_000_000).decode("utf-8"))


def _images_openverse(q, n):
    d = _json_web("https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(
        {"q": q, "license_type": "commercial", "page_size": n, "mature": "false"}))
    out = []
    for r in d.get("results") or []:
        lic = (r.get("license") or "").lower()
        if lic not in ("cc0", "pdm", "by", "by-sa"):
            continue
        out.append({"titre": (r.get("title") or "")[:90], "auteur": (r.get("creator") or "inconnu")[:60],
                    "licence": ("CC " + lic.upper() + " " + (r.get("license_version") or "")).strip() if lic not in ("cc0", "pdm") else
                    ("CC0" if lic == "cc0" else "Domaine public"),
                    "url": r.get("url"), "vignette": r.get("thumbnail") or r.get("url"), "page": r.get("foreign_landing_url"),
                    "source": "Openverse / " + (r.get("source") or ""), "attribution": (r.get("attribution") or "")[:300]})
    return out


def _images_commons(q, n):
    d = _json_web("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "query", "format": "json", "generator": "search", "gsrsearch": "filetype:bitmap " + q, "gsrnamespace": 6,
         "gsrlimit": min(20, n * 2), "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 1600}))
    out = []
    for page in (d.get("query") or {}).get("pages", {}).values():
        info = (page.get("imageinfo") or [{}])[0]
        md = info.get("extmetadata") or {}
        lic = re.sub(r"<[^>]+>", "", (md.get("LicenseShortName") or {}).get("value", "")).strip()
        if not lic or not any(lic.lower().startswith(x) for x in ("cc0", "cc by", "cc-by", "public domain", "pd")):
            continue
        if re.search(r"(\bnc\b|\bnd\b|-nc|-nd)", lic.lower()):
            continue
        auteur = re.sub(r"<[^>]+>", "", (md.get("Artist") or {}).get("value", "")).strip()[:60] or "inconnu"
        out.append({"titre": page.get("title", "").replace("File:", "")[:90], "auteur": auteur, "licence": lic,
                    "url": info.get("thumburl") or info.get("url"), "vignette": info.get("thumburl") or info.get("url"),
                    "page": info.get("descriptionurl"), "source": "Wikimedia Commons",
                    "attribution": f"{auteur}, {lic}, via Wikimedia Commons"})
        if len(out) >= n:
            break
    return out


def _images_pexels(q, n):
    cle = os.environ.get("PEXELS_API_KEY")
    if not cle:
        return []
    d = _json_web("https://api.pexels.com/v1/search?" + urllib.parse.urlencode({"query": q, "per_page": n, "locale": "fr-FR"}),
                  {"Authorization": cle})
    return [{"titre": (p.get("alt") or "")[:90], "auteur": p.get("photographer") or "", "licence": "Licence Pexels (usage commercial permis)",
             "url": (p.get("src") or {}).get("large2x"), "vignette": (p.get("src") or {}).get("medium"), "page": p.get("url"),
             "source": "Pexels", "attribution": f"Photo : {p.get('photographer')} / Pexels"} for p in d.get("photos") or []]


def o_chercher_images(a):
    q = str(a.get("requete") or "").strip()[:120]
    if len(q) < 2:
        raise ErreurOutil("Indiquez ce qu'il faut chercher (en anglais de préférence : « african market », « dunes Niger »…).")
    n = max(1, min(12, int(a.get("nombre") or 8)))
    sources = [("Pexels", _images_pexels)] if os.environ.get("PEXELS_API_KEY") else []
    sources += [("Openverse", _images_openverse), ("Wikimedia Commons", _images_commons)]
    resultats, erreurs = [], []
    for nom, f in sources:
        try:
            resultats += f(q, n)
        except Exception as e:
            erreurs.append(f"{nom} ({type(e).__name__})")
        if len(resultats) >= n:
            break
    resultats = [r for r in resultats if r.get("url")][:n]
    if not resultats:
        raise ErreurOutil("Aucune image libre trouvée" + (" — sources indisponibles : " + ", ".join(erreurs) if erreurs else "") +
                          ". Essayez d'autres mots (en anglais), ou demandez une photo à l'utilisateur (lien_envoi_photo).")
    lignes = "\n".join(f"{i}. {r['titre'] or 'sans titre'} — {r['auteur']} — {r['licence']} — {r['url']}" for i, r in enumerate(resultats, 1))
    texte = ("Images libres d'usage commercial (vérifiez la licence et créditez l'auteur si la licence le demande, CC BY / CC BY-SA) :\n"
             + lignes + "\nUtilisez l'adresse « url » dans « photos » (creer_affiche, composer_affiche_libre) ou dans ajouter_image."
             + ("\nSources indisponibles : " + ", ".join(erreurs) if erreurs else ""))
    return _ok(texte, {"images": resultats})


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
     "Donne les zones de texte d'un modèle (clé, rôle, longueur conseillée et acceptée, obligatoire, exemple), ses emplacements photo (recommandés, remplacement si absente), ses listes, ses couleurs et ses éléments modifiables.",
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
     "Renvoie un aperçu réduit, un lien PNG pleine résolution (24 h, taille indiquée), un lien vers l'éditeur Affiche+, un identifiant, le coût, les zones facultatives non remplies (à proposer à l'utilisateur) et les éléments modifiables. "
     "N'inventez jamais prix, numéros, dates ou noms : utilisez ceux donnés par l'utilisateur. "
     "Photos : adresse https d'une image, ou identifiant obtenu avec lien_envoi_photo ; la qualité de chaque photo est contrôlée "
     "(floue, sombre, terne, trop petite) et signalée, avec l'option ameliorer. Coûte 20 points quand les comptes sont actifs.",
     {"type": "object", "properties": {
         "id_modele": {"type": "string", "description": "Identifiant du modèle."},
         "textes": {"type": "object", "additionalProperties": _TEXTE, "description": "{ clé de zone: texte } (voir decrire_modele). *mot* = mis en valeur dans les zones marquées mise_en_valeur."},
         "couleurs": {"type": "object", "properties": {"principale": _HEX, "accent": _HEX}, "additionalProperties": False,
                      "description": "Facultatif : couleurs #RRGGBB."},
         "photos": {"anyOf": [{"type": "object", "additionalProperties": _TEXTE},
                              {"type": "array", "items": _TEXTE, "maxItems": 12}],
                    "description": "Facultatif : { emplacement photo: adresse https ou identifiant ph… }, ou une liste dans l'ordre "
                                   "(placée dans les emplacements photo du modèle, logo à part ; au-delà de photos_max, signalées non utilisées)."},
         "ameliorer": {"anyOf": [{"type": "boolean"}, {"type": "array", "items": {"type": "string"}}],
                       "description": "Facultatif : true = correction douce de toutes les photos (lumière, contraste, couleurs, légère netteté) ; "
                                      "ou liste d'emplacements. Ne rattrape pas un vrai flou."},
         "retirer_fond": {"type": "string", "enum": ["auto", "oui", "non"], "description": "auto (défaut) : selon le modèle et pour les logos."}},
      "required": ["id_modele", "textes"], "additionalProperties": False}, {**_ECRITURE, "openWorldHint": True}, o_creer_affiche),
    ("etat_affiche", "État d'une affiche",
     "Renvoie l'affiche (aperçu, liens, coût, éléments modifiables), notamment quand sa création a pris plus de temps.",
     {"type": "object", "properties": {"id_affiche": {"type": "string"}}, "required": ["id_affiche"], "additionalProperties": False},
     _LECTURE, o_etat_affiche),
    ("retoucher_affiche", "Retoucher l'affiche",
     "Change les textes ou les couleurs d'une affiche créée, selon une consigne en français (ex. « mets le prix à 2 500 F », « fond bleu nuit »). "
     "Crée une nouvelle version. Pour déplacer, agrandir, masquer ou ajouter un élément : modifier_mise_en_page. Coûte 1 point.",
     {"type": "object", "properties": {"id_affiche": {"type": "string"}, "consigne": {"type": "string", "maxLength": 800}},
      "required": ["id_affiche", "consigne"], "additionalProperties": False}, _ECRITURE, o_retoucher_affiche),
    ("traduire_affiche", "Traduire l'affiche",
     "Traduit les textes d'une affiche (anglais, français, haoussa, zarma, arabe) et crée la version traduite. À faire relire. Coûte 1 point.",
     {"type": "object", "properties": {"id_affiche": {"type": "string"},
                                       "langue": {"type": "string", "enum": ["en", "fr", "ha", "dje", "ar"]}},
      "required": ["id_affiche", "langue"], "additionalProperties": False}, _ECRITURE, o_traduire_affiche),
    ("lien_envoi_photo", "Lien pour envoyer des photos",
     "Crée un lien (valable 1 heure) que l'utilisateur ouvre sur son téléphone pour envoyer jusqu'à 10 photos ou logos, en une ou plusieurs fois. "
     "Renvoie les identifiants des photos (dans l'ordre d'envoi) à utiliser ensuite dans « photos », et un identifiant d'envoi pour photos_recues.",
     {"type": "object", "properties": {"consigne": {"type": "string", "maxLength": 120, "description": "Facultatif : ce qu'il faut envoyer (affiché sur la page)."},
                                       "id_modele": {"type": "string", "description": "Facultatif mais conseillé : le modèle visé ; le lien est alors limité à son nombre de photos (photos_max)."},
                                       "nombre": {"type": "integer", "minimum": 1, "maximum": 10, "description": "Nombre de photos attendues (10 par défaut, ou photos_max du modèle)."}},
      "additionalProperties": False}, _ECRITURE, o_lien_envoi_photo),
    ("modifier_mise_en_page", "Modifier la mise en page",
     "Modifie la mise en page d'une affiche créée (nouvelle version, gratuite dans les 24 h). Opérations, dans l'ordre : "
     "deplacer (element + dx/dy en px, ou x/y = nouveau coin haut-gauche), redimensionner (element + echelle, ou largeur en px), "
     "tourner (element + angle), masquer / afficher (element), couleur (element + couleur du texte et/ou fond #RRGGBB), opacite (element + opacite 0,05-1), "
     "premier_plan / arriere_plan (element), reinitialiser (element, ou « tout ») ; "
     "ajouter_texte (texte, taille en px, police, couleur, graisse 400-900, fond), ajouter_forme (forme de la bibliothèque, largeur, couleur), "
     "ajouter_image (photo : adresse https ou identifiant ph…, largeur, retirer_fond), ajouter_drapeau (pays : code ISO, largeur) — "
     "pour les ajouts, x/y = centre de l'élément en px (centre de l'affiche par défaut) ; supprimer_ajout (element calque:N). "
     "Clés des éléments : liste « elements » de creer_affiche, etat_affiche ou decrire_modele. Polices : Poppins, Montserrat, Anton, "
     "Archivo Black, Playfair Display, Lilita One, Caveat, Great Vibes. 12 ajouts au plus.",
     {"type": "object", "properties": {
         "id_affiche": {"type": "string"},
         "operations": {"type": "array", "minItems": 1, "maxItems": 30, "items": {"type": "object", "properties": {
             "action": {"type": "string", "enum": list(ACTIONS_MEP)}, "element": {"type": "string"},
             "dx": {"type": "number"}, "dy": {"type": "number"}, "x": {"type": "number"}, "y": {"type": "number"},
             "echelle": {"type": "number"}, "largeur": {"type": "number"}, "angle": {"type": "number"}, "opacite": {"type": "number"},
             "couleur": _HEX, "fond": _HEX, "texte": {"type": "string", "maxLength": 240}, "taille": {"type": "number"},
             "police": {"type": "string"}, "graisse": {"type": "integer"}, "forme": {"type": "string"},
             "photo": {"type": "string"}, "pays": {"type": "string"}, "retirer_fond": {"type": "boolean"}},
             "required": ["action"]}}},
      "required": ["id_affiche", "operations"], "additionalProperties": False}, _ECRITURE, o_modifier_mise_en_page),
    ("composer_affiche_libre", "Composer une affiche libre",
     "Crée une affiche sur mesure à partir d'un HTML/CSS que vous écrivez (collage de nombreuses photos, mise en page hors modèle). "
     "Le contenu est placé dans un cadre #affiche aux dimensions du format (position: relative ; placez vos blocs en position absolue en px). "
     "Permis : div, span, p, h1-h6, img, listes, tableaux, svg (formes, dégradés, filtres, texte) et une balise <style>. "
     "Retirés : scripts, iframes, formulaires, liens, toute adresse externe. Images : src=\"photo:NOM\" (NOM = clé de « photos »), "
     "src=\"drapeau:ne\" (drapeau d'un pays), ou data:image ; même chose dans url() en CSS. "
     "Polices intégrées : Poppins, Montserrat, Anton, Archivo Black, Playfair Display, Lilita One, Caveat, Great Vibes. "
     "Variables CSS : --principale, --accent, --largeur, --hauteur. Classe « fit » : le texte rapetisse pour tenir dans sa boîte. "
     "Rendu en ×2 (PNG). Ensuite : modifier_mise_en_page pour ajuster. N'inventez ni prix, ni numéro, ni date. Coûte 20 points quand les comptes sont actifs.",
     {"type": "object", "properties": {
         "format": {"type": "string", "enum": list(FORMATS_LIBRES), "description": "carre 1080×1080, portrait 1080×1350, story 1080×1920, paysage 1920×1080, a4 1240×1754, banniere 1500×500."},
         "html": {"type": "string", "maxLength": 400000},
         "photos": {"type": "object", "additionalProperties": _TEXTE, "description": "{ NOM: adresse https ou identifiant ph… }, 12 au plus."},
         "retirer_fond": {"type": "array", "items": {"type": "string"}, "description": "Noms des photos dont il faut retirer le fond."},
         "couleurs": {"type": "object", "properties": {"principale": _HEX, "accent": _HEX}, "additionalProperties": False}},
      "required": ["format", "html"], "additionalProperties": False}, {**_ECRITURE, "openWorldHint": True}, o_composer_affiche_libre),
    ("photos_recues", "Photos reçues",
     "Indique quelles photos sont arrivées par un lien d'envoi (identifiant d'envoi donné par lien_envoi_photo), avec un contrôle de qualité "
     "par photo (floue, sombre, terne, trop petite) à signaler à l'utilisateur.",
     {"type": "object", "properties": {"id_envoi": {"type": "string"}}, "required": ["id_envoi"], "additionalProperties": False},
     _LECTURE, o_photos_recues),
    ("chercher_drapeau", "Chercher un drapeau",
     "Trouve le drapeau d'un pays (nom en français ou en anglais, ou code ISO) parmi 270 drapeaux libres (flag-icons, MIT) et donne son code "
     "pour ajouter_drapeau, composer_affiche_libre (drapeau:code) ou le modèle fete_nationale_collage.",
     {"type": "object", "properties": {"pays": {"type": "string"}}, "required": ["pays"], "additionalProperties": False},
     _LECTURE, o_chercher_drapeau),
    ("chercher_images", "Chercher des images libres",
     "Cherche des photos libres d'usage commercial (Openverse, Wikimedia Commons ; Pexels si configuré) : titre, auteur, licence, adresse. "
     "Mots en anglais conseillés. Créditez l'auteur quand la licence le demande (CC BY, CC BY-SA).",
     {"type": "object", "properties": {"requete": {"type": "string", "maxLength": 120},
                                       "nombre": {"type": "integer", "minimum": 1, "maximum": 12}},
      "required": ["requete"], "additionalProperties": False}, {**_LECTURE, "openWorldHint": True}, o_chercher_images),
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


OUTILS_VIDEO = {"lister_modeles_video", "creer_video", "etat_video"}


def _video_permise():
    """Vidéos en pause : le connecteur ne les propose que si le compte administrateur est déclaré et créé."""
    import comptes
    if comptes.VIDEO_OUVERTE:
        return True
    try:
        return bool(comptes.BASE_OK and _compte_payeur())
    except ErreurOutil:
        return False


def _definitions():
    video = _video_permise()
    return [{"name": nom, "title": titre, "description": desc, "inputSchema": schema, "annotations": {"title": titre, **annot}}
            for nom, titre, desc, schema, annot, _ in OUTILS if video or nom not in OUTILS_VIDEO]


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
        if nom in OUTILS_VIDEO and not _video_permise():
            import comptes
            raise ErreurOutil(comptes.MESSAGE_PILOTE)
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
    photos = {k: f"/mcp/fichiers/{v}" for k, v in (meta.get("photos") or {}).items()}
    for k, src in (meta.get("calques_sources") or {}).items():
        if src.get("fichier"):
            photos[k] = f"/mcp/fichiers/{src['fichier']}"
        elif src.get("drapeau"):
            photos[k] = f"/static/drapeaux/{src['drapeau']}.svg"
    return _reponse({"ok": True, "modele": meta["modele"], "textes": meta["textes"], "couleurs": meta["couleurs"], "photos": photos,
                     "retouches": meta.get("retouches") or {}, "calques": meta.get("calques") or []})


PAGE_ENVOI = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Envoyer des photos · Affiche+</title><style>
body{{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#f4f5f8;color:#16181d;margin:0;display:flex;min-height:100vh;align-items:center;justify-content:center}}
.carte{{background:#fff;border-radius:18px;padding:26px 22px;max-width:380px;width:88%;box-shadow:0 6px 24px rgba(0,0,0,.08);text-align:center}}
h1{{font-size:20px;margin:0 0 6px}} p{{color:#555;font-size:15px;line-height:1.45;margin:6px 0 16px}}
label{{display:block;background:#1d4ed8;color:#fff;border-radius:12px;padding:14px;font-weight:600;cursor:pointer}}
input{{display:none}} button{{margin-top:12px;width:100%;border:0;border-radius:12px;padding:14px;font-weight:600;font-size:15px;background:#16a34a;color:#fff}}
.vues{{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:12px}}
.vue{{position:relative;aspect-ratio:1;border-radius:10px;overflow:hidden;background:#eee}}
.vue img{{width:100%;height:100%;object-fit:cover;display:block}}
.vue b{{position:absolute;left:5px;top:5px;background:#1d4ed8;color:#fff;border-radius:9px;font-size:12px;padding:1px 7px}}
.vue i{{position:absolute;right:4px;top:3px;background:rgba(0,0,0,.6);color:#fff;border-radius:50%;width:24px;height:24px;line-height:24px;font-style:normal;cursor:pointer}}
.ok{{color:#16a34a;font-size:42px}}</style></head><body><div class="carte">{corps}</div>
<script>const i=document.querySelector('input[type=file]');let choix=[];
function vues(){{const v=document.getElementById('vues');v.innerHTML='';choix.forEach((f,k)=>{{const d=document.createElement('div');d.className='vue';
d.innerHTML='<img alt=""><b>'+(k+1)+'</b><i title="Retirer">×</i>';d.querySelector('img').src=URL.createObjectURL(f);
d.querySelector('i').onclick=()=>{{choix.splice(k,1);majInput();vues();}};v.append(d);}});
document.querySelector('button').hidden=!choix.length;const r=document.getElementById('reste');if(r)r.textContent=choix.length+' / '+i.dataset.max;}}
function majInput(){{const dt=new DataTransfer();choix.forEach(f=>dt.items.add(f));i.files=dt.files;}}
if(i)i.onchange=()=>{{const max=+i.dataset.max;const nouv=[...i.files].filter(f=>!choix.includes(f));choix=choix.concat(nouv).slice(0,max);majInput();vues();}};</script></body></html>"""


@bp.route("/mcp/envoi/<cle>", methods=["GET", "POST"])
def envoi(cle):
    from markupsafe import escape
    meta = _lire("envois", cle)
    if not meta or meta["expire"] < time.time():
        return PAGE_ENVOI.format(corps="<h1>Lien expiré</h1><p>Demandez à Claude un nouveau lien d'envoi.</p>"), 404
    ids = meta.get("photos") or ([meta["photo"]] if meta.get("photo") else [])
    libres = [pid for pid in ids if not (_lire("photos", pid) or {}).get("fichier")]
    if not libres:
        return PAGE_ENVOI.format(corps="<div class='ok'>✓</div><h1>Photos déjà reçues</h1><p>Vous pouvez revenir dans Claude.</p>")
    if request.method == "GET":
        consigne = escape(meta.get("consigne") or "Choisissez les photos ou le logo à mettre sur votre affiche.")
        plusieurs = len(libres) > 1
        return PAGE_ENVOI.format(corps=(
            f"<h1>Envoyer {'des photos' if plusieurs else 'une photo'}</h1><p>{consigne}"
            + (f"<br><small>Jusqu'à {len(libres)} photos, dans l'ordre où vous les choisissez (<span id='reste'>0 / {len(libres)}</span>).</small>" if plusieurs else "")
            + "</p><form method='post' enctype='multipart/form-data'>"
            f"<label>Choisir {'des photos' if plusieurs else 'une photo'}<input type='file' name='photos' accept='image/*' data-max='{len(libres)}'{' multiple' if plusieurs else ''} required></label>"
            "<div class='vues' id='vues'></div><button type='submit' hidden>Envoyer</button></form>"))
    fichiers = [f for f in request.files.getlist("photos") + request.files.getlist("photo") if f and f.filename][:len(libres)]
    if not fichiers:
        return PAGE_ENVOI.format(corps="<h1>Aucune photo</h1><p>Revenez en arrière et choisissez une photo.</p>"), 400
    recues = 0
    for f, pid in zip(fichiers, libres):
        try:
            im = ImageOps.exif_transpose(securite.ouvrir_image(f.stream))
            im.thumbnail((2400, 2400))
            tampon = io.BytesIO()
            if im.mode in ("RGBA", "LA", "P") and im.convert("RGBA").getchannel("A").getextrema()[0] < 255:
                im.convert("RGBA").save(tampon, format="PNG")
                ext = "png"
            else:
                im.convert("RGB").save(tampon, format="JPEG", quality=92)
                ext = "jpg"
        except Exception:
            continue
        nom = pid + "." + ext
        with open(_chemin("photos", nom), "wb") as sortie:
            sortie.write(tampon.getvalue())
        try:
            mesures = qualite_photo.analyser(im)
        except Exception:
            mesures = None
        _ecrire("photos", pid, {"fichier": nom, "envoi": cle, "qualite": mesures})
        recues += 1
    if not recues:
        return PAGE_ENVOI.format(corps="<h1>Fichier illisible</h1><p>Envoyez des photos JPEG, PNG ou HEIC.</p>"), 400
    meta["recues"] = meta.get("recues", 0) + recues
    meta["utilise"] = recues >= len(libres)
    _ecrire("envois", cle, meta)
    _A().journal(f"connecteur : {recues} photo(s) reçue(s) par lien d'envoi")
    return PAGE_ENVOI.format(corps=f"<div class='ok'>✓</div><h1>{recues} photo{'s' if recues > 1 else ''} reçue{'s' if recues > 1 else ''}</h1>"
                             "<p>Vous pouvez revenir dans Claude et lui dire que c'est envoyé.</p>")
