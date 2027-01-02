"""Comptes clients, points et packs d'Affiche+.

1 point = 100 F. Une affiche téléchargée = 20 points (2 000 F). L'IA se paie aussi en points.
Paiement par Mobile Money : le client envoie l'argent au numéro d'Affiche+ et saisit la référence ;
l'administrateur vérifie puis valide, ce qui crédite les points.

Base de données : DATABASE_URL (PostgreSQL, à garder hors de Render gratuit qui efface ses bases au bout de 30 jours),
sinon un fichier SQLite local (effacé à chaque redéploiement sur Render gratuit : seulement pour les essais).
"""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import unicodedata

from flask import Blueprint, Response, g, has_request_context, jsonify, render_template, request
from werkzeug.security import check_password_hash, generate_password_hash

import securite
from adresse_visiteur import adresse

bp = Blueprint("comptes", __name__)

# ---------------------------------------------------------------- barème
PRIX_POINT = int(os.environ.get("PRIX_POINT", "100"))  # francs CFA
POINTS_AFFICHE = int(os.environ.get("POINTS_AFFICHE", "20"))  # 2 000 F
GRATUITES_PAR_MOIS = int(os.environ.get("GRATUITES_PAR_MOIS", "2"))
BONUS_INSCRIPTION = int(os.environ.get("BONUS_INSCRIPTION", "10"))
VALIDITE_JOURS = int(os.environ.get("VALIDITE_JOURS", "60"))
DUREE_RETELECHARGEMENT = 24 * 3600  # même affiche corrigée : pas de nouveau débit pendant 24 h

PACKS = {
    "essentiel": {"nom": "Essentiel", "affiches": 5, "points": 100, "prix": 9000,
                  "inclus": ["Tous les modèles, sans mention", "Éditeur complet et Mes modèles", "Formats réseaux (carré, statut, bannière)"]},
    "pro": {"nom": "Pro", "affiches": 10, "points": 200, "prix": 16000,
            "inclus": ["Tout Essentiel", "Vidéo pour le statut WhatsApp", "PDF pour l'imprimeur"]},
    "entreprise": {"nom": "Entreprise", "affiches": 25, "points": 500, "prix": 35000,
                   "inclus": ["Tout Pro", "Le meilleur prix par affiche", "Accompagnement prioritaire"]},
}
RANG = {"gratuit": 0, "essentiel": 1, "pro": 2, "entreprise": 3}

# coût en points de chaque route qui appelle l'IA
COUTS_IA = {
    "/verifier": 1, "/legende": 1, "/traduire": 1, "/chat_editeur": 1, "/transcrire": 1, "/extraire": 1,
    "/proposer": 2, "/adapter": 2, "/inspirer": 2, "/video/proposer": 2,
    "/ia_image": 3,
    "/creer_modele": 5,
    "/sous_titres": 1,
    # agent contenu (agent.py) : programme de la semaine, puis chaque contenu avec ses textes de publication
    "/agent/programme": 2, "/agent/texte": 1, "/agent/affiche": 3, "/agent/video": 3, "/agent/corriger": 1, "/agent/suite": 3,
    "/montage/assistant": 2, "/montage/sous_titres_ia": 1, "/montage/voix_synthese": 1,
    # serveur renforcé : 1 point par tranche de 90 s de son, 1 par voix nettoyée (2 min), 2 par passage stabilisé (60 s)
    "/montage/mots": 1, "/montage/debruiter": 1, "/montage/stabiliser": 2,
}
# traitements faits par notre propre serveur : sans appel payant, donc hors du plafond quotidien
IA_LOCALE = {"/montage/mots", "/montage/debruiter", "/montage/stabiliser"}
# exports payés en points hors IA (montage sans la mention « Fait avec Affiche+ »)
COUTS_EXPORT = {"/montage/sans_mention": 20}
# fonctions réservées à une formule
FORMULE_REQUISE = {"/decliner": "essentiel", "/animer": "pro", "/imprimeur": "pro"}
NOMS_FONCTIONS = {"/decliner": "Les autres formats", "/animer": "La vidéo de statut", "/imprimeur": "Le PDF pour l'imprimeur"}

MODELES_GRATUITS = set(filter(None, os.environ.get("MODELES_GRATUITS", ",".join([
    "anniv_rouge", "cadre_minimal", "citation_paysage", "colonne_produit", "equipe", "fete", "livraison_statut",
    "mai_outils", "page_reseau", "portrait", "promo", "question_bulle", "quiz", "slogan", "voeux"])).split(",")))

OPERATEURS = ["Airtel Money", "Moov Money", "Nita", "Zamani Cash", "Autre"]
NUMERO_PAIEMENT = os.environ.get("PAIEMENT_NUMERO", "")
NOM_PAIEMENT = os.environ.get("PAIEMENT_NOM", "Affiche+")


def normaliser_tel(t):
    chiffres = re.sub(r"\D", "", str(t or ""))
    if chiffres.startswith("00"):
        chiffres = chiffres[2:]
    if len(chiffres) == 8:
        chiffres = "227" + chiffres
    return chiffres if 8 <= len(chiffres) <= 15 else None


def identifiant(x):
    """Contact d'un compte : adresse e-mail en minuscules, ou numéro complet. Gardé dans la colonne « telephone »."""
    x = str(x or "").strip().lower()
    if "@" in x:
        return x if re.fullmatch(r"[^@\s<>\"'&]{1,64}@[^@\s<>\"'&]{1,190}\.[^@\s<>\"'&]{2,}", x) else None
    return normaliser_tel(x)


# numéro COMPLET (indicatif compris) : comparer les 8 derniers chiffres laissait passer un numéro d'un autre pays
ADMINS = set(filter(None, map(identifiant, os.environ.get("ADMIN_TELEPHONES", "").split(","))))
ADMIN_CLE = os.environ.get("ADMIN_CLE", "").strip()  # absente : administration fermée

# ---------------------------------------------------------------- phase pilote
# Aucun accès public : seuls les comptes validés par l'administrateur (et les comptes déjà inscrits) utilisent le site.
# Fermé par défaut. PILOTE=0 rouvre le site à tous.
PILOTE = os.environ.get("PILOTE", "").strip() != "0"
# Montage vidéo et motion design en pause : réservés à l'administrateur. VIDEO_OUVERTE=1 les rouvre.
VIDEO_OUVERTE = os.environ.get("VIDEO_OUVERTE", "").strip() == "1"
MESSAGE_PILOTE = "Phase pilote : accès sur invitation."
# ouverts sans compte validé : la page (avec le contact), la connexion, les catalogues ; /admin et /mcp ont leur propre contrôle
CHEMINS_LIBRES = {"/", "/sw.js", "/sante", "/favicon.ico", "/modeles", "/capacites", "/partage", "/admin", "/mcp",
                  "/compte", "/compte/tarifs", "/compte/inscription", "/compte/connexion", "/compte/supprimer", "/copie"}
PREFIXES_LIBRES = ("/static/", "/admin/", "/mcp/", "/compte/code/")
CHEMINS_VIDEO = {"/videos", "/animer", "/sous_titres", "/agent/video", "/agent/suite"}
PREFIXES_VIDEO = ("/video/", "/montage/")


# ---------------------------------------------------------------- base de données
URL_BASE = os.environ.get("DATABASE_URL", "")
EST_PG = URL_BASE.startswith(("postgres://", "postgresql://"))
_verrou = threading.Lock()
_sqlite = None


def _connexion():
    global _sqlite
    if EST_PG:
        import psycopg
        return psycopg.connect(URL_BASE, autocommit=False)
    if _sqlite is None:
        dossier = os.environ.get("DONNEES_DIR", os.path.join(os.path.dirname(__file__), "donnees"))
        os.makedirs(dossier, exist_ok=True)
        _sqlite = sqlite3.connect(os.path.join(dossier, "affiche.db"), check_same_thread=False)
    return _sqlite


def requete(sql, params=(), un=False, tous=False):
    """Exécute une requête ('?' comme marqueur, converti pour PostgreSQL) dans sa propre transaction."""
    if EST_PG:
        sql = sql.replace("?", "%s")
    with _verrou:
        cx = _connexion()
        try:
            cur = cx.cursor()
            cur.execute(sql, params)
            res = cur.fetchone() if un else cur.fetchall() if tous else cur.rowcount
            cx.commit()
            return res
        except Exception:
            cx.rollback()
            raise
        finally:
            if EST_PG:
                cx.close()


def requetes_ensemble(lot):
    """Plusieurs écritures dans UNE transaction : tout passe, ou rien."""
    with _verrou:
        cx = _connexion()
        try:
            cur = cx.cursor()
            for sql, params in lot:
                cur.execute(sql.replace("?", "%s") if EST_PG else sql, params)
            cx.commit()
        except Exception:
            cx.rollback()
            raise
        finally:
            if EST_PG:
                cx.close()


def normaliser_ref(ref):
    """« ci2512 11.1532.a12345 » et « CI251211.1532.A12345 » sont la même référence de paiement."""
    return re.sub(r"[^A-Z0-9]", "", unicodedata.normalize("NFKC", str(ref or "")).upper())


def _unicite_paiements():
    """Référence unique, sans casser une base existante : un doublon déjà enregistré reste, hors de l'index."""
    try:
        requete("SELECT ref_norm FROM paiements LIMIT 1", un=True)
    except Exception:
        requete("ALTER TABLE paiements ADD COLUMN ref_norm TEXT")
    for pid, ref, statut in requete("SELECT id, reference, statut FROM paiements WHERE ref_norm IS NULL AND reference <> '' ORDER BY id", tous=True):
        norme = normaliser_ref(ref)
        if norme and (statut == "refuse" or not requete("SELECT 1 FROM paiements WHERE ref_norm = ? AND statut <> 'refuse'", (norme,), un=True)):
            requete("UPDATE paiements SET ref_norm = ? WHERE id = ?", (norme, pid))
    try:
        requete("CREATE UNIQUE INDEX IF NOT EXISTS paiements_ref ON paiements (ref_norm) WHERE statut <> 'refuse'")
    except Exception as e:  # le contrôle de /compte/achat reste actif
        print(f"[comptes] index des références impossible : {e}", flush=True)


def _creer_tables():
    auto = "SERIAL PRIMARY KEY" if EST_PG else "INTEGER PRIMARY KEY AUTOINCREMENT"
    for sql in (
        f"""CREATE TABLE IF NOT EXISTS comptes (id {auto}, telephone TEXT UNIQUE NOT NULL, pin TEXT NOT NULL, nom TEXT,
            points INTEGER NOT NULL DEFAULT 0, formule TEXT NOT NULL DEFAULT 'gratuit', expire BIGINT,
            mois TEXT, gratuites INTEGER NOT NULL DEFAULT 0, echecs INTEGER NOT NULL DEFAULT 0, bloque BIGINT, cree BIGINT)""",
        f"""CREATE TABLE IF NOT EXISTS mouvements (id {auto}, compte INTEGER NOT NULL, quand BIGINT NOT NULL, points INTEGER NOT NULL,
            motif TEXT, ref TEXT)""",
        f"""CREATE TABLE IF NOT EXISTS paiements (id {auto}, compte INTEGER NOT NULL, quand BIGINT NOT NULL, pack TEXT NOT NULL,
            montant INTEGER NOT NULL, operateur TEXT, reference TEXT, statut TEXT NOT NULL DEFAULT 'attente', traite BIGINT, par TEXT)""",
        f"""CREATE TABLE IF NOT EXISTS gratuits_appareil (appareil TEXT NOT NULL, mois TEXT NOT NULL, nombre INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (appareil, mois))""",
        "CREATE INDEX IF NOT EXISTS mvt_compte ON mouvements (compte, quand)",
        "CREATE TABLE IF NOT EXISTS ia_jour (jour TEXT PRIMARY KEY, nombre INTEGER NOT NULL DEFAULT 0)",
        f"""CREATE TABLE IF NOT EXISTS projets (compte INTEGER NOT NULL, id TEXT NOT NULL, titre TEXT, modele TEXT, quand BIGINT NOT NULL,
            taille INTEGER NOT NULL, contenu {'BYTEA' if EST_PG else 'BLOB'} NOT NULL, PRIMARY KEY (compte, id))""",
    ):
        requete(sql)
    _unicite_paiements()
    # comptes inscrits avant la phase pilote : la valeur par défaut (1) leur garde l'accès
    try:
        requete("SELECT valide FROM comptes LIMIT 1", un=True)
    except Exception:
        requete("ALTER TABLE comptes ADD COLUMN valide INTEGER NOT NULL DEFAULT 1")
    # part du solde venue des packs, seule à expirer (sans date pour les comptes d'avant : leurs points restent)
    try:
        requete("SELECT points_pack, points_expire FROM comptes LIMIT 1", un=True)
    except Exception:
        requete("ALTER TABLE comptes ADD COLUMN points_pack INTEGER NOT NULL DEFAULT 0")
        requete("ALTER TABLE comptes ADD COLUMN points_expire BIGINT")


try:
    # sans base durable, les comptes restent coupés (sauf essai local) : on ne vend pas des points qui disparaîtraient
    if not EST_PG and not os.environ.get("COMPTES_LOCAL"):
        raise RuntimeError("DATABASE_URL absente : comptes et points désactivés, le site reste gratuit")
    _creer_tables()
    BASE_OK = True
except Exception as e:  # le site reste utilisable sans comptes
    print(f"[comptes] base indisponible : {e}", flush=True)
    BASE_OK = False

# ---------------------------------------------------------------- IA : réservée aux comptes, plafonnée par jour
# Sans base, l'IA est fermée aux visiteurs (elle est payante et rien ne les limite). IA_SANS_COMPTE=1 la rouvre.
IA_SANS_COMPTE = os.environ.get("IA_SANS_COMPTE", "").strip() == "1"
IA_TOTAL_PAR_JOUR = int(os.environ.get("IA_TOTAL_PAR_JOUR", "300"))  # appels payants, tous visiteurs confondus
_ia_memoire = {}
_verrou_ia = threading.Lock()


class PlafondIA(Exception):
    """Plafond quotidien d'appels à l'IA atteint."""


def ia_ouverte():
    return BASE_OK or IA_SANS_COMPTE


def _connecteur():
    """Appel venu du connecteur du propriétaire (jeton vérifié) : il a déjà son propre plafond (MCP_IA_PAR_JOUR)."""
    return has_request_context() and request.path == "/mcp"


def ia_du_jour():
    jour = time.strftime("%Y-%m-%d")
    if BASE_OK:
        try:
            r = requete("SELECT nombre FROM ia_jour WHERE jour = ?", (jour,), un=True)
            return r[0] if r else 0
        except Exception:
            pass
    return _ia_memoire.get(jour, 0)


def compter_ia():
    """À appeler juste avant chaque appel payant. Lève PlafondIA si le plafond du jour est atteint."""
    if _connecteur():
        return
    jour = time.strftime("%Y-%m-%d")
    if BASE_OK:
        try:
            requete("INSERT INTO ia_jour (jour, nombre) VALUES (?, 0) ON CONFLICT (jour) DO NOTHING", (jour,))
            if requete("UPDATE ia_jour SET nombre = nombre + 1 WHERE jour = ? AND nombre < ?", (jour, IA_TOTAL_PAR_JOUR)) != 1:
                raise PlafondIA("plafond IA du jour atteint")
            return
        except PlafondIA:
            raise
        except Exception as e:
            print(f"[comptes] compteur IA en mémoire : {e}", flush=True)
    with _verrou_ia:
        n = _ia_memoire.get(jour, 0)
        if n >= IA_TOTAL_PAR_JOUR:
            raise PlafondIA("plafond IA du jour atteint")
        _ia_memoire.clear()
        _ia_memoire[jour] = n + 1


# ---------------------------------------------------------------- jetons de connexion
SECRET = (os.environ.get("SECRET_KEY") or secrets.token_hex(32)).encode()
DUREE_JETON = 180 * 24 * 3600


def _signer(texte):
    return base64.urlsafe_b64encode(hmac.new(SECRET, texte.encode(), hashlib.sha256).digest()[:18]).decode()


def creer_jeton(uid):
    corps = f"{uid}.{int(time.time()) + DUREE_JETON}"
    return f"{corps}.{_signer(corps)}"


def lire_jeton(jeton):
    try:
        uid, exp, sig = (jeton or "").split(".")
        if hmac.compare_digest(sig, _signer(f"{uid}.{exp}")) and int(exp) > time.time():
            return int(uid)
    except ValueError:
        pass
    return None


# ---------------------------------------------------------------- comptes
CHAMPS = "id, telephone, nom, points, formule, expire, mois, gratuites, valide, points_pack, points_expire"


def _ligne(r):
    return dict(zip(CHAMPS.split(", "), r)) if r else None


def charger(uid):
    c = _ligne(requete(f"SELECT {CHAMPS} FROM comptes WHERE id = ?", (uid,), un=True))
    if not c:
        return None
    maintenant = int(time.time())
    # packs expirés : seuls les points de pack non utilisés partent ; les points offerts ou ajoutés à la main restent
    if c["points_expire"] and c["points_expire"] < maintenant:
        reste = min(c["points_pack"], c["points"])
        if requete("UPDATE comptes SET points = points - ?, points_pack = 0, points_expire = NULL WHERE id = ? AND points >= ? AND points_expire = ?",
                   (reste, uid, reste, c["points_expire"])) == 1 and reste:
            noter(uid, -reste, "Points expirés")
        return charger(uid)
    # formule terminée : celle d'un autre pack encore valable prend la suite, sinon retour au gratuit
    if c["expire"] and c["expire"] < maintenant:
        appliquer_formule(uid)
        return charger(uid)
    return c


def appliquer_formule(uid):
    """Formule la plus haute parmi les packs payés encore valables, jusqu'à la fin de CE pack (un petit pack ne prolonge pas une formule plus haute)."""
    duree = VALIDITE_JOURS * 86400
    packs = requete("SELECT pack, traite FROM paiements WHERE compte = ? AND statut = 'valide' AND traite > ?", (uid, int(time.time()) - duree), tous=True)
    pack, traite = max(packs, key=lambda x: (RANG.get(x[0], 0), x[1]), default=("gratuit", None))
    requete("UPDATE comptes SET formule = ?, expire = ? WHERE id = ?", (pack, traite and traite + duree, uid))


def compte_courant():
    if "compte" not in g:
        uid = lire_jeton((request.headers.get("Authorization") or "").removeprefix("Bearer ").strip()) if BASE_OK else None
        g.compte = charger(uid) if uid else None
    return g.compte


def est_admin(c):
    return bool(c) and c["telephone"] in ADMINS


def acces_permis(c):
    return not PILOTE or bool(c) and (c["valide"] == 1 or est_admin(c))


def video_permise(c):
    return VIDEO_OUVERTE or est_admin(c)


# images IA : plafond par compte et par mois, pour maîtriser le coût (l'administrateur n'est pas limité)
IA_IMAGES_PAR_COMPTE = int(os.environ.get("IA_IMAGES_PAR_COMPTE", "10"))


def images_ia_du_mois(uid):
    """Images réussies ce mois-ci, d'après l'historique des débits (il survit aux redémarrages)."""
    debut = int(time.mktime(time.strptime(mois_courant() + "-01", "%Y-%m-%d")))
    return requete("SELECT COUNT(*) FROM mouvements WHERE compte = ? AND motif = 'IA : ia_image' AND quand >= ?", (uid, debut), un=True)[0]


def noter(uid, points, motif, ref=None):
    requete("INSERT INTO mouvements (compte, quand, points, motif, ref) VALUES (?, ?, ?, ?, ?)", (uid, int(time.time()), points, motif, ref))


def debiter(uid, points, motif, ref=None):
    """Retire des points s'il y en a assez (une seule requête : pas de double dépense)."""
    if points <= 0:
        return True
    # les points de pack, qui expirent, sont utilisés en premier
    ok = requete("UPDATE comptes SET points = points - ?, points_pack = CASE WHEN points_pack > ? THEN points_pack - ? ELSE 0 END WHERE id = ? AND points >= ?",
                 (points, points, points, uid, points)) == 1
    if ok:
        noter(uid, -points, motif, ref)
    return ok


def crediter(uid, points, motif, ref=None):
    if requete("UPDATE comptes SET points = points + ? WHERE id = ?", (points, uid)) == 1:  # compte supprimé entre-temps : rien
        noter(uid, points, motif, ref)


def mois_courant():
    return time.strftime("%Y-%m")


def gratuites_restantes(c, appareil):
    """Affiches gratuites du mois : comptées par compte s'il y en a un, sinon par appareil."""
    if c:
        return max(0, GRATUITES_PAR_MOIS - (c["gratuites"] if c["mois"] == mois_courant() else 0))
    if not appareil or not BASE_OK:
        return 0
    r = requete("SELECT nombre FROM gratuits_appareil WHERE appareil = ? AND mois = ?", (appareil, mois_courant()), un=True)
    return max(0, GRATUITES_PAR_MOIS - (r[0] if r else 0))


def utiliser_gratuite(c, appareil):
    if c:
        m = mois_courant()
        requete("UPDATE comptes SET gratuites = CASE WHEN mois = ? THEN gratuites + 1 ELSE 1 END, mois = ? WHERE id = ?", (m, m, c["id"]))
        noter(c["id"], 0, "Affiche gratuite du mois")
    else:
        if EST_PG:
            requete("INSERT INTO gratuits_appareil (appareil, mois, nombre) VALUES (?, ?, 1) ON CONFLICT (appareil, mois) DO UPDATE SET nombre = gratuits_appareil.nombre + 1",
                    (appareil, mois_courant()))
        else:
            requete("INSERT INTO gratuits_appareil (appareil, mois, nombre) VALUES (?, ?, 1) ON CONFLICT (appareil, mois) DO UPDATE SET nombre = nombre + 1",
                    (appareil, mois_courant()))


def ref_affiche(modele, affiche_id):
    """Référence de débit d'une affiche, liée à son modèle : un identifiant repris avec un autre modèle se paie de nouveau.
    Modèle créé par le client : liée aussi à son gabarit, que le téléphone pourrait remplacer sous le même nom."""
    if not affiche_id:
        return None
    cle = modele["id"]
    if modele.get("perso"):
        cle += "-" + hashlib.sha256(str(modele.get("gabarit")).encode()).hexdigest()[:12]
    return f"affiche:{cle}:{affiche_id}"


def motif_affiche(modele):
    return "Affiche « " + modele["nom"] + " »"


def deja_payee(uid, affiche_id, modele):
    """Même affiche retéléchargée (après une correction) dans les 24 h : pas de nouveau débit.
    Un débit remboursé (création ratée) ne compte pas comme payé."""
    if not affiche_id:
        return False
    # l'ancienne référence (sans le modèle) reste acceptée pour ce modèle : affiches payées juste avant la mise à jour
    r = requete("""SELECT COALESCE(SUM(points), 0) FROM mouvements WHERE compte = ? AND quand > ?
                   AND (ref = ? OR (ref = ? AND motif = ?))""",
                (uid, int(time.time()) - DUREE_RETELECHARGEMENT, ref_affiche(modele, affiche_id), "affiche:" + affiche_id, motif_affiche(modele)), un=True)
    return r[0] < 0


def resume(c):
    if not c:
        return None
    return {"telephone": c["telephone"], "nom": c["nom"], "points": c["points"], "affiches": c["points"] // POINTS_AFFICHE,
            "formule": c["formule"], "formule_nom": PACKS.get(c["formule"], {}).get("nom", "Gratuit"), "expire": c["expire"],
            "gratuites": gratuites_restantes(c, None), "acces": acces_permis(c), "video": video_permise(c), "admin": est_admin(c) and bool(ADMIN_CLE), "agent": _agent_permis(c)}


def erreur(code, message, statut):
    return jsonify({"ok": False, "code": code, "error": message}), statut


# ---------------------------------------------------------------- contrôle des routes payantes
def controler():
    """Appelé avant chaque requête : IA et fonctions réservées. Retourne une réponse d'erreur, ou None."""
    chemin = request.path
    libre = chemin in CHEMINS_LIBRES or chemin.startswith(PREFIXES_LIBRES)
    video = chemin in CHEMINS_VIDEO or chemin.startswith(PREFIXES_VIDEO)
    if PILOTE and not libre and not acces_permis(compte_courant()) or video and not video_permise(compte_courant()):
        return erreur("pilote", MESSAGE_PILOTE, 403)
    if chemin in COUTS_IA and request.method == "POST":
        if not ia_ouverte():
            return erreur("base", "Les comptes ne sont pas encore activés.", 503)
        if ia_du_jour() >= IA_TOTAL_PAR_JOUR and chemin not in IA_LOCALE:
            return erreur("limite", "Limite atteinte pour aujourd'hui. Réessayez demain.", 429)
        if not BASE_OK:
            return None  # IA_SANS_COMPTE=1 : seules les limites par appareil et le plafond du jour s'appliquent
        c = compte_courant()
        cout = COUTS_IA[chemin]
        if not c:
            return erreur("connexion", "Connectez-vous pour utiliser l'IA : 10 points vous sont offerts à l'inscription.", 401)
        if c["points"] < cout:
            return erreur("points", f"Il vous faut {cout} point{'s' if cout > 1 else ''} pour cette action ; votre solde est de {c['points']}.", 402)
        g.a_debiter = (cout, "IA : " + chemin.strip("/"))
    elif chemin in COUTS_EXPORT and request.method == "POST":
        if not BASE_OK:
            return None
        c = compte_courant()
        cout = COUTS_EXPORT[chemin]
        if not c:
            return erreur("connexion", "Connectez-vous pour exporter sans la mention : 10 points vous sont offerts à l'inscription.", 401)
        if c["points"] < cout:
            return erreur("points", f"Il vous faut {cout} points pour exporter sans la mention ; votre solde est de {c['points']}.", 402)
        g.a_debiter = (cout, "Montage sans mention")
    elif chemin in FORMULE_REQUISE and request.method == "POST" and BASE_OK:
        c = compte_courant()
        besoin = FORMULE_REQUISE[chemin]
        if not (chemin in CHEMINS_VIDEO and est_admin(c)) and (not c or RANG.get(c["formule"], 0) < RANG[besoin]):
            return erreur("formule", f"{NOMS_FONCTIONS[chemin]} est inclus à partir du pack {PACKS[besoin]['nom']}.", 402)
    return None


def apres(reponse):
    """Débite l'IA seulement si l'appel a réussi."""
    a = g.pop("a_debiter", None)
    if a and reponse.status_code == 200:
        try:
            ok = True
            if reponse.is_json:
                ok = (reponse.get_json(silent=True) or {}).get("ok", True) is not False
            if ok:
                debiter(g.compte["id"], a[0], a[1])
        except Exception:
            pass
    return reponse


# ---------------------------------------------------------------- routes client
def _packs_affiches():
    """Vidéos en pause : on ne les annonce pas dans les formules."""
    return {k: {**p, "inclus": [t for t in p["inclus"] if VIDEO_OUVERTE or "Vidéo" not in t]} for k, p in PACKS.items()}


@bp.route("/compte/tarifs")
def tarifs():
    import verification
    return jsonify({"ok": True, "prix_point": PRIX_POINT, "points_affiche": POINTS_AFFICHE, "gratuites_par_mois": GRATUITES_PAR_MOIS,
                    "bonus": BONUS_INSCRIPTION, "validite_jours": VALIDITE_JOURS, "packs": _packs_affiches(), "couts_ia": COUTS_IA,
                    "formules": FORMULE_REQUISE, "gratuits": sorted(MODELES_GRATUITS), "operateurs": OPERATEURS,
                    "numero": NUMERO_PAIEMENT, "nom_paiement": NOM_PAIEMENT, "actif": BASE_OK, "base_durable": EST_PG,
                    "verif": {"email": bool(verification.canal("@")), "whatsapp": bool(verification.canal("0"))}})


@bp.route("/compte/inscription", methods=["POST"])
def inscription():
    if not BASE_OK:
        return erreur("base", "Les comptes ne sont pas encore activés.", 503)
    d = request.get_json(silent=True) or {}
    tel, pin, nom = identifiant(d.get("telephone")), str(d.get("pin", "")), str(d.get("nom", "")).strip()[:60]
    import verification
    if not tel or "@" in tel and not verification.canal(tel):  # une adresse e-mail n'est acceptée que si elle peut être prouvée
        return erreur("saisie", "Numéro de téléphone ou adresse e-mail incorrect." if verification.canal("@") else "Numéro de téléphone incorrect.", 400)
    if not re.fullmatch(r"\d{4,6}", pin):
        return erreur("saisie", "Le code secret doit avoir 4 à 6 chiffres.", 400)
    if requete("SELECT 1 FROM comptes WHERE telephone = ?", (tel,), un=True):
        return erreur("existe", "Ce contact a déjà un compte : connectez-vous." if "@" in tel else "Ce numéro a déjà un compte : connectez-vous.", 409)
    if verification.canal(tel):
        return verification.demander("inscription", tel, pin, nom)
    uid = ouvrir_compte(tel, generate_password_hash(pin), nom)
    if not uid:
        return erreur("existe", "Ce numéro a déjà un compte : connectez-vous.", 409)
    return jsonify({"ok": True, "jeton": creer_jeton(uid), "compte": resume(charger(uid))})


def ouvrir_compte(contact, empreinte, nom):
    """Crée le compte et ses points offerts. None si le contact vient d'être pris."""
    valide = 0 if PILOTE and contact not in ADMINS else 1  # pendant le pilote : en attente de l'administrateur
    if requete("INSERT INTO comptes (telephone, pin, nom, points, cree, valide) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (telephone) DO NOTHING",
               (contact, empreinte, nom, BONUS_INSCRIPTION, int(time.time()), valide)) != 1:
        return None
    uid = requete("SELECT id FROM comptes WHERE telephone = ?", (contact,), un=True)[0]
    noter(uid, BONUS_INSCRIPTION, "Points offerts à l'inscription")
    return uid


def _refus_code(r, pin):
    """Vérifie le code secret (5 essais, puis 15 minutes de blocage). Renvoie l'erreur, ou None si le code est bon."""
    uid, empreinte, echecs, bloque = r
    if bloque and bloque > time.time():
        return erreur("bloque", f"Trop d'essais. Réessayez dans {int((bloque - time.time()) // 60) + 1} minutes.", 429)
    if not check_password_hash(empreinte, str(pin or "")):
        echecs += 1
        requete("UPDATE comptes SET echecs = ?, bloque = ? WHERE id = ?", (0 if echecs >= 5 else echecs, int(time.time()) + 900 if echecs >= 5 else None, uid))
        return erreur("pin", "Code secret incorrect." + (" Compte bloqué 15 minutes." if echecs >= 5 else f" {5 - echecs} essai(s) restant(s)."), 401)
    requete("UPDATE comptes SET echecs = 0, bloque = NULL WHERE id = ?", (uid,))
    return None


def _agent_permis(c):
    import sys
    return "agent" in sys.modules and sys.modules["agent"].permis(c)


def _tables_agent(uid):
    """Règles et contenus de l'agent (tables créées par agent.py, si le module est chargé)."""
    import sys
    return [(f"DELETE FROM {t} WHERE compte = ?", (uid,)) for t in ("agent_regles", "agent_contenus")] if "agent" in sys.modules else []


@bp.route("/compte/supprimer", methods=["POST"])
def supprimer_compte():
    """Efface réellement le compte sur le serveur, après vérification du code secret : profil, affiches et photos gardées en ligne,
    « Mes infos » (logo), historique des points. Les paiements restent (comptabilité, référence non réutilisable), sans lien avec la personne."""
    if not BASE_OK:
        return erreur("base", "Les comptes ne sont pas encore activés.", 503)
    c = compte_courant()
    if not c:
        return erreur("connexion", "Connectez-vous d'abord.", 401)
    uid = c["id"]
    r = requete("SELECT id, pin, echecs, bloque FROM comptes WHERE id = ?", (uid,), un=True)
    refus = _refus_code(r, (request.get_json(silent=True) or {}).get("pin"))
    if refus:
        return refus
    if requete("SELECT 1 FROM paiements WHERE compte = ? AND statut = 'attente'", (uid,), un=True):
        # argent envoyé mais pas encore crédité : l'administrateur doit pouvoir retrouver le client
        return erreur("attente", "Paiement en cours de vérification.", 409)
    lot = [("DELETE FROM projets WHERE compte = ?", (uid,)),
           *_tables_agent(uid),
           ("DELETE FROM mouvements WHERE compte = ?", (uid,)),
           ("UPDATE paiements SET compte = 0, par = NULL WHERE compte = ?", (uid,)),
           ("DELETE FROM verifs WHERE contact = ?", (c["telephone"],)),
           ("DELETE FROM comptes WHERE id = ?", (uid,))]
    try:
        requete("SELECT 1 FROM videos_travaux LIMIT 1", un=True)
        lot.insert(0, ("DELETE FROM videos_travaux WHERE compte = ?", (uid,)))
    except Exception:
        pass  # table créée par videos.py
    requetes_ensemble(lot)
    g.compte = None
    return jsonify({"ok": True})


@bp.route("/compte/connexion", methods=["POST"])
def connexion():
    if not BASE_OK:
        return erreur("base", "Les comptes ne sont pas encore activés.", 503)
    d = request.get_json(silent=True) or {}
    tel = identifiant(d.get("telephone"))
    r = requete("SELECT id, pin, echecs, bloque FROM comptes WHERE telephone = ?", (tel or "",), un=True)
    if not r:
        return erreur("inconnu", "Aucun compte avec ce contact : créez-en un." if "@" in (tel or "") else "Aucun compte avec ce numéro : créez-en un.", 404)
    uid = r[0]
    refus = _refus_code(r, d.get("pin"))
    if refus:
        return refus
    return jsonify({"ok": True, "jeton": creer_jeton(uid), "compte": resume(charger(uid))})


@bp.route("/compte")
def mon_compte():
    c = compte_courant()
    etat = {"pilote": PILOTE, "acces": acces_permis(c), "video": video_permise(c)}
    if not c:
        return jsonify({"ok": True, "compte": None, "gratuites": gratuites_restantes(None, request.headers.get("X-Appareil", "")[:64]), **etat})
    mvts = requete("SELECT quand, points, motif FROM mouvements WHERE compte = ? ORDER BY id DESC LIMIT 30", (c["id"],), tous=True)
    pay = requete("SELECT id, quand, pack, montant, operateur, reference, statut FROM paiements WHERE compte = ? ORDER BY id DESC LIMIT 10", (c["id"],), tous=True)
    return jsonify({"ok": True, "compte": resume(c), **etat,
                    "mouvements": [{"quand": q, "points": p, "motif": m} for q, p, m in mvts],
                    "paiements": [dict(zip(["id", "quand", "pack", "montant", "operateur", "reference", "statut"], x)) for x in pay]})


@bp.route("/compte/achat", methods=["POST"])
def achat():
    c = compte_courant()
    if not c:
        return erreur("connexion", "Connectez-vous d'abord.", 401)
    d = request.get_json(silent=True) or {}
    pack, operateur, ref = d.get("pack"), d.get("operateur"), str(d.get("reference", "")).strip()[:60]
    norme = normaliser_ref(ref)
    if pack not in PACKS or operateur not in OPERATEURS or len(norme) < 4:
        return erreur("saisie", "Choisissez le pack et l'opérateur, puis entrez la référence du paiement (au moins 4 caractères).", 400)
    deja = lambda: requete("SELECT 1 FROM paiements WHERE ref_norm = ? AND statut <> 'refuse'", (norme,), un=True)
    if deja():
        return erreur("saisie", "Cette référence a déjà été envoyée.", 409)
    if (requete("SELECT COUNT(*) FROM paiements WHERE compte = ? AND statut = 'attente'", (c["id"],), un=True) or [0])[0] >= 3:
        return erreur("saisie", "Vous avez déjà 3 paiements en attente de vérification.", 429)
    try:
        requete("INSERT INTO paiements (compte, quand, pack, montant, operateur, reference, ref_norm) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (c["id"], int(time.time()), pack, PACKS[pack]["prix"], operateur, ref, norme))
    except Exception:
        if deja():  # deux envois au même instant : l'index unique a refusé le second
            return erreur("saisie", "Cette référence a déjà été envoyée.", 409)
        raise
    return jsonify({"ok": True})


# ---------------------------------------------------------------- mes affiches, gardées en ligne
MAX_PROJETS = int(os.environ.get("MAX_PROJETS", "20"))  # les plus anciens laissent leur place
MAX_PROJET_OCTETS = 6 * 1024 * 1024
KIT = "kit-de-marque"  # « Mes infos » (nom, contacts, logo, couleurs) : hors liste et hors limite


def _compte_requis():
    c = compte_courant()
    return c, None if c else erreur("compte_requis", "Connectez-vous pour garder vos affiches en ligne.", 403)


@bp.route("/projets")
def projets_liste():
    c, refus = _compte_requis()
    if refus:
        return refus
    r = requete("SELECT id, titre, modele, quand, taille FROM projets WHERE compte = ? AND id <> ? ORDER BY quand DESC", (c["id"], KIT), tous=True)
    return jsonify({"ok": True, "max": MAX_PROJETS, "projets": [dict(zip(["id", "titre", "modele", "quand", "taille"], x)) for x in r]})


@bp.route("/projets/<pid>", methods=["GET", "PUT", "DELETE"])
def projet(pid):
    c, refus = _compte_requis()
    if refus:
        return refus
    if not re.fullmatch(r"[A-Za-z0-9-]{8,40}", pid):
        return erreur("saisie", "Affiche inconnue.", 400)
    if request.method == "DELETE":
        requete("DELETE FROM projets WHERE compte = ? AND id = ?", (c["id"], pid))
        return jsonify({"ok": True})
    if request.method == "GET":
        r = requete("SELECT contenu FROM projets WHERE compte = ? AND id = ?", (c["id"], pid), un=True)
        if not r:
            return erreur("inconnu", "Cette affiche n'est plus en ligne.", 404)
        return Response(bytes(r[0]), mimetype="application/zip", headers={"Cache-Control": "no-store"})
    if (request.content_length or 0) > MAX_PROJET_OCTETS:
        return erreur("taille", "Affiche trop lourde pour être gardée en ligne.", 413)
    contenu = request.get_data()
    try:
        quand = int(request.args.get("quand", ""))
    except ValueError:
        return erreur("saisie", "Date manquante.", 400)
    if contenu[:2] != b"PK" or len(contenu) > MAX_PROJET_OCTETS:
        return erreur("saisie", "Contenu illisible.", 400)
    quand = min(quand, int(time.time() * 1000) + 60000)  # horloge du téléphone en avance
    # la version la plus récente gagne, quel que soit l'appareil
    n = requete("""INSERT INTO projets (compte, id, titre, modele, quand, taille, contenu) VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT (compte, id) DO UPDATE SET titre = excluded.titre, modele = excluded.modele, quand = excluded.quand,
                   taille = excluded.taille, contenu = excluded.contenu WHERE projets.quand <= excluded.quand""",
                (c["id"], pid, request.args.get("titre", "")[:80], request.args.get("modele", "")[:80], quand, len(contenu), contenu))
    requete("""DELETE FROM projets WHERE compte = ? AND id <> ? AND id NOT IN
               (SELECT id FROM projets WHERE compte = ? AND id <> ? ORDER BY quand DESC LIMIT ?)""", (c["id"], KIT, c["id"], KIT, MAX_PROJETS))
    return jsonify({"ok": True, "garde": bool(n)})


# ---------------------------------------------------------------- administration
def _cle_admin(qui):
    """Contrôle la clé ADMIN_CLE (en-tête X-Admin-Cle). Renvoie None si elle est bonne, sinon l'erreur."""
    refus = erreur("cle_admin", "Réservé à l'administrateur.", 403)
    if not ADMIN_CLE:
        return erreur("admin", "Réservé à l'administrateur.", 403)
    donnee = request.headers.get("X-Admin-Cle", "").strip()
    if not donnee:
        return refus
    if securite.trop(("admin", qui), 8, 900, noter=False):
        return erreur("bloque", "Trop d'essais. Réessayez dans 15 minutes.", 429)
    if hmac.compare_digest(donnee.encode("utf-8", "replace"), ADMIN_CLE.encode()):
        return None
    securite.trop(("admin", qui), 8, 900)
    return refus


def refus_admin():
    """None si la demande vient de l'administrateur : compte au numéro de ADMIN_TELEPHONES ET clé ADMIN_CLE."""
    c = compte_courant()
    if not est_admin(c):
        return erreur("admin", "Réservé à l'administrateur.", 403)
    return _cle_admin(c["id"])


def refus_diagnostic():
    """Diagnostic du serveur : comme l'administration ; sans base (aucun compte possible), la clé seule suffit."""
    return refus_admin() if BASE_OK else _cle_admin(adresse(request))


@bp.route("/admin")
def page_admin():
    return render_template("admin.html")


@bp.route("/admin/donnees")
def admin_donnees():
    refus = refus_admin()
    if refus:
        return refus
    attente = requete("""SELECT p.id, p.quand, p.pack, p.montant, p.operateur, p.reference, c.telephone, c.nom
                         FROM paiements p JOIN comptes c ON c.id = p.compte WHERE p.statut = 'attente' ORDER BY p.id""", tous=True)
    recents = requete("""SELECT p.id, p.quand, p.pack, p.montant, p.operateur, p.reference, c.telephone, c.nom, p.statut
                         FROM paiements p JOIN comptes c ON c.id = p.compte WHERE p.statut <> 'attente' ORDER BY p.traite DESC LIMIT 30""", tous=True)
    debut_mois = int(time.mktime(time.strptime(mois_courant() + "-01", "%Y-%m-%d")))
    ca = requete("SELECT COALESCE(SUM(montant), 0) FROM paiements WHERE statut = 'valide' AND traite >= ?", (debut_mois,), un=True)[0]
    nb = requete("SELECT COUNT(*) FROM comptes", un=True)[0]
    cles = ["id", "quand", "pack", "montant", "operateur", "reference", "telephone", "nom"]
    liste = lambda v: [dict(zip(["id", "telephone", "nom", "cree"], x)) for x in
                       requete("SELECT id, telephone, nom, cree FROM comptes WHERE valide = ? ORDER BY id DESC LIMIT 200", (v,), tous=True) if x[1] not in ADMINS]
    return jsonify({"ok": True, "demandes": liste(0), "autorises": liste(1), "fermes": liste(-1),
                    "attente": [dict(zip(cles, x)) for x in attente], "recents": [dict(zip(cles + ["statut"], x)) for x in recents],
                    "chiffre_mois": ca, "comptes": nb, "base_durable": EST_PG, "packs": PACKS})


@bp.route("/admin/acces", methods=["POST"])
def admin_acces():
    """Invitation : « valider » ouvre l'accès à un compte ; « refuser » et « retirer » le ferment. Le compte est désigné par son contact."""
    refus = refus_admin()
    if refus:
        return refus
    d = request.get_json(silent=True) or {}
    tel, action = identifiant(d.get("telephone")), d.get("action")
    if action not in ("valider", "refuser", "retirer") or requete("UPDATE comptes SET valide = ? WHERE telephone = ?",
                                                      (1 if action == "valider" else -1, tel or "")) != 1:
        return erreur("saisie", MESSAGE_PILOTE, 400)
    return jsonify({"ok": True})


@bp.route("/admin/paiement/<int:pid>", methods=["POST"])
def admin_paiement(pid):
    refus = refus_admin()
    if refus:
        return refus
    a = compte_courant()
    action = (request.get_json(silent=True) or {}).get("action")
    r = requete("SELECT compte, pack, statut, reference FROM paiements WHERE id = ?", (pid,), un=True)
    if not r or r[2] != "attente" or action not in ("valider", "refuser"):
        return erreur("saisie", "Paiement introuvable ou déjà traité.", 400)
    uid, pack, _, ref = r
    # le statut change d'abord : deux clics rapides ne créditent pas deux fois
    if requete("UPDATE paiements SET statut = ?, traite = ?, par = ? WHERE id = ? AND statut = 'attente'",
               ("valide" if action == "valider" else "refuse", int(time.time()), a["telephone"], pid)) != 1:
        return erreur("saisie", "Déjà traité.", 409)
    if action == "valider":
        p = PACKS[pack]
        charger(uid)  # fait partir d'abord ce qui a déjà expiré
        appliquer_formule(uid)
        # racheter un pack prolonge aussi les points de pack restants
        requete("UPDATE comptes SET points_pack = points_pack + ?, points_expire = ? WHERE id = ?", (p["points"], int(time.time()) + VALIDITE_JOURS * 86400, uid))
        crediter(uid, p["points"], f"Pack {p['nom']} ({p['prix']} F)", "paiement:" + ref)
    return jsonify({"ok": True})


@bp.route("/admin/crediter", methods=["POST"])
def admin_crediter():
    refus = refus_admin()
    if refus:
        return refus
    d = request.get_json(silent=True) or {}
    tel = identifiant(d.get("telephone"))
    try:
        pts = int(d.get("points"))
    except (TypeError, ValueError):
        pts = 0
    r = requete("SELECT id FROM comptes WHERE telephone = ?", (tel or "",), un=True)
    if not r or not pts or abs(pts) > 5000:
        return erreur("saisie", "Compte introuvable ou nombre de points incorrect.", 400)
    motif = str(d.get("motif") or "Ajustement").strip()[:80]
    if pts > 0:
        crediter(r[0], pts, motif + " (administrateur)")
    elif not debiter(r[0], -pts, motif + " (administrateur)"):
        return erreur("saisie", "Solde insuffisant pour retirer ces points.", 400)
    return jsonify({"ok": True, "compte": resume(charger(r[0]))})
