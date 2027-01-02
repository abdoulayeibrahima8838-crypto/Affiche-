# -*- coding: utf-8 -*-
"""Copie de sécurité chiffrée des comptes, prise chaque nuit par GitHub (.github/workflows/copie.yml), comme pour Lissafi+.
COPIE_CLE : clé PUBLIQUE (celle de Lissafi+ convient). La clé privée reste chez le responsable : sans elle, une copie ne s'ouvre pas.
COPIE_DEPOT : dépôt GitHub autorisé à la prendre (propriétaire/nom). Les affiches gardées en ligne (images lourdes) n'y sont pas.
  python3 copie.py verifier <copie> <clé privée>      dit ce que contient la copie
  python3 copie.py remettre <copie> <clé privée>      la remet dans la base vide de DATABASE_URL"""
import base64
import gzip
import json
import os
import sys
import time
import urllib.request

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from flask import Blueprint, jsonify, request

import comptes as C
import securite

bp = Blueprint("copie", __name__)
TABLES = ["comptes", "mouvements", "paiements", "gratuits_appareil", "ia_jour", "agent_regles", "agent_contenus"]
EMETTEUR = "https://token.actions.githubusercontent.com"
OAEP = padding.OAEP(padding.MGF1(hashes.SHA256()), hashes.SHA256(), None)
b64 = lambda x: base64.b64encode(x).decode()


def _cle_publique():
    try:
        cle = serialization.load_pem_public_key(os.environ.get("COPIE_CLE", "").replace("\\n", "\n").strip().encode())
        return cle if isinstance(cle, rsa.RSAPublicKey) else None
    except ValueError:
        return None


def faire(cle):
    tables = {}
    with C._verrou:
        cx = C._connexion()
        try:
            cur = cx.cursor()
            if C.EST_PG:  # une seule photo de la base, même si des clients travaillent pendant la copie
                cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            for t in TABLES:
                cur.execute(f"SELECT * FROM {t}")
                tables[t] = {"colonnes": [d[0] for d in cur.description], "lignes": [list(x) for x in cur.fetchall()]}
        finally:
            cx.rollback()
            if C.EST_PG:
                cx.close()
    clair = gzip.compress(json.dumps({"v": 1, "fait": int(time.time()), "t": tables}).encode())
    k, iv = AESGCM.generate_key(256), os.urandom(12)
    return {"v": 1, "k": b64(cle.encrypt(k, OAEP)), "iv": b64(iv), "d": b64(AESGCM(k).encrypt(iv, clair, None))}


def ouvrir(copie, pem):
    d = {n: base64.b64decode(copie[n]) for n in ("k", "iv", "d")}
    k = serialization.load_pem_private_key(pem, None).decrypt(d["k"], OAEP)
    return json.loads(gzip.decompress(AESGCM(k).decrypt(d["iv"], d["d"], None)))


def remettre(contenu):
    """Refuse une base qui contient déjà un compte. Tout passe, ou rien."""
    if C.requete("SELECT 1 FROM comptes LIMIT 1", un=True):
        raise SystemExit("La base contient déjà des comptes : rien n'a été changé.")
    lot = []
    for t in TABLES:
        x = contenu["t"][t]
        sql = f"INSERT INTO {t} ({', '.join(x['colonnes'])}) VALUES ({', '.join('?' * len(x['colonnes']))})"
        lot += [(sql, ligne) for ligne in x["lignes"]]
        if C.EST_PG and t in ("comptes", "mouvements", "paiements"):  # la numérotation reprend après la dernière ligne
            lot.append((f"SELECT setval(pg_get_serial_sequence('{t}', 'id'), GREATEST(1, (SELECT COALESCE(MAX(id), 0) FROM {t})))", ()))
    C.requetes_ensemble(lot)
    return {t: len(contenu["t"][t]["lignes"]) for t in TABLES}


def _cles_github():
    with urllib.request.urlopen(EMETTEUR + "/.well-known/jwks", timeout=10) as r:
        return json.load(r)["keys"]


def billet_valable(jeton):
    """Billet signé par GitHub pour CE dépôt, sa branche principale et ce seul usage."""
    depot = os.environ.get("COPIE_DEPOT", "").strip().lower()
    if not depot or len(jeton) > 6000:
        return False
    dec = lambda x: base64.urlsafe_b64decode(x + "=" * (-len(x) % 4))
    try:
        tete, corps, signature = jeton.split(".")
        h, c, s = json.loads(dec(tete)), json.loads(dec(corps)), time.time()
        if h["alg"] != "RS256" or c["iss"] != EMETTEUR or c["aud"] != "affiche-copie" or c["repository"].lower() != depot \
                or c["ref"] != "refs/heads/main" or c["event_name"] not in ("schedule", "workflow_dispatch") or c["exp"] < s or c.get("nbf", 0) > s + 60:
            return False
        k = next(x for x in _cles_github() if x["kid"] == h["kid"] and x["kty"] == "RSA")
        cle = rsa.RSAPublicNumbers(int.from_bytes(dec(k["e"]), "big"), int.from_bytes(dec(k["n"]), "big")).public_key()
        cle.verify(dec(signature), f"{tete}.{corps}".encode(), padding.PKCS1v15(), hashes.SHA256())
        return True
    except Exception:  # billet mal formé, clé inconnue, signature fausse, GitHub injoignable : refus
        return False


@bp.route("/copie")
def prendre():
    cle = _cle_publique()
    if not cle or not C.BASE_OK or securite.trop("copie", 24, 3600) \
            or not billet_valable(request.headers.get("Authorization", "").removeprefix("Bearer ").strip()):
        return jsonify({"ok": False}), 404
    return jsonify({"copie": faire(cle)})


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in ("verifier", "remettre"):
        sys.exit(__doc__)
    with open(sys.argv[2]) as f, open(sys.argv[3], "rb") as p:
        x = json.load(f)
        contenu = ouvrir(x.get("copie", x), p.read())
    if sys.argv[1] == "verifier":
        print("Copie du", time.strftime("%d/%m/%Y %H:%M", time.localtime(contenu["fait"])), {t: len(v["lignes"]) for t, v in contenu["t"].items()})
    else:
        import agent  # noqa: F401  (crée ses tables)
        print("Remis :", remettre(contenu))
