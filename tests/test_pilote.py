# -*- coding: utf-8 -*-
"""Phase pilote : accès sur invitation, vidéos réservées à l'administrateur. Aucun appel extérieur (voir test_securite.py)."""
import io

import pytest

from test_securite import A, APPELS, C, K, V, cli, compte, formulaire, png, propre  # noqa: F401

CLE = {"X-Admin-Cle": "cle-de-test-longue"}
VIDEO = [("get", "/videos"), ("post", "/video/apercu"), ("post", "/video/fabriquer"), ("get", "/video/etat/x"), ("post", "/video/proposer"),
         ("post", "/animer"), ("post", "/sous_titres"), ("get", "/montage/regles"), ("post", "/montage/mots"), ("post", "/montage/debruiter"),
         ("post", "/montage/stabiliser"), ("post", "/montage/sans_mention"), ("post", "/montage/assistant"),
         ("post", "/montage/sous_titres_ia"), ("post", "/montage/voix_synthese"), ("post", "/agent/video"), ("post", "/agent/suite")]


@pytest.fixture(autouse=True)
def pilote(monkeypatch):
    monkeypatch.setattr(C, "PILOTE", True)
    monkeypatch.setattr(C, "VIDEO_OUVERTE", False)
    yield
    C.requete("DELETE FROM comptes WHERE telephone = '22790000001'")  # test_securite.py crée lui-même ce compte


def admin(cli):
    r = cli.post("/compte/inscription", json={"telephone": "90000001", "pin": "1234"}).get_json()
    if not r["ok"]:
        r = cli.post("/compte/connexion", json={"telephone": "90000001", "pin": "1234"}).get_json()
    return {"Authorization": "Bearer " + r["jeton"]}


def valider(cli, uid, action="valider"):
    return cli.post("/admin/acces", json={"telephone": C.charger(uid)["telephone"], "action": action}, headers={**admin(cli), **CLE})


def test_page_fermee_avec_contact(cli, monkeypatch):
    page = cli.get("/").get_data(as_text=True)
    assert "Phase pilote : accès sur invitation." in page and "Demander l'accès sur WhatsApp" in page
    assert "https://wa.me/22796534494" in page and 'id="porte"' in page
    monkeypatch.setattr(C, "PILOTE", False)
    assert 'id="porte"' not in cli.get("/").get_data(as_text=True)


def test_visiteur_refuse(cli):
    for methode, chemin in [("post", "/apercu"), ("post", "/generate"), ("post", "/retoucher"), ("post", "/convertir"), ("post", "/effacer"),
                            ("post", "/decliner"), ("post", "/imprimeur"), ("post", "/ia_image"), ("post", "/verifier"), ("get", "/qr?texte=a"),
                            ("get", "/rendu/x"), ("get", "/projets"), ("post", "/modele_perso"), ("post", "/compte/achat")] + VIDEO:
        r = getattr(cli, methode)(chemin)
        assert r.status_code == 403 and r.get_json() == {"ok": False, "code": "pilote", "error": "Phase pilote : accès sur invitation."}, chemin
    assert APPELS == []


def test_inscription_en_attente_puis_validee(cli):
    uid, h = compte(cli)
    r = cli.get("/compte", headers=h).get_json()
    assert r["acces"] is False and r["compte"]["acces"] is False
    assert cli.post("/generate", data=formulaire("promo"), headers=h).status_code == 403
    d = cli.get("/admin/donnees", headers={**admin(cli), **CLE}).get_json()
    assert C.charger(uid)["telephone"] in [x["telephone"] for x in d["demandes"]]
    assert valider(cli, uid).get_json()["ok"]
    assert cli.get("/compte", headers=h).get_json()["acces"] is True and cli.get("/qr?texte=a", headers=h).status_code == 200
    assert valider(cli, uid, "retirer").get_json()["ok"]
    assert cli.get("/qr?texte=a", headers=h).status_code == 403


def test_validation_reservee_a_l_administrateur(cli):
    uid, h = compte(cli)
    demande = {"telephone": C.charger(uid)["telephone"], "action": "valider"}
    assert cli.post("/admin/acces", json=demande, headers=h).status_code == 403
    assert cli.post("/admin/acces", json=demande, headers=admin(cli)).status_code == 403  # sans la clé
    assert C.charger(uid)["valide"] == 0


def test_comptes_deja_inscrits_gardent_l_acces(cli, monkeypatch):
    monkeypatch.setattr(C, "PILOTE", False)
    _, h = compte(cli)
    monkeypatch.setattr(C, "PILOTE", True)
    assert cli.get("/qr?texte=a", headers=h).status_code == 200


def test_base_d_avant_le_pilote_migree(tmp_path, monkeypatch):
    import sqlite3
    cx = sqlite3.connect(tmp_path / "vieux.db", check_same_thread=False)
    cx.execute("""CREATE TABLE comptes (id INTEGER PRIMARY KEY AUTOINCREMENT, telephone TEXT UNIQUE NOT NULL, pin TEXT NOT NULL, nom TEXT,
        points INTEGER NOT NULL DEFAULT 0, formule TEXT NOT NULL DEFAULT 'gratuit', expire BIGINT, mois TEXT,
        gratuites INTEGER NOT NULL DEFAULT 0, echecs INTEGER NOT NULL DEFAULT 0, bloque BIGINT, cree BIGINT)""")
    cx.execute("INSERT INTO comptes (telephone, pin) VALUES ('22792000000', 'x')")
    cx.commit()
    monkeypatch.setattr(C, "_sqlite", cx)
    C._creer_tables()
    assert cx.execute("SELECT valide FROM comptes").fetchone() == (1,)


def test_sans_base_tout_reste_ferme(cli, monkeypatch):
    monkeypatch.setattr(C, "BASE_OK", False)
    assert cli.post("/generate", data=formulaire("promo")).status_code == 403
    assert cli.get("/videos").status_code == 403
    assert cli.get("/compte").get_json()["acces"] is False


def test_video_reservee_a_l_administrateur(cli):
    uid, h = compte(cli, points=500)
    valider(cli, uid)
    for methode, chemin in VIDEO:
        assert getattr(cli, methode)(chemin, headers=h).status_code == 403, chemin
    assert cli.get("/compte", headers=h).get_json()["video"] is False
    a = admin(cli)
    assert cli.get("/compte", headers=a).get_json()["video"] is True
    assert cli.get("/videos", headers=a).status_code == 200 and cli.get("/montage/regles", headers=a).status_code == 200
    # l'administrateur n'a pas besoin du pack Pro pour la vidéo de statut : on passe la formule, il manque seulement l'image
    r = cli.post("/animer", headers=a)
    assert r.status_code not in (401, 402, 403), r.status_code
    assert "Vidéo pour le statut WhatsApp" not in str(cli.get("/compte/tarifs").get_json()["packs"])


def test_connecteur_video(cli, monkeypatch):
    noms = lambda: {o["name"] for o in K._definitions()}
    with A.app.test_request_context("/mcp", method="POST"):
        monkeypatch.setattr(C, "ADMINS", set())  # aucun administrateur déclaré
        assert not noms() & K.OUTILS_VIDEO and "creer_affiche" in noms()
        for nom in K.OUTILS_VIDEO:
            r = K._appeler_outil(nom, {})
            assert r["isError"] and r["content"][0]["text"] == "Phase pilote : accès sur invitation."
        monkeypatch.undo()
        monkeypatch.setattr(C, "VIDEO_OUVERTE", False)
        admin(cli)
    with A.app.test_request_context("/mcp", method="POST"):
        assert K.OUTILS_VIDEO <= noms()
    assert V.TRAVAUX == {}


def test_paiement_valide_ouvre_la_formule(cli):
    uid, h = compte(cli)
    achat = {"pack": "pro", "operateur": "Nita", "reference": f"REF{uid}ABCD"}
    assert cli.post("/compte/achat", json=achat, headers=h).status_code == 403  # pas avant validation
    valider(cli, uid)
    image = lambda: {"image": (io.BytesIO(png()), "a.png"), "papier": "A5"}
    assert cli.post("/imprimeur", data=image(), headers=h).status_code == 402
    assert cli.post("/compte/achat", json=achat, headers=h).get_json()["ok"]
    a = {**admin(cli), **CLE}
    pid = [p for p in cli.get("/admin/donnees", headers=a).get_json()["attente"] if p["reference"] == achat["reference"]][0]["id"]
    assert cli.post(f"/admin/paiement/{pid}", json={"action": "valider"}, headers=a).get_json()["ok"]
    assert C.charger(uid)["formule"] == "pro" and C.charger(uid)["points"] == C.BONUS_INSCRIPTION + 200
    assert cli.post("/imprimeur", data=image(), headers=h).status_code == 200


def test_plafond_d_images_ia_par_compte(cli, monkeypatch):
    from PIL import Image
    monkeypatch.setattr(A, "IA_IMAGE_OK", True)
    monkeypatch.setattr(A, "consigne_ia", lambda *a: {"refus": "", "consigne": "x", "resume": "ok"})
    fabriquees = []
    monkeypatch.setattr(A, "generer_image", lambda *a: fabriquees.append(1) or Image.new("RGB", (8, 8)))
    monkeypatch.setattr(C, "IA_IMAGES_PAR_COMPTE", 2)
    monkeypatch.setattr(A, "IA_IMAGES_PAR_JOUR", 100)
    monkeypatch.setattr(A, "IA_IMAGES_TOTAL_JOUR", 100)
    A._quota_ia.clear()
    modele = A.MODELES["promo"]
    forme = {"modele": "promo", "photo": modele["photos"][0]["cle"], "action": "creer"}
    uid, h = compte(cli, points=100)
    valider(cli, uid)
    assert [cli.post("/ia_image", data=dict(forme), headers=h).status_code for _ in range(3)] == [200, 200, 429]
    assert len(fabriquees) == 2 and C.charger(uid)["points"] == 94
    a = admin(cli)
    C.requete("UPDATE comptes SET points = 100 WHERE telephone = '22790000001'")
    assert [cli.post("/ia_image", data=dict(forme), headers=a).status_code for _ in range(3)] == [200, 200, 200]
