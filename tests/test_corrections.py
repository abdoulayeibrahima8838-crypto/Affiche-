# -*- coding: utf-8 -*-
"""Points et formules, accès refusé ou retiré, preuve du contact (méthode Fisca AI), copie chiffrée. Aucun appel extérieur."""
import base64
import hashlib
import hmac
import json
import re
import time
from urllib.parse import unquote

import pytest

from test_pilote import CLE, admin, pilote, valider  # noqa: F401
from test_securite import A, C, cli, compte, propre, solde  # noqa: F401
import copie
import verification as W

JOUR = 86400


@pytest.fixture(autouse=True)
def net():
    yield
    C.requete("DELETE FROM verifs")


def acheter(cli, uid, h, pack):
    ref = f"R{uid}{pack}{time.time_ns()}"
    assert cli.post("/compte/achat", json={"pack": pack, "operateur": "Nita", "reference": ref}, headers=h).get_json()["ok"]
    a = {**admin(cli), **CLE}
    pid = [p for p in cli.get("/admin/donnees", headers=a).get_json()["attente"] if p["reference"] == ref][0]["id"]
    assert cli.post(f"/admin/paiement/{pid}", json={"action": "valider"}, headers=a).get_json()["ok"]
    return pid


def vieillir(uid, jours):
    C.requete("UPDATE comptes SET expire = expire - ?, points_expire = points_expire - ? WHERE id = ?", (jours * JOUR, jours * JOUR, uid))
    C.requete("UPDATE paiements SET traite = traite - ? WHERE compte = ?", (jours * JOUR, uid))


def test_seuls_les_points_de_pack_expirent(cli):
    uid, h = compte(cli); valider(cli, uid)
    acheter(cli, uid, h, "essentiel")                 # 10 offerts + 100 de pack
    assert C.debiter(uid, 30, "essai")                # pris sur le pack
    C.crediter(uid, 5, "Cadeau (administrateur)")
    vieillir(uid, 61)
    c = C.charger(uid)
    assert (c["points"], c["formule"], c["expire"], c["points_pack"]) == (15, "gratuit", None, 0)
    assert C.charger(uid)["points"] == 15


def test_pack_entame_au_dela_ne_retire_rien_d_offert(cli):
    uid, h = compte(cli); valider(cli, uid)
    acheter(cli, uid, h, "essentiel")
    assert C.debiter(uid, 104, "essai")
    vieillir(uid, 61)
    assert C.charger(uid)["points"] == 6


def test_petit_pack_ne_prolonge_pas_une_formule_plus_haute(cli):
    uid, h = compte(cli); valider(cli, uid)
    acheter(cli, uid, h, "pro")
    vieillir(uid, 50)
    fin = C.charger(uid)["expire"]
    acheter(cli, uid, h, "essentiel")
    c = C.charger(uid)
    assert c["formule"] == "pro" and c["expire"] == fin and c["points"] == 310
    vieillir(uid, 11)                                 # le Pro est fini, l'Essentiel court encore 49 jours
    c = C.charger(uid)
    assert c["formule"] == "essentiel" and c["points"] == 310 and 48 < (c["expire"] - time.time()) / JOUR < 50


def test_refuser_et_retirer(cli):
    uid, h = compte(cli)
    tel, a = C.charger(uid)["telephone"], {**admin(cli), **CLE}
    listes = lambda: {k: tel in [x["telephone"] for x in cli.get("/admin/donnees", headers=a).get_json()[k]] for k in ("demandes", "autorises", "fermes")}
    assert listes() == {"demandes": True, "autorises": False, "fermes": False}
    for action, ou, code in (("refuser", "fermes", 403), ("valider", "autorises", 200), ("retirer", "fermes", 403)):
        assert valider(cli, uid, action).get_json()["ok"]
        assert [k for k, v in listes().items() if v] == [ou] and cli.get("/qr?texte=a", headers=h).status_code == code
    assert "22790000001" not in str([cli.get("/admin/donnees", headers=a).get_json()[k] for k in ("demandes", "autorises", "fermes")])


# ---------------------------------------------------------------- preuve du contact
def transmettre(cli, ref, code, tel, cle="cle-partagee", quand=None):
    corps, q = json.dumps({"ref": ref, "code": code, "tel": tel}).encode(), str(quand or int(time.time()))
    return cli.post("/compte/code/whatsapp", data=corps, headers={"Content-Type": "application/json",
                    "X-Verif": q + "." + hmac.new(cle.encode(), q.encode() + b"." + corps, hashlib.sha256).hexdigest()})


@pytest.fixture
def wa(monkeypatch):
    monkeypatch.setenv("VERIF_CLE", "cle-partagee")


def demande(cli, tel, url="/compte/inscription", pin="1234"):
    r = cli.post(url, json={"telephone": tel, "pin": pin, "nom": "Essai"}).get_json()
    assert r["ok"] and "jeton" not in r, r
    return r, re.search(r"Code : ([A-Z0-9]{6})-(\d{6})$", unquote(r["lien"])).groups() if r["besoin"] == "whatsapp" else None


def test_inscription_par_whatsapp(cli, wa):
    r, (ref, code) = demande(cli, "92000001")
    assert r["lien"].startswith("https://wa.me/22790221105?text=")
    suite = lambda: cli.post("/compte/code/statut", json={"ref": ref, "attente": r["attente"]})
    assert suite().get_json()["en_attente"] and not C.requete("SELECT 1 FROM comptes WHERE telephone = '22792000001'", un=True)
    assert transmettre(cli, ref, code, "22792000001", cle="autre").status_code == 403
    assert transmettre(cli, ref, code, "22792000001", quand=int(time.time()) - 900).status_code == 403
    assert transmettre(cli, ref, code, "+227 92 00 00 01").get_json()["ok"]
    assert cli.post("/compte/code/statut", json={"ref": ref, "attente": "x"}).status_code == 400
    j = suite().get_json()
    assert j["compte"]["telephone"] == "22792000001" and j["compte"]["points"] == 10 and j["compte"]["acces"] is False
    assert suite().status_code == 400                 # une seule connexion par preuve
    assert cli.post("/compte/connexion", json={"telephone": "92000001", "pin": "1234"}).get_json()["ok"]


def test_whatsapp_d_un_autre_numero_refuse(cli, wa):
    r, (ref, code) = demande(cli, "92000002")
    assert transmettre(cli, ref, code, "22799999999").get_json()["ok"] is False
    assert transmettre(cli, ref, code, "22792000002").get_json()["ok"] is False
    assert "ne correspond pas" in cli.post("/compte/code/statut", json={"ref": ref, "attente": r["attente"]}).get_json()["error"]
    assert not C.requete("SELECT 1 FROM comptes WHERE telephone = '22792000002'", un=True)


def test_inscription_par_email(cli, monkeypatch):
    envoyes = []
    assert cli.post("/compte/inscription", json={"telephone": "a@b.ne", "pin": "1234"}).status_code == 400  # sans service d'envoi
    monkeypatch.setenv("BREVO_API_KEY", "x"); monkeypatch.setenv("EMAIL_EXPEDITEUR", "y@z.ne")
    monkeypatch.setattr(W, "envoyer_code", lambda a, c: envoyes.append((a, c)) or True)
    r, _ = demande(cli, " Awa@Exemple.ne ")
    assert r == {"ok": True, "besoin": "email", "ref": r["ref"]} and envoyes[0][0] == "awa@exemple.ne"
    assert cli.post("/compte/inscription", json={"telephone": "awa@exemple.ne", "pin": "1234"}).status_code == 429  # 60 secondes
    essayer = lambda c: cli.post("/compte/code/verifier", json={"ref": r["ref"], "code": c})
    assert essayer("abcdef").status_code == 400
    j = essayer(envoyes[0][1]).get_json()
    assert j["compte"]["telephone"] == "awa@exemple.ne" and essayer(envoyes[0][1]).status_code == 400
    assert cli.post("/compte/connexion", json={"telephone": "AWA@exemple.ne", "pin": "1234"}).get_json()["ok"]


def test_cinq_essais_puis_expiration(cli, monkeypatch):
    codes = []
    monkeypatch.setenv("BREVO_API_KEY", "x"); monkeypatch.setenv("EMAIL_EXPEDITEUR", "y@z.ne")
    monkeypatch.setattr(W, "envoyer_code", lambda a, c: codes.append(c) or True)
    essayer = lambda r, c: cli.post("/compte/code/verifier", json={"ref": r["ref"], "code": c}).status_code
    r, _ = demande(cli, "b@c.ne")
    faux = "000000" if codes[0] != "000000" else "111111"
    assert [essayer(r, faux) for _ in range(5)] == [400] * 5 and essayer(r, codes[0]) == 400
    r, _ = demande(cli, "c@d.ne")
    C.requete("UPDATE verifs SET cree = cree - 301 WHERE ref = ?", (r["ref"],))
    assert essayer(r, codes[1]) == 400


def test_code_secret_oublie(cli, wa):
    _, (ref, code) = demande(cli, "92000003")
    assert transmettre(cli, ref, code, "22792000003").get_json()["ok"]
    C.requete("UPDATE verifs SET cree = cree - 61")
    r, (ref, code) = demande(cli, "92000003", "/compte/code/oubli", "987654")
    co = lambda pin: cli.post("/compte/connexion", json={"telephone": "92000003", "pin": pin}).status_code
    assert co("987654") == 401 and co("1234") == 200  # rien ne change avant la preuve
    assert transmettre(cli, ref, code, "22792000003").get_json()["ok"]
    assert co("987654") == 200 and co("1234") == 401
    assert cli.post("/compte/code/oubli", json={"telephone": "92999999", "pin": "1234"}).status_code == 404


# ---------------------------------------------------------------- copie chiffrée
def test_copie_chiffree_et_remise(cli, monkeypatch):
    from cryptography.hazmat.primitives import hashes, serialization as S
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    prive, git = rsa.generate_private_key(65537, 2048), rsa.generate_private_key(65537, 2048)
    monkeypatch.setenv("COPIE_CLE", prive.public_key().public_bytes(S.Encoding.PEM, S.PublicFormat.SubjectPublicKeyInfo).decode())
    monkeypatch.setenv("COPIE_DEPOT", "Moi/Affiche-")
    b = lambda x: base64.urlsafe_b64encode(x).decode().rstrip("=")
    n = git.public_key().public_numbers()
    monkeypatch.setattr(copie, "_cles_github", lambda: [{"kid": "1", "kty": "RSA", "n": b(n.n.to_bytes(256, "big")), "e": b(n.e.to_bytes(3, "big"))}])

    def billet(**k):
        c = {"iss": copie.EMETTEUR, "aud": "affiche-copie", "repository": "moi/affiche-", "ref": "refs/heads/main", "event_name": "schedule", "exp": time.time() + 60, **k}
        t = b(json.dumps({"alg": "RS256", "kid": "1"}).encode()) + "." + b(json.dumps(c).encode())
        return {"Authorization": "Bearer " + t + "." + b(git.sign(t.encode(), padding.PKCS1v15(), hashes.SHA256()))}
    uid, _ = compte(cli)
    assert cli.get("/copie").status_code == 404
    for faux in ({"repository": "x/affiche-"}, {"aud": "lissafi-copie"}, {"ref": "refs/heads/x"}, {"event_name": "pull_request"}, {"exp": 1}):
        assert cli.get("/copie", headers=billet(**faux)).status_code == 404
    r = cli.get("/copie", headers=billet())
    assert r.status_code == 200 and C.charger(uid)["telephone"] not in r.get_data(as_text=True)
    pem = prive.private_bytes(S.Encoding.PEM, S.PrivateFormat.PKCS8, S.NoEncryption())
    contenu = copie.ouvrir(r.get_json()["copie"], pem)
    avant = {t: sorted(map(str, C.requete(f"SELECT * FROM {t}", tous=True))) for t in copie.TABLES}
    with pytest.raises(SystemExit):
        copie.remettre(contenu)
    for t in copie.TABLES:
        C.requete(f"DELETE FROM {t}")
    copie.remettre(contenu)
    assert avant == {t: sorted(map(str, C.requete(f"SELECT * FROM {t}", tous=True))) for t in copie.TABLES}
    assert compte(cli)[0] > uid
