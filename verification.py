# -*- coding: utf-8 -*-
"""Preuve du contact, même méthode que Fisca AI (auth_otp.py) : le compte n'existe qu'une fois le contact prouvé.
 - e-mail : code à 6 chiffres envoyé par Brevo ou Gmail, valable 5 min, 5 essais, renvoi après 60 s, 5 demandes par heure.
 - WhatsApp : la personne ENVOIE le code depuis son WhatsApp au numéro de Fisca AI ; Fisca AI transmet ici, signé, le numéro donné par WhatsApp.
Rien n'est exigé tant que les réglages ne sont pas donnés : BREVO_API_KEY + EMAIL_EXPEDITEUR, ou GMAIL_ADRESSE + GMAIL_MOT_DE_PASSE_APP ; VERIF_CLE pour WhatsApp."""
import hashlib
import hmac
import json
import os
import re
import secrets
import smtplib
import time
import urllib.request
from email.mime.text import MIMEText
from urllib.parse import quote

from flask import Blueprint, jsonify, request
from werkzeug.security import generate_password_hash

import comptes as C
import securite
from adresse_visiteur import adresse

bp = Blueprint("verification", __name__)
VALIDITE, MAX_ESSAIS, RENVOI, MAX_HEURE, MAX_IP_HEURE = 300, 5, 60, 5, 200
ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
env = lambda nom: os.environ.get(nom, "").strip()
NUMERO_WA = re.sub(r"\D", "", env("VERIF_WA_NUMERO")) or "22790221105"  # numéro WhatsApp de Fisca AI


def brevo_pret():
    return bool(env("BREVO_API_KEY") and env("EMAIL_EXPEDITEUR"))


def gmail_pret():
    return bool(env("GMAIL_ADRESSE") and env("GMAIL_MOT_DE_PASSE_APP"))


def canal(contact):
    """« email », « whatsapp », ou None si ce contact ne peut pas être prouvé pour le moment."""
    if "@" in contact:
        return "email" if brevo_pret() or gmail_pret() else None
    return "whatsapp" if env("VERIF_CLE") else None


def creer_tables():
    C.requete("""CREATE TABLE IF NOT EXISTS verifs (ref TEXT PRIMARY KEY, objet TEXT NOT NULL, contact TEXT NOT NULL, code TEXT NOT NULL, attente TEXT NOT NULL,
                 donnees TEXT NOT NULL, essais INTEGER NOT NULL DEFAULT 0, etat TEXT NOT NULL DEFAULT 'attente', compte INTEGER, cree BIGINT NOT NULL)""")


if C.BASE_OK:
    creer_tables()


def _empreinte(ref, valeur):
    return hmac.new(C.SECRET, f"verif:{ref}:{valeur}".encode(), hashlib.sha256).hexdigest()


# ---------------------------------------------------------------- envoi par e-mail
def envoyer_code(a, code):
    texte = (f"Votre code de vérification Affiche+ est : {code}\n\nCe code est valable pendant 5 minutes.\n\n"
             "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message.\n\n— Affiche+ · affiche.fiscaai.net")
    sujet = "Votre code de vérification Affiche+"
    if brevo_pret():
        try:
            corps = {"sender": {"name": "Affiche+", "email": env("EMAIL_EXPEDITEUR")}, "to": [{"email": a}], "subject": sujet, "textContent": texte}
            urllib.request.urlopen(urllib.request.Request("https://api.brevo.com/v3/smtp/email", json.dumps(corps).encode(),
                                                          {"api-key": env("BREVO_API_KEY"), "Content-Type": "application/json"}), timeout=12).close()
            return True
        except Exception as e:
            print(f"[verification] Brevo en échec ({type(e).__name__})", flush=True)
    if gmail_pret():
        try:
            m = MIMEText(texte, "plain", "utf-8")
            m["Subject"], m["From"], m["To"] = sujet, f"Affiche+ <{env('GMAIL_ADRESSE')}>", a
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=12) as srv:
                srv.login(env("GMAIL_ADRESSE"), env("GMAIL_MOT_DE_PASSE_APP").replace(" ", ""))
                srv.sendmail(env("GMAIL_ADRESSE"), [a], m.as_string())
            return True
        except Exception as e:
            print(f"[verification] Gmail en échec ({type(e).__name__})", flush=True)
    return False


# ---------------------------------------------------------------- demande, preuve, aboutissement
def demander(objet, contact, pin, nom=""):
    """Crée un code pour « inscription » ou « oubli ». Le code secret choisi attend, chiffré à sens unique, que le contact soit prouvé."""
    maintenant = int(time.time())
    C.requete("DELETE FROM verifs WHERE cree < ?", (maintenant - 86400,))
    n, dernier = C.requete("SELECT COUNT(*), MAX(cree) FROM verifs WHERE contact = ? AND cree > ?", (contact, maintenant - 3600), un=True)
    if n >= MAX_HEURE:
        return C.erreur("limite", "Trop de codes demandés pour ce contact. Réessayez dans une heure.", 429)
    if dernier and maintenant - dernier < RENVOI:
        return C.erreur("limite", f"Patientez {RENVOI} secondes avant de redemander un code.", 429)
    if securite.trop(("verif", adresse(request)), MAX_IP_HEURE, 3600):
        return C.erreur("limite", "Trop de demandes depuis cette connexion. Réessayez plus tard.", 429)
    C.requete("UPDATE verifs SET etat = 'remplace' WHERE contact = ? AND etat = 'attente'", (contact,))
    ref, code, attente = "".join(secrets.choice(ALPHABET) for _ in range(6)), f"{secrets.randbelow(1_000_000):06d}", secrets.token_hex(16)
    C.requete("INSERT INTO verifs (ref, objet, contact, code, attente, donnees, cree) VALUES (?, ?, ?, ?, ?, ?, ?)",
              (ref, objet, contact, _empreinte(ref, code), _empreinte(ref, attente), json.dumps({"pin": generate_password_hash(pin), "nom": nom}), maintenant))
    if canal(contact) == "email":
        if not envoyer_code(contact, code):
            return C.erreur("envoi", "L'envoi du code par e-mail n'est pas disponible pour le moment.", 503)
        return jsonify({"ok": True, "besoin": "email", "ref": ref})
    action = "je crée mon compte" if objet == "inscription" else "je change mon code secret"
    return jsonify({"ok": True, "besoin": "whatsapp", "ref": ref, "attente": attente,
                    "lien": f"https://wa.me/{NUMERO_WA}?text=" + quote(f"Bonjour, {action} Affiche+. Code : {ref}-{code}")})


def _prouver(ref, code, tel=None):
    """Compte l'essai AVANT de comparer. Renvoie le compte créé ou modifié, ou None."""
    if C.requete("UPDATE verifs SET essais = essais + 1 WHERE ref = ? AND etat = 'attente' AND essais < ? AND cree > ?",
                 (ref, MAX_ESSAIS, int(time.time()) - VALIDITE)) != 1:
        return None
    objet, contact, empreinte, donnees = C.requete("SELECT objet, contact, code, donnees FROM verifs WHERE ref = ?", (ref,), un=True)
    if not hmac.compare_digest(_empreinte(ref, code), empreinte) or ("@" in contact) != (tel is None):
        return None
    if tel is not None and tel != contact:  # code envoyé depuis un autre WhatsApp que le numéro saisi
        C.requete("UPDATE verifs SET etat = 'refuse' WHERE ref = ? AND etat = 'attente'", (ref,))
        return None
    if C.requete("UPDATE verifs SET etat = 'prouve' WHERE ref = ? AND etat = 'attente'", (ref,)) != 1:
        return None
    d = json.loads(donnees)
    if objet == "inscription":
        uid = C.ouvrir_compte(contact, d["pin"], d["nom"])
    else:
        C.requete("UPDATE comptes SET pin = ?, echecs = 0, bloque = NULL WHERE telephone = ?", (d["pin"], contact))
        uid = (C.requete("SELECT id FROM comptes WHERE telephone = ?", (contact,), un=True) or [None])[0]
    C.requete("UPDATE verifs SET compte = ?, donnees = '{}', etat = ? WHERE ref = ?", (uid, "prouve" if uid else "refuse", ref))
    return uid


def _connecter(ref, uid):
    """Une seule connexion par preuve."""
    if C.requete("UPDATE verifs SET etat = 'fini' WHERE ref = ? AND etat = 'prouve'", (ref,)) != 1:
        return C.erreur("code", "Code incorrect ou expiré.", 400)
    return jsonify({"ok": True, "jeton": C.creer_jeton(uid), "compte": C.resume(C.charger(uid))})


def _champs(*noms):
    d = request.get_json(silent=True)
    return [str((d if isinstance(d, dict) else {}).get(n) or "").strip()[:200] for n in noms]


@bp.route("/compte/code/oubli", methods=["POST"])
def oubli():
    if not C.BASE_OK:
        return C.erreur("base", "Les comptes ne sont pas encore activés.", 503)
    saisi, pin = _champs("telephone", "pin")
    contact = C.identifiant(saisi)
    if not contact or not canal(contact):
        return C.erreur("saisie", "Numéro de téléphone ou adresse e-mail incorrect.", 400)
    if not re.fullmatch(r"\d{4,6}", pin):
        return C.erreur("saisie", "Le code secret doit avoir 4 à 6 chiffres.", 400)
    if not C.requete("SELECT 1 FROM comptes WHERE telephone = ?", (contact,), un=True):
        return C.erreur("inconnu", "Aucun compte avec ce contact : créez-en un.", 404)
    return demander("oubli", contact, pin)


@bp.route("/compte/code/verifier", methods=["POST"])
def verifier():
    """Code reçu par e-mail."""
    ref, code = _champs("ref", "code")
    uid = _prouver(ref.upper(), re.sub(r"\D", "", code)) if C.BASE_OK else None
    return _connecter(ref.upper(), uid) if uid else C.erreur("code", "Code incorrect ou expiré.", 400)


@bp.route("/compte/code/statut", methods=["POST"])
def statut():
    """La page attend que le message WhatsApp arrive."""
    ref, attente = _champs("ref", "attente")
    r = C.requete("SELECT attente, etat, compte, cree FROM verifs WHERE ref = ?", (ref,), un=True) if C.BASE_OK else None
    if not r or not hmac.compare_digest(_empreinte(ref, attente), r[0]):
        return C.erreur("code", "Code incorrect ou expiré.", 400)
    if r[1] == "prouve" and r[2]:
        return _connecter(ref, r[2])
    if r[1] == "refuse":
        return C.erreur("code", "Le numéro WhatsApp utilisé ne correspond pas au numéro saisi, ou un compte existe déjà avec ce numéro.", 400)
    if r[1] != "prouve" and (r[1] != "attente" or r[3] < time.time() - VALIDITE):
        return C.erreur("code", "Code incorrect ou expiré.", 400)
    return jsonify({"ok": True, "en_attente": True})


@bp.route("/compte/code/whatsapp", methods=["POST"])
def recevoir_whatsapp():
    """Appelé par Fisca AI seulement : en-tête X-Verif « heure.signature » calculé avec VERIF_CLE sur l'heure et le corps."""
    quand, _, signature = request.headers.get("X-Verif", "").partition(".")
    attendu = hmac.new(env("VERIF_CLE").encode(), quand.encode() + b"." + request.get_data(), hashlib.sha256).hexdigest()
    if not env("VERIF_CLE") or not C.BASE_OK or not quand.isdigit() or abs(time.time() - int(quand)) > 300 \
            or not hmac.compare_digest(signature.encode(), attendu.encode()):
        return C.erreur("refus", "Refusé.", 403)
    ref, code, tel = _champs("ref", "code", "tel")
    return jsonify({"ok": bool(_prouver(ref.upper(), code, C.normaliser_tel(tel) or ""))})
