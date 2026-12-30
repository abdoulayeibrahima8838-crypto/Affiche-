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

from flask import Blueprint, Response, g, jsonify, render_template, request
from werkzeug.security import check_password_hash, generate_password_hash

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
    "/montage/assistant": 2, "/montage/sous_titres_ia": 1, "/montage/voix_synthese": 1,
    # serveur renforcé : 1 point par tranche de 90 s de son, 1 par voix nettoyée (2 min), 2 par passage stabilisé (60 s)
    "/montage/mots": 1, "/montage/debruiter": 1, "/montage/stabiliser": 2,
}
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
ADMINS = {re.sub(r"\D", "", t)[-8:] for t in os.environ.get("ADMIN_TELEPHONES", "").split(",") if re.sub(r"\D", "", t)}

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
        f"""CREATE TABLE IF NOT EXISTS projets (compte INTEGER NOT NULL, id TEXT NOT NULL, titre TEXT, modele TEXT, quand BIGINT NOT NULL,
            taille INTEGER NOT NULL, contenu {'BYTEA' if EST_PG else 'BLOB'} NOT NULL, PRIMARY KEY (compte, id))""",
    ):
        requete(sql)


try:
    # sans base durable, les comptes restent coupés (sauf essai local) : on ne vend pas des points qui disparaîtraient
    if not EST_PG and not os.environ.get("COMPTES_LOCAL"):
        raise RuntimeError("DATABASE_URL absente : comptes et points désactivés, le site reste gratuit")
    _creer_tables()
    BASE_OK = True
except Exception as e:  # le site reste utilisable sans comptes
    print(f"[comptes] base indisponible : {e}", flush=True)
    BASE_OK = False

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
CHAMPS = "id, telephone, nom, points, formule, expire, mois, gratuites"


def normaliser_tel(t):
    chiffres = re.sub(r"\D", "", t or "")
    if chiffres.startswith("00"):
        chiffres = chiffres[2:]
    if len(chiffres) == 8:
        chiffres = "227" + chiffres
    return chiffres if 8 <= len(chiffres) <= 15 else None


def _ligne(r):
    return dict(zip(["id", "telephone", "nom", "points", "formule", "expire", "mois", "gratuites"], r)) if r else None


def charger(uid):
    c = _ligne(requete(f"SELECT {CHAMPS} FROM comptes WHERE id = ?", (uid,), un=True))
    if not c:
        return None
    # points achetés expirés : la formule redevient gratuite et le solde acheté est retiré
    if c["expire"] and c["expire"] < time.time():
        if c["points"] > 0:
            requete("UPDATE comptes SET points = 0 WHERE id = ?", (uid,))
            noter(uid, -c["points"], "Points expirés")
        requete("UPDATE comptes SET formule = 'gratuit', expire = NULL WHERE id = ?", (uid,))
        return charger(uid)
    return c


def compte_courant():
    if "compte" not in g:
        uid = lire_jeton((request.headers.get("Authorization") or "").removeprefix("Bearer ").strip()) if BASE_OK else None
        g.compte = charger(uid) if uid else None
    return g.compte


def est_admin(c):
    return bool(c) and c["telephone"][-8:] in ADMINS


def noter(uid, points, motif, ref=None):
    requete("INSERT INTO mouvements (compte, quand, points, motif, ref) VALUES (?, ?, ?, ?, ?)", (uid, int(time.time()), points, motif, ref))


def debiter(uid, points, motif, ref=None):
    """Retire des points s'il y en a assez (une seule requête : pas de double dépense)."""
    if points <= 0:
        return True
    ok = requete("UPDATE comptes SET points = points - ? WHERE id = ? AND points >= ?", (points, uid, points)) == 1
    if ok:
        noter(uid, -points, motif, ref)
    return ok


def crediter(uid, points, motif, ref=None):
    requete("UPDATE comptes SET points = points + ? WHERE id = ?", (points, uid))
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


def deja_payee(uid, affiche_id):
    """Même affiche retéléchargée (après une correction) dans les 24 h : pas de nouveau débit."""
    if not affiche_id:
        return False
    return requete("SELECT 1 FROM mouvements WHERE compte = ? AND ref = ? AND points < 0 AND quand > ?",
                   (uid, "affiche:" + affiche_id, int(time.time()) - DUREE_RETELECHARGEMENT), un=True) is not None


def resume(c):
    if not c:
        return None
    return {"telephone": c["telephone"], "nom": c["nom"], "points": c["points"], "affiches": c["points"] // POINTS_AFFICHE,
            "formule": c["formule"], "formule_nom": PACKS.get(c["formule"], {}).get("nom", "Gratuit"), "expire": c["expire"],
            "gratuites": gratuites_restantes(c, None), "admin": est_admin(c)}


def erreur(code, message, statut):
    return jsonify({"ok": False, "code": code, "error": message}), statut


# ---------------------------------------------------------------- contrôle des routes payantes
def controler():
    """Appelé avant chaque requête : IA et fonctions réservées. Retourne une réponse d'erreur, ou None."""
    chemin = request.path
    if chemin in COUTS_IA and request.method == "POST":
        if not BASE_OK:
            return None  # sans base, on ne bloque pas le service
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
        if not c or RANG.get(c["formule"], 0) < RANG[besoin]:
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
@bp.route("/compte/tarifs")
def tarifs():
    return jsonify({"ok": True, "prix_point": PRIX_POINT, "points_affiche": POINTS_AFFICHE, "gratuites_par_mois": GRATUITES_PAR_MOIS,
                    "bonus": BONUS_INSCRIPTION, "validite_jours": VALIDITE_JOURS, "packs": PACKS, "couts_ia": COUTS_IA,
                    "formules": FORMULE_REQUISE, "gratuits": sorted(MODELES_GRATUITS), "operateurs": OPERATEURS,
                    "numero": NUMERO_PAIEMENT, "nom_paiement": NOM_PAIEMENT, "actif": BASE_OK, "base_durable": EST_PG})


@bp.route("/compte/inscription", methods=["POST"])
def inscription():
    if not BASE_OK:
        return erreur("base", "Les comptes ne sont pas encore activés.", 503)
    d = request.get_json(silent=True) or {}
    tel, pin, nom = normaliser_tel(d.get("telephone")), str(d.get("pin", "")), str(d.get("nom", "")).strip()[:60]
    if not tel:
        return erreur("saisie", "Numéro de téléphone incorrect.", 400)
    if not re.fullmatch(r"\d{4,6}", pin):
        return erreur("saisie", "Le code secret doit avoir 4 à 6 chiffres.", 400)
    if requete("SELECT 1 FROM comptes WHERE telephone = ?", (tel,), un=True):
        return erreur("existe", "Ce numéro a déjà un compte : connectez-vous.", 409)
    requete("INSERT INTO comptes (telephone, pin, nom, points, cree) VALUES (?, ?, ?, ?, ?)",
            (tel, generate_password_hash(pin), nom, BONUS_INSCRIPTION, int(time.time())))
    uid = requete("SELECT id FROM comptes WHERE telephone = ?", (tel,), un=True)[0]
    noter(uid, BONUS_INSCRIPTION, "Points offerts à l'inscription")
    return jsonify({"ok": True, "jeton": creer_jeton(uid), "compte": resume(charger(uid))})


@bp.route("/compte/connexion", methods=["POST"])
def connexion():
    if not BASE_OK:
        return erreur("base", "Les comptes ne sont pas encore activés.", 503)
    d = request.get_json(silent=True) or {}
    tel = normaliser_tel(d.get("telephone"))
    r = requete("SELECT id, pin, echecs, bloque FROM comptes WHERE telephone = ?", (tel or "",), un=True)
    if not r:
        return erreur("inconnu", "Aucun compte avec ce numéro : créez-en un.", 404)
    uid, empreinte, echecs, bloque = r
    if bloque and bloque > time.time():
        return erreur("bloque", f"Trop d'essais. Réessayez dans {int((bloque - time.time()) // 60) + 1} minutes.", 429)
    if not check_password_hash(empreinte, str(d.get("pin", ""))):
        echecs += 1
        requete("UPDATE comptes SET echecs = ?, bloque = ? WHERE id = ?", (0 if echecs >= 5 else echecs, int(time.time()) + 900 if echecs >= 5 else None, uid))
        return erreur("pin", "Code secret incorrect." + (" Compte bloqué 15 minutes." if echecs >= 5 else f" {5 - echecs} essai(s) restant(s)."), 401)
    requete("UPDATE comptes SET echecs = 0, bloque = NULL WHERE id = ?", (uid,))
    return jsonify({"ok": True, "jeton": creer_jeton(uid), "compte": resume(charger(uid))})


@bp.route("/compte")
def mon_compte():
    c = compte_courant()
    if not c:
        return jsonify({"ok": True, "compte": None, "gratuites": gratuites_restantes(None, request.headers.get("X-Appareil", "")[:64])})
    mvts = requete("SELECT quand, points, motif FROM mouvements WHERE compte = ? ORDER BY id DESC LIMIT 30", (c["id"],), tous=True)
    pay = requete("SELECT id, quand, pack, montant, operateur, reference, statut FROM paiements WHERE compte = ? ORDER BY id DESC LIMIT 10", (c["id"],), tous=True)
    return jsonify({"ok": True, "compte": resume(c),
                    "mouvements": [{"quand": q, "points": p, "motif": m} for q, p, m in mvts],
                    "paiements": [dict(zip(["id", "quand", "pack", "montant", "operateur", "reference", "statut"], x)) for x in pay]})


@bp.route("/compte/achat", methods=["POST"])
def achat():
    c = compte_courant()
    if not c:
        return erreur("connexion", "Connectez-vous d'abord.", 401)
    d = request.get_json(silent=True) or {}
    pack, operateur, ref = d.get("pack"), d.get("operateur"), str(d.get("reference", "")).strip()[:60]
    if pack not in PACKS or operateur not in OPERATEURS or len(ref) < 4:
        return erreur("saisie", "Choisissez le pack et l'opérateur, puis entrez la référence du paiement (au moins 4 caractères).", 400)
    if requete("SELECT 1 FROM paiements WHERE reference = ? AND statut <> 'refuse'", (ref,), un=True):
        return erreur("saisie", "Cette référence a déjà été envoyée.", 409)
    if (requete("SELECT COUNT(*) FROM paiements WHERE compte = ? AND statut = 'attente'", (c["id"],), un=True) or [0])[0] >= 3:
        return erreur("saisie", "Vous avez déjà 3 paiements en attente de vérification.", 429)
    requete("INSERT INTO paiements (compte, quand, pack, montant, operateur, reference) VALUES (?, ?, ?, ?, ?, ?)",
            (c["id"], int(time.time()), pack, PACKS[pack]["prix"], operateur, ref))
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
def _admin():
    c = compte_courant()
    return c if est_admin(c) else None


@bp.route("/admin")
def page_admin():
    return render_template("admin.html")


@bp.route("/admin/donnees")
def admin_donnees():
    if not _admin():
        return erreur("admin", "Réservé à l'administrateur.", 403)
    attente = requete("""SELECT p.id, p.quand, p.pack, p.montant, p.operateur, p.reference, c.telephone, c.nom
                         FROM paiements p JOIN comptes c ON c.id = p.compte WHERE p.statut = 'attente' ORDER BY p.id""", tous=True)
    recents = requete("""SELECT p.id, p.quand, p.pack, p.montant, p.operateur, p.reference, c.telephone, c.nom, p.statut
                         FROM paiements p JOIN comptes c ON c.id = p.compte WHERE p.statut <> 'attente' ORDER BY p.traite DESC LIMIT 30""", tous=True)
    debut_mois = int(time.mktime(time.strptime(mois_courant() + "-01", "%Y-%m-%d")))
    ca = requete("SELECT COALESCE(SUM(montant), 0) FROM paiements WHERE statut = 'valide' AND traite >= ?", (debut_mois,), un=True)[0]
    nb = requete("SELECT COUNT(*) FROM comptes", un=True)[0]
    cles = ["id", "quand", "pack", "montant", "operateur", "reference", "telephone", "nom"]
    return jsonify({"ok": True, "attente": [dict(zip(cles, x)) for x in attente], "recents": [dict(zip(cles + ["statut"], x)) for x in recents],
                    "chiffre_mois": ca, "comptes": nb, "base_durable": EST_PG, "packs": PACKS})


@bp.route("/admin/paiement/<int:pid>", methods=["POST"])
def admin_paiement(pid):
    a = _admin()
    if not a:
        return erreur("admin", "Réservé à l'administrateur.", 403)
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
        c = charger(uid)
        formule = pack if RANG[pack] >= RANG.get(c["formule"], 0) else c["formule"]
        requete("UPDATE comptes SET formule = ?, expire = ? WHERE id = ?", (formule, int(time.time()) + VALIDITE_JOURS * 86400, uid))
        crediter(uid, p["points"], f"Pack {p['nom']} ({p['prix']} F)", "paiement:" + ref)
    return jsonify({"ok": True})


@bp.route("/admin/crediter", methods=["POST"])
def admin_crediter():
    a = _admin()
    if not a:
        return erreur("admin", "Réservé à l'administrateur.", 403)
    d = request.get_json(silent=True) or {}
    tel = normaliser_tel(d.get("telephone"))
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
