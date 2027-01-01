# -*- coding: utf-8 -*-
"""Sécurité d'Affiche+ : python3 -m pytest tests -q
Aucun appel extérieur : Claude est remplacé par un faux module, toute autre sortie est refusée.
Les essais marqués « rendu » lancent Chromium (un seul à la fois)."""
import io
import json
import os
import re
import struct
import sys
import tempfile
import threading
import time
import types
import urllib.request
import zlib

import pytest

os.environ.update(COMPTES_LOCAL="1", DONNEES_DIR=tempfile.mkdtemp(), PRECHAUFFAGE="0", SECRET_KEY="essai", ADMIN_CLE="cle-de-test-longue",
                  ADMIN_TELEPHONES="90 00 00 01", MCP_JETON="jeton-de-test", ANTHROPIC_API_KEY="fausse", GEMINI_API_KEY="fausse",
                  MCP_DOSSIER=tempfile.mkdtemp(), MCP_ATTENTE="100")
os.environ.pop("DATABASE_URL", None)
os.environ.pop("IA_SANS_COMPTE", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

APPELS = []


class FauxClaude:
    def __init__(self, **k):
        self.messages = self

    def create(self, **k):
        APPELS.append(k)
        bloc = types.SimpleNamespace(type="tool_use", input={"corrections": [], "alertes": [], "valeurs": {}, "statut": "s", "facebook": "f", "reponse": "ok",
                                                             "choix": [{"id": "promo", "raison": "r"}]})
        return types.SimpleNamespace(content=[bloc], usage=types.SimpleNamespace(input_tokens=1, output_tokens=1))


sys.modules["anthropic"] = types.SimpleNamespace(Anthropic=FauxClaude, BadRequestError=type("E", (Exception,), {}))


def _sortie_interdite(*a, **k):
    APPELS.append("urlopen")
    raise OSError("sortie réseau interdite pendant les essais")


urllib.request.urlopen = _sortie_interdite

import app as A  # noqa: E402
import comptes as C  # noqa: E402
import connecteur as K  # noqa: E402
import creation  # noqa: E402
import securite  # noqa: E402
import videos as V  # noqa: E402
from PIL import Image  # noqa: E402


@pytest.fixture(autouse=True)
def propre(monkeypatch):
    APPELS.clear()
    securite._registre.clear()
    C._ia_memoire.clear()
    C.requete("DELETE FROM ia_jour")
    A.RENDUS.clear()
    V.TRAVAUX.clear()
    yield


@pytest.fixture
def cli():
    return A.app.test_client()


_n = [0]


def compte(cli, tel=None, points=None):
    _n[0] += 1
    tel = tel or f"91{_n[0]:06d}"
    r = cli.post("/compte/inscription", json={"telephone": tel, "pin": "1234", "nom": "Essai"}).get_json()
    assert r["ok"], r
    uid = C.lire_jeton(r["jeton"])
    if points is not None:
        C.requete("UPDATE comptes SET points = ? WHERE id = ?", (points, uid))
    return uid, {"Authorization": "Bearer " + r["jeton"]}


def solde(uid):
    return C.charger(uid)["points"]


def png(l=40, h=30, coul="red"):
    t = io.BytesIO()
    Image.new("RGB", (l, h), coul).save(t, "PNG")
    return t.getvalue()


def png_geant(l=30000, h=30000):
    """En-tête d'une image énorme, sans les données : la décoder prendrait des gigaoctets."""
    def bloc(nom, d):
        return struct.pack(">I", len(d)) + nom + d + struct.pack(">I", zlib.crc32(nom + d))
    return b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", l, h, 8, 2, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(b"\0" * 1000)) + bloc(b"IEND", b"")


def formulaire(id_modele, **plus):
    m = A.MODELES.get(id_modele)
    return {"modele": id_modele, **{c["cle"]: c.get("exemple") or "x" for c in m["champs"]}, **plus}


# ------------------------------------------------------------------ 1. IA réservée aux comptes
def test_ia_fermee_sans_base(cli, monkeypatch):
    monkeypatch.setattr(C, "BASE_OK", False)
    for route in C.COUTS_IA:
        r = cli.post(route, json={"modele": "promo", "id": next(iter(V.VIDEOS)), "demande": "une affiche pour ma boutique", "textes": {"a": "b"}})
        assert r.status_code == 503 and r.get_json()["error"] == "Les comptes ne sont pas encore activés.", route
    assert APPELS == []
    assert cli.get("/capacites").get_json()["dictee_langues"] is False


def test_toutes_les_routes_qui_appellent_l_ia_sont_dans_le_bareme():
    """Une nouvelle route IA oubliée dans COUTS_IA fait échouer cet essai."""
    import inspect
    motif = re.compile(r"appeler_claude\(|generer_image\(|generativelanguage|verifier_textes\(|extraire_infos\(|adapter_textes\(|analyser_inspiration\(|"
                       r"consigne_ia\(|agent_ia_|_preparer\(|_travail_creation|renforce\.(transcrire|debruiter|stabiliser)|messages\.create")
    trouvees = {r.rule for r in A.app.url_map.iter_rules() if r.endpoint != "static" and not r.rule.startswith("/mcp")
                and motif.search(inspect.getsource(A.app.view_functions[r.endpoint]))}
    assert trouvees - {"/sante"} == set(C.COUTS_IA)


def test_ia_sans_compte_si_demande(cli, monkeypatch):
    monkeypatch.setattr(C, "BASE_OK", False)
    monkeypatch.setattr(C, "IA_SANS_COMPTE", True)
    r = cli.post("/legende", json={"modele": "promo", "textes": {A.MODELES["promo"]["champs"][0]["cle"]: "Soldes"}})
    assert r.status_code == 200 and len(APPELS) == 1


def test_ecran_utilisable_sans_ia(cli, monkeypatch):
    monkeypatch.setattr(C, "BASE_OK", False)
    assert cli.get("/").status_code == 200
    assert len(cli.get("/modeles").get_json()) == len(A.MODELES)
    r = cli.post("/apercu", json={"modele": "promo", "textes": {}})
    assert r.status_code == 200 and b'id="affiche"' in r.data
    assert cli.post("/montage/sans_mention").status_code == 200
    assert "if (!r.ok) throw new Error()" in cli.get("/").get_data(as_text=True)  # /verifier refusé : contrôle sans relecture


def _mcp(cli, outil, args, jeton="jeton-de-test"):
    return cli.post("/mcp", headers={"Authorization": "Bearer " + jeton},
                    json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": outil, "arguments": args}})


def test_connecteur_garde_l_ia(cli, monkeypatch):
    monkeypatch.setattr(C, "BASE_OK", False)
    monkeypatch.setattr(C, "IA_TOTAL_PAR_JOUR", 0)  # même quand le plafond des visiteurs est atteint
    r = _mcp(cli, "proposer_textes", {"demande": "affiche de promotion pour une boutique"})
    assert r.status_code == 200 and not r.get_json()["result"].get("isError"), r.get_json()
    assert len(APPELS) >= 1
    n = len(APPELS)
    assert _mcp(cli, "proposer_textes", {"demande": "affiche de promotion"}, "mauvais").status_code == 401 and len(APPELS) == n


@pytest.mark.parametrize("base", [True, False])
def test_plafond_quotidien(cli, monkeypatch, base):
    _, h = compte(cli, points=100)
    monkeypatch.setattr(C, "BASE_OK", base)
    monkeypatch.setattr(C, "IA_SANS_COMPTE", True)
    monkeypatch.setattr(C, "IA_TOTAL_PAR_JOUR", 2)
    corps = {"modele": "promo", "textes": {A.MODELES["promo"]["champs"][0]["cle"]: "Soldes"}}
    assert [cli.post("/legende", json=corps, headers=h).status_code for _ in range(4)] == [200, 200, 429, 429]
    assert len(APPELS) == 2


def test_plafond_atomique():
    C.IA_TOTAL_PAR_JOUR, avant = 10, C.IA_TOTAL_PAR_JOUR
    ok = []

    def un():
        try:
            C.compter_ia()
            ok.append(1)
        except C.PlafondIA:
            pass
    fils = [threading.Thread(target=un) for _ in range(30)]
    [f.start() for f in fils], [f.join() for f in fils]
    C.IA_TOTAL_PAR_JOUR = avant
    assert len(ok) == 10


# ------------------------------------------------------------------ 2. adresse du visiteur
def test_adresse_infalsifiable(cli, monkeypatch):
    monkeypatch.setitem(A.LIMITES_ADRESSE, "/generate", (3, 600))
    codes = [cli.post("/generate", data={"modele": "?"}, headers={"X-Forwarded-For": f"1.1.1.{i}", "CF-Connecting-IP": "9.9.9.9"}).status_code for i in range(5)]
    assert codes == [400, 400, 400, 429, 429]
    assert cli.post("/generate", data={"modele": "?"}, headers={"CF-Connecting-IP": "9.9.9.8"}).status_code == 400
    with A.app.test_request_context(headers={"X-Forwarded-For": "1.2.3.4", "CF-Connecting-IP": "9.9.9.9"}):
        assert K._ip() == "9.9.9.9" and A._appareil_du_jour()[0] == "9.9.9.9"


# ------------------------------------------------------------------ 3. /sante
def test_sante(cli, monkeypatch):
    monkeypatch.setattr(A, "rendre_png", lambda *a, **k: APPELS.append("rendu"))
    r = cli.get("/sante")
    assert r.status_code == 200 and r.get_json() == {"ok": True}
    assert cli.get("/sante?complet=1").status_code == 403
    assert APPELS == []
    monkeypatch.setattr(C, "BASE_OK", False)
    assert cli.get("/sante?complet=1", headers={"X-Admin-Cle": "non"}).status_code == 403 and APPELS == []
    r = cli.get("/sante?complet=1", headers={"X-Admin-Cle": "cle-de-test-longue"}).get_json()
    assert r["claude"].startswith("OK") and r["image"].startswith("OK") and len(APPELS) == 2


# ------------------------------------------------------------------ 4. administration
def test_administration(cli, monkeypatch):
    assert C.ADMINS == {"22790000001"}
    cle = {"X-Admin-Cle": "cle-de-test-longue"}
    _, etranger = compte(cli, "0033190000001")  # mêmes 8 derniers chiffres, autre pays
    assert cli.get("/admin/donnees", headers={**etranger, **cle}).status_code == 403
    uid, h = compte(cli, "+227 90 00 00 01")
    assert cli.get("/admin/donnees", headers=h).get_json()["code"] == "cle_admin"
    assert cli.get("/admin/donnees", headers={**h, **cle}).status_code == 200
    assert cli.get("/admin/donnees", headers=cle).status_code == 403
    client, _ = compte(cli)
    tel = C.charger(client)["telephone"]
    assert cli.post("/admin/crediter", json={"telephone": tel, "points": 5}, headers=h).status_code == 403
    assert cli.post("/admin/paiement/1", json={"action": "valider"}, headers=h).status_code == 403
    assert cli.post("/admin/crediter", json={"telephone": tel, "points": 5}, headers={**h, **cle}).status_code == 200
    assert solde(client) == 15
    monkeypatch.setattr(C, "ADMIN_CLE", "")
    assert cli.get("/admin/donnees", headers={**h, "X-Admin-Cle": ""}).status_code == 403
    assert cli.get("/admin/donnees", headers={**h, **cle}).status_code == 403
    monkeypatch.setattr(C, "ADMIN_CLE", "cle-de-test-longue")
    codes = [cli.get("/admin/donnees", headers={**h, "X-Admin-Cle": f"essai{i}"}).status_code for i in range(10)]
    assert codes == [403] * 8 + [429] * 2
    assert cli.get("/admin/donnees", headers={**h, **cle}).status_code == 429  # bloqué, même avec la bonne clé


# ------------------------------------------------------------------ 5. gabarits d'un visiteur
def perso(gabarit, id_="perso_essai", **plus):
    return {"id": id_, "nom": "Essai", "domaine": "x", "description": "x", "largeur": 1080, "hauteur": 1080, "polices": ["Poppins"],
            "couleurs": {"principale": "#112233", "accent": "#445566"}, "champs": [{"cle": "titre", "label": "Titre", "exemple": "Bonjour", "max": 40, "requis": True}],
            "photos": [{"cle": "logo", "label": "Logo", "detourer": False}], "etapes": [], "gabarit": gabarit, "perso": True, **plus}


CADRE = ('<!DOCTYPE html><html lang="fr"><head><meta charset="UTF-8">{%% import "_commun/icones.html" as ic %%}<style>{{ polices|safe }}'
         'body{width:1080px;height:1080px}#affiche{position:relative;width:1080px;height:1080px;overflow:hidden}.t{color:var(--p)}'
         ':root{--p:{{ c.principale }}}</style></head><body><div id="affiche">%s</div></body></html>')

ATTAQUES = [
    '<script>alert(1)</script>', '<scr<script></script>ipt>alert(1)</script>', '<img src=x onerror=alert(1)>', '<img/onerror=alert(1)/src=x>',
    '<svg onload=alert(1)>', '<svg><script>alert(1)</script></svg>', '<svg><style><img src=x onerror=alert(1)></style></svg>',
    '<svg><style>a{}<!--</style><img src=x onerror=alert(1)>--></style></svg>', '<math><mtext><style><img src=x onerror=alert(1)></style></mtext></math>',
    '<iframe srcdoc="<script>alert(1)</script>"></iframe>', '<iframe src="javascript:alert(1)">', '<object data="javascript:alert(1)"></object>',
    '<meta http-equiv="refresh" content="0;url=http://127.0.0.1/">', '<a href="javascript:alert(1)">x</a>', '<svg><a xlink:href="javascript:alert(1)">x</a></svg>',
    '<svg><animate attributeName=href values=javascript:alert(1) /></svg>', '<svg><use href="data:image/svg+xml,<svg onload=alert(1)>"/></svg>',
    '<form action="javascript:alert(1)"><button>x</button></form>', '<link rel=stylesheet href=http://127.0.0.1/a.css>', '<base href="http://127.0.0.1/">',
    '<div style="background:url(http://169.254.169.254/)">x</div>', '<div style="background:u\\72l(http://127.0.0.1/)">x</div>',
    '<div style="background:url(file:///etc/passwd)">x</div>', '<style>@import "http://127.0.0.1/a.css";</style>',
    '<style>@imp@font-face{}ort "http://127.0.0.1/a.css";</style>', '<style>u@charset;rl(http://127.0.0.1/)</style>',
    '<style>a{background:image-set("http://127.0.0.1/" 1x)}</style>', '<img src="http://127.0.0.1/x.png">', '<img srcset="http://127.0.0.1/x.png 1x">',
    '<video src="http://127.0.0.1/x"></video>', '<div data-arc="1" data-arc-h="<img src=x onerror=alert(1)>">x</div>', "<div data-ro='{}'>x</div>",
    "{{ '<scr' ~ 'ipt>alert(1)</scr' ~ 'ipt>' | safe }}", "{{ ('<img src=x one' ~ 'rror=alert(1)>')|safe }}",
    "{% set a = 'java' %}<a href=\"{{ a }}script:alert(1)\">x</a>", '<svg fill="url(http://127.0.0.1/)"><rect/></svg>', '<noscript><p title="</noscript><img src=x onerror=alert(1)>">',
]


def suspects(html):
    """Lit la page avec un analyseur indépendant du filtre : renvoie ce qui serait actif ou sortirait."""
    import lxml.html
    from lxml import etree
    mauvais = []
    for e in lxml.html.document_fromstring(html).iter():
        if not isinstance(e.tag, str):
            continue
        if e.tag in ("script", "iframe", "object", "embed", "form", "link", "base", "a", "animate", "foreignobject", "video"):
            mauvais.append(etree.tostring(e)[:80])
        if e.tag == "meta" and "http-equiv" in e.attrib:
            mauvais.append("meta")
        if e.tag == "style" and ("<" in (e.text or "") or re.search(r"@import|url\(\s*[\"']?(?!data:|#|\")", e.text or "", re.I)):
            mauvais.append((e.text or "")[-120:])
        for k, v in e.attrib.items():
            if k.startswith("on") or k in ("srcdoc", "srcset", "data-arc-h", "data-ro") or re.search(r"javascript:|https?:|file:", v.replace("u72l(http://127.0.0.1/)", ""), re.I):  # « u72l( » : fonction CSS inconnue, inerte
                mauvais.append((k, v[:80]))
    return mauvais


@pytest.mark.parametrize("attaque", ATTAQUES)
def test_gabarit_sans_javascript_ni_reseau(cli, attaque):
    r = cli.post("/modele_perso", json={"modele": perso(CADRE % ('<p class="t">{{ t.titre }}</p>' + attaque))})
    if r.status_code == 400:
        return  # refusé d'emblée
    # nettoyer_gabarit (premier tri) est contourné : la liste blanche doit suffire seule
    A.MODELES_PERSO["perso_essai"]["gabarit"] = CADRE % ('<p class="t">{{ t.titre }}</p>' + attaque)
    m = A.MODELES_PERSO["perso_essai"]
    html = A.html_affiche(m, {"titre": "Bonjour <b>"}, {}, m["couleurs"])
    assert "Bonjour &lt;b&gt;" in html
    assert suspects(html) == []
    assert cli.post("/apercu", json={"modele": "perso_essai", "textes": {"titre": "x"}}).status_code == 200


BOMBES = [
    "{% for a in range(100000) %}x{% endfor %}", "{% for a in range(400) %}{% for b in range(400) %}{% for c in range(400) %}x{% endfor %}{% endfor %}{% endfor %}",
    "{{ 'a' * 1000000000 }}", "{{ 9 ** 9 ** 9 }}", "{{ '%01000000000d' % 1 }}", "{{ 'a'|center(1000000000) }}", "{{ '{:1000000000}'.format(1) }}",
    "{% set a = 'aaaaaaaaaa' %}" + "{% set a = a ~ a %}" * 40 + "{{ a }}", "{% set a = 'aaaaaaaaaa' %}" + "{% set a = a + a %}" * 40 + "{{ a }}",
    "{% set a = 'aaaaaaaaaa' %}" + "{% set a = a|replace('a', 'aaaaaaaaaa') %}" * 20 + "{{ a }}",
    "{% set a = 'aaaaaaaaaa' %}" + "{% set a = a.replace('a', 'aaaaaaaaaa') %}" * 20 + "{{ a }}",
    "{% macro m() %}{{ m() }}{{ m() }}{% endmacro %}{{ m() }}", "{{ range(1000000000)|list }}", "{{ range(1000000000)|join('x') }}", "{{ lipsum(100000) }}",
    "{% for x in t.titre %}{% for y in range(400) %}" + "z" * 3000 + "{% endfor %}{% endfor %}",
    "{% for x in liste('a', 1000000000) %}x{% endfor %}", "{{ ''.__class__.__mro__ }}{{ t.titre.__class__.__subclasses__() }}",
    "{% set n = namespace(a='aaaaaaaaaa') %}{% for i in range(200) %}{% set n.a = n.a ~ n.a %}{% endfor %}",
]


@pytest.mark.parametrize("bombe", BOMBES)
def test_gabarit_borne(bombe):
    debut = time.time()
    with pytest.raises(Exception):
        creation.remplir_perso(A.gabarits_perso, bombe, t={"titre": "Bonjour"}, p={}, c={}, liste=lambda p, n, s="": range(1, n + 1), apercu=False, silhouette="", polices="")
    assert time.time() - debut < 12


def test_gabarit_normal_inchange():
    g = ("{% import '_commun/icones.html' as ic %}{% set y = 100 %}{% for i in range(1, 4) %}{% if t['s_' ~ i] %}<p style=\"top:{{ y + i * 40 }}px\">"
         "{{ loop.index }}/{{ loop.length }} {{ t['s_' ~ i]|upper }}</p>{% endif %}{% endfor %}{% for x in t.titre|mev %}[{{ x }}]{% endfor %}"
         "{% macro b(x) %}<b>{{ x }}</b>{% endmacro %}{{ b(t.titre) }}{{ ic.tel('#fff') }}{{ t.titre.split(' ')|join('-') }}")
    s = creation.remplir_perso(A.gabarits_perso, g, t={"titre": "un *deux*", "s_1": "a", "s_3": "c&"}, p={}, c={}, apercu=False)
    assert '<p style="top:140px">1/3 A</p><p style="top:220px">3/3 C&amp;</p>[un ][deux][]<b>un *deux*</b><svg' in s and s.endswith("un-*deux*")


def test_decor_du_gabarit_garde():
    g = CADRE % ('<svg viewBox="0 0 10 10"><defs><linearGradient id="g"><stop offset="0" stop-color="#fff"/></linearGradient></defs>'
                 '<rect fill="url(#g)" width="10" height="10"/></svg><div style="background-image:url(\'data:image/svg+xml;utf8,<svg xmlns=%22a%22 d=%22M(1)%22/>\')"></div>'
                 "{% if p.logo %}<img src=\"{{ p.logo }}\">{% endif %}{{ ic.photo(p.logo, 'k', '', apercu, silhouette) }}")
    m = perso(g)
    h = A.html_affiche(m, {"titre": "x"}, {"logo": "data:image/png;base64,AAAA"}, m["couleurs"])
    assert h.count("data:image/png;base64,AAAA") == 2 and 'fill="url(#g)"' in h and "M(1)" in h and "lineargradient" in h
    assert "__PHOTO_logo__" in A.html_affiche(m, {"titre": "x"}, {"logo": "__PHOTO_logo__"}, m["couleurs"], apercu=True)


def test_couleurs_de_l_apercu_controlees(cli):
    r = cli.post("/apercu", json={"modele": "promo", "couleurs": {"principale": "red;} body{background:url(http://x)", "accent": "#ABCDEF"}})
    assert r.status_code == 200 and b"http://x" not in r.data and b"#ABCDEF" in r.data
    assert cli.post("/apercu", json={"modele": "promo", "couleurs": "abc"}).status_code == 200


# ------------------------------------------------------------------ 6. déni de service
def test_image_geante_refusee_avant_decodage(cli, monkeypatch):
    def interdit(self, *a, **k):
        raise AssertionError("décodage")
    monkeypatch.setattr("PIL.PngImagePlugin.PngImageFile.load_prepare", interdit)
    g = png_geant(9000, 9000)
    with pytest.raises(ValueError):
        securite.ouvrir_image(io.BytesIO(g))
    with pytest.raises(ValueError):
        securite.ouvrir_image(io.BytesIO(png_geant()))
    _, h = compte(cli, points=50)
    f = lambda: (io.BytesIO(g), "a.png")
    assert cli.post("/convertir", data={"image": f()}).status_code == 415
    assert "trop grande" in cli.post("/retoucher", data={"image": f()}).get_json()["error"]
    assert "trop grande" in cli.post("/effacer", data={"image": f()}).get_json()["error"]
    assert cli.post("/creer_modele", data={"affiche": f()}, headers=h).status_code == 415
    assert cli.post("/inspirer", data={"affiche": f()}, headers=h).status_code == 500
    assert cli.post("/partage", data={"image": f()}).status_code == 303
    cle = next(p["cle"] for p in A.MODELES["promo"]["photos"])
    uid, h = compte(cli, points=50)
    r = cli.post("/generate", data=formulaire("promo", payer="1", **{cle: f()}), headers=h)
    assert r.status_code == 400 and r.get_json()["error"] == "Image trop grande." and solde(uid) == 50


def test_grande_photo_de_telephone_acceptee():
    t = io.BytesIO()
    Image.new("RGB", (12000, 9000), "blue").save(t, "JPEG")  # 108 millions de points
    im = securite.ouvrir_image(io.BytesIO(t.getvalue()))
    assert im.size == (3000, 2250) and im.convert("RGB").getpixel((5, 5))[2] > 200


def test_file_de_videos_bornee(cli, monkeypatch):
    monkeypatch.setattr(V, "_travail", lambda *a: None)
    monkeypatch.setattr(V, "FILE_MAX", 2)
    uid, h = compte(cli, points=500)
    corps = {"id": next(iter(V.VIDEOS))}
    assert [cli.post("/video/fabriquer", json=corps, headers=h).status_code for _ in range(4)] == [200, 200, 503, 503]
    assert solde(uid) == 500 - 2 * V.POINTS_VIDEO
    V.TRAVAUX.clear()
    uid, h = compte(cli, points=5)
    assert cli.post("/video/fabriquer", json=corps, headers=h).status_code == 402 and not V.TRAVAUX


def test_file_des_affiches_bornee(cli, monkeypatch):
    monkeypatch.setattr(A, "_rendu_affiche", lambda *a: None)
    monkeypatch.setattr(A, "RENDUS_MAX", 2)
    uid, h = compte(cli, points=100)
    assert [cli.post("/generate", data=formulaire("promo", payer="1", affiche_id=f"id{i}"), headers=h).status_code for i in range(3)] == [200, 200, 503]
    assert solde(uid) == 60


# ------------------------------------------------------------------ 7. débit
def test_identifiant_lie_au_modele(cli, monkeypatch):
    monkeypatch.setattr(A, "_rendu_affiche", lambda *a: None)
    uid, h = compte(cli, points=200)
    creer = lambda m, i="affiche-1": cli.post("/generate", data=formulaire(m, payer="1", affiche_id=i), headers=h).status_code
    autre = next(m for m in A.MODELES if m != "promo")
    assert creer("promo") == 200 and solde(uid) == 180
    assert creer("promo") == 200 and solde(uid) == 180   # correction : gratuite
    assert creer(autre) == 200 and solde(uid) == 160     # autre modèle : nouveau débit
    assert creer("promo", "affiche-2") == 200 and solde(uid) == 140
    C.requete("UPDATE mouvements SET quand = quand - 90000 WHERE compte = ?", (uid,))
    assert creer("promo") == 200 and solde(uid) == 120   # après 24 h
    # modèle du client remplacé sous le même identifiant
    for texte, attendu in (("a", 100), ("a", 100), ("b", 80)):
        assert cli.post("/modele_perso", json={"modele": perso(CADRE % texte)}).status_code == 200
        assert creer("perso_essai", "affiche-3") == 200 and solde(uid) == attendu


def test_affiche_payee_avant_la_mise_a_jour(cli):
    uid, _ = compte(cli, points=100)
    C.debiter(uid, 20, C.motif_affiche(A.MODELES["promo"]), "affiche:vieux")
    assert C.deja_payee(uid, "vieux", A.MODELES["promo"])
    assert not C.deja_payee(uid, "vieux", next(m for k, m in A.MODELES.items() if k != "promo"))


def test_creation_ratee_remboursee_puis_repayee(cli, monkeypatch):
    def rate(*a, **k):
        raise RuntimeError("raté")
    monkeypatch.setattr(A, "rendre_png", rate)
    uid, h = compte(cli, points=100)
    r = cli.post("/generate", data=formulaire("promo", payer="1", affiche_id="ratee-1"), headers=h).get_json()
    for _ in range(100):
        if A.RENDUS[r["travail"]]["etat"] != "en_cours":
            break
        time.sleep(.05)
    assert solde(uid) == 100 and not C.deja_payee(uid, "ratee-1", A.MODELES["promo"])
    assert "ref" not in cli.get("/rendu/" + r["travail"]).get_json()


def test_reference_de_paiement_unique(cli):
    uid, h = compte(cli)
    _, h2 = compte(cli)
    achat = lambda ref, h: cli.post("/compte/achat", json={"pack": "pro", "operateur": "Airtel Money", "reference": ref}, headers=h).status_code
    assert achat("CI251211.1532.A12345", h) == 200
    for ref in ("CI251211.1532.A12345", "ci251211 1532 a12345", " CI251211-1532-A12345. ", "ＣＩ251211.1532.A12345"):
        assert achat(ref, h2) == 409, ref
    assert achat("....", h2) == 400
    with pytest.raises(Exception):  # l'index refuse aussi une écriture directe
        C.requete("INSERT INTO paiements (compte, quand, pack, montant, reference, ref_norm) VALUES (1, 1, 'pro', 1, 'x', 'CI2512111532A12345')")
    C.requete("UPDATE paiements SET statut = 'refuse' WHERE compte = ?", (uid,))
    assert achat("CI251211.1532.A12345", h2) == 200


def test_base_existante_avec_doublons_migree(tmp_path, monkeypatch):
    import sqlite3
    cx = sqlite3.connect(tmp_path / "vieille.db", check_same_thread=False)
    cx.execute("CREATE TABLE paiements (id INTEGER PRIMARY KEY, compte INTEGER, quand BIGINT, pack TEXT, montant INTEGER, operateur TEXT, reference TEXT, statut TEXT DEFAULT 'attente', traite BIGINT, par TEXT)")
    cx.executemany("INSERT INTO paiements (compte, quand, pack, montant, reference, statut) VALUES (1, 1, 'pro', 1, ?, ?)",
                   [("AB-12", "valide"), ("ab12", "valide"), ("AB12", "refuse"), ("CD34", "attente")])
    cx.commit()
    monkeypatch.setattr(C, "_sqlite", cx)
    C._creer_tables()
    C._creer_tables()  # second démarrage
    assert [x[0] for x in C.requete("SELECT ref_norm FROM paiements ORDER BY id", tous=True)] == ["AB12", None, "AB12", "CD34"]
    assert C.requete("SELECT COUNT(*) FROM sqlite_master WHERE name = 'paiements_ref'", un=True)[0] == 1


# ------------------------------------------------------------------ 8. en-têtes
def test_entetes(cli):
    h = cli.get("/", headers={"X-Forwarded-Proto": "https"}).headers
    assert h["X-Content-Type-Options"] == "nosniff" and h["X-Frame-Options"] == "SAMEORIGIN" and "frame-ancestors 'self'" in h["Content-Security-Policy"]
    assert "max-age" in h["Strict-Transport-Security"] and h["Referrer-Policy"]
    assert "Strict-Transport-Security" not in cli.get("/").headers


# ------------------------------------------------------------------ 9. suppression du compte
def test_suppression_du_compte(cli):
    uid, h = compte(cli, points=100)
    temoin, ht = compte(cli)
    for hh in (h, ht):
        for pid in ("projet-1234", C.KIT):
            assert cli.put(f"/projets/{pid}?quand=1", data=b"PK essai", headers=hh).get_json()["ok"]
    assert cli.post("/compte/achat", json={"pack": "pro", "operateur": "Nita", "reference": "SUP-0001"}, headers=h).status_code == 200
    suppr = lambda pin, h=h: cli.post("/compte/supprimer", json={"pin": pin}, headers=h)
    assert suppr("1234", {}).status_code == 401
    assert suppr("9999").status_code == 401 and C.charger(uid)
    assert suppr("1234").status_code == 409  # paiement en attente
    C.requete("UPDATE paiements SET statut = 'valide', par = '22790000001' WHERE compte = ?", (uid,))
    assert suppr("1234").status_code == 200
    for table in ("projets", "mouvements", "paiements", "videos_travaux"):
        assert C.requete(f"SELECT COUNT(*) FROM {table} WHERE compte = ?", (uid,), un=True)[0] == 0, table
    assert C.charger(uid) is None
    assert C.requete("SELECT compte, par, montant FROM paiements WHERE ref_norm = 'SUP0001'", un=True) == (0, None, 16000)
    assert cli.get("/compte", headers=h).get_json()["compte"] is None  # l'ancien jeton ne vaut plus rien
    assert C.requete("SELECT COUNT(*) FROM projets WHERE compte = ?", (temoin,), un=True)[0] == 2
    C.crediter(uid, 40, "Remboursement tardif")
    assert C.requete("SELECT COUNT(*) FROM mouvements WHERE compte = ?", (uid,), un=True)[0] == 0


def test_suppression_essais_limites(cli):
    uid, h = compte(cli)
    codes = [cli.post("/compte/supprimer", json={"pin": "0000"}, headers=h).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429] and cli.post("/compte/supprimer", json={"pin": "1234"}, headers=h).status_code == 429 and C.charger(uid)


# ------------------------------------------------------------------ rendu réel (Chromium)
def _attendre(cli, travail):
    for _ in range(600):
        j = cli.get("/rendu/" + travail).get_json()
        if j["etat"] != "en_cours":
            return j
        time.sleep(.2)


@pytest.mark.parametrize("modele", ["promo", "commerce", "voeux"])
def test_rendu_generate(cli, monkeypatch, modele):
    monkeypatch.setattr(C, "BASE_OK", False)
    cle = next((p["cle"] for p in A.MODELES[modele]["photos"]), None)
    photo = {cle: (io.BytesIO(png(400, 300)), "p.png")} if cle else {}
    r = cli.post("/generate", data=formulaire(modele, **photo))
    assert r.status_code == 200, r.get_json()
    j = _attendre(cli, r.get_json()["travail"])
    assert j["etat"] == "fini", j
    chemin = os.path.join(A.RACINE, j["url"].lstrip("/"))
    with Image.open(chemin) as im:
        assert im.size == (A.MODELES[modele]["largeur"] * 2, A.MODELES[modele]["hauteur"] * 2)
        assert len(im.convert("RGB").resize((60, 60)).getcolors(3600)) > 50
    os.unlink(chemin)


def test_rendu_modele_du_client(cli, monkeypatch):
    monkeypatch.setattr(C, "BASE_OK", False)
    assert cli.post("/modele_perso", json={"modele": perso(CADRE % '<div class="t" style="font-size:90px;background:#ff0000;height:500px">{{ t.titre }}</div>')}).status_code == 200
    # avec des retouches : notre propre script doit continuer de s'exécuter sous la CSP
    r = cli.post("/generate", data={"modele": "perso_essai", "titre": "Bonjour", "retouches": json.dumps({"@fond": {"f": "#00FF00"}, "div.t:0": {"f": "#0000FF"}})})
    j = _attendre(cli, r.get_json()["travail"])
    assert j["etat"] == "fini", j
    chemin = os.path.join(A.RACINE, j["url"].lstrip("/"))
    with Image.open(chemin) as im:
        haut, bas = im.getpixel((2000, 900)), im.getpixel((1000, 2000))
    os.unlink(chemin)
    assert haut[2] > 240 and haut[0] < 15 and bas[1] > 240 and bas[0] < 15, (haut, bas)


def test_attaques_dans_un_vrai_navigateur():
    """Pages de l'aperçu (sans la CSP du rendu), ouvertes dans Chromium : aucune attaque ne s'exécute ni ne sort."""
    from playwright.sync_api import sync_playwright
    alertes, sorties = [], []

    def tout():
        with sync_playwright() as pw:
            nav = pw.chromium.launch(args=["--no-sandbox"])
            page = nav.new_page()
            page.on("dialog", lambda d: (alertes.append(d.message), d.dismiss()))
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(("data:", "about:")) else (sorties.append(r.request.url), r.abort()))
            page.set_content("<script>alert('temoin')</script>")
            for a in ATTAQUES:
                m = perso(CADRE % a)
                html = A.html_affiche(m, {"titre": "x"}, {}, m["couleurs"], apercu=True)
                html = A.appliquer_retouches(html, {}, toujours=True)
                page.set_content(html, wait_until="load")
                page.wait_for_timeout(30)
            nav.close()
    f = threading.Thread(target=tout)
    f.start(), f.join()
    assert alertes == ["temoin"] and sorties == []


def test_navigateur_isole_et_chien_de_garde(monkeypatch, tmp_path):
    """Même si du code s'exécutait dans la page : aucune sortie (fetch, image, WebSocket, fenêtre), et une page bloquée est tuée."""
    import http.server
    recus = []

    class S(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            recus.append(self.path)
            self.send_response(200), self.end_headers()

        def log_message(self, *a):
            pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), S)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    u = f"127.0.0.1:{s.server_port}"
    page = f"""<html><body><div id="affiche" style="width:100px;height:100px">x</div><img src="http://{u}/img"><script>
      try{{fetch('http://{u}/fetch',{{mode:'no-cors'}}).catch(()=>0)}}catch(e){{}} try{{new WebSocket('ws://{u}/ws')}}catch(e){{}}
      try{{window.open('http://{u}/popup')}}catch(e){{}} try{{navigator.sendBeacon('http://{u}/beacon')}}catch(e){{}}
      try{{var f=document.createElement('iframe');f.src='file:///etc/passwd';document.body.append(f)}}catch(e){{}}</script></body></html>"""
    A.rendre_png(page, 100, 100, str(tmp_path / "a.jpg"), 1)
    time.sleep(1)
    assert recus == [] and (tmp_path / "a.jpg").exists()
    monkeypatch.setattr(securite, "RENDU_MAX_S", 6)
    debut = time.time()
    with pytest.raises(Exception):
        A.rendre_png("<html><body><div id=affiche>x</div><script>document.fonts.ready.then(()=>{while(1);})</script></body></html>", 100, 100, str(tmp_path / "b.jpg"), 1)
    assert time.time() - debut < 20
    monkeypatch.setattr(securite, "RENDU_MAX_S", 120)
    A.rendre_png('<html><body><div id="affiche" style="width:100px;height:100px">x</div></body></html>', 100, 100, str(tmp_path / "c.jpg"), 1)
    assert (tmp_path / "c.jpg").exists()
    with pytest.raises(Exception):  # affiche démesurée
        A.rendre_png('<html><body><div id="affiche" style="width:90000px;height:90000px">x</div></body></html>', 100, 100, str(tmp_path / "d.jpg"), 1)


def test_connecteur_cree_une_affiche(cli, monkeypatch):
    monkeypatch.setattr(C, "BASE_OK", False)
    m = A.MODELES["promo"]
    r = _mcp(cli, "creer_affiche", {"id_modele": "promo", "textes": {c["cle"]: c["exemple"] for c in m["champs"]}}).get_json()["result"]
    assert not r.get("isError") and r["structuredContent"].get("elements") is not None, str(r)[:500]
    r = _mcp(cli, "composer_affiche_libre", {"format": "carre", "html": "<style>.a{color:#fff;background:linear-gradient(red,blue);height:900px}</style><div class='a'>Bonjour</div>"}).get_json()["result"]
    assert not r.get("isError"), str(r)[:500]


# ---------------------------------------------------------------- mémoire : un seul navigateur, encodage après la capture
def _travail(m, cle):
    m = dict(m, duree=2)
    fmt, m["largeur"], m["hauteur"] = V.lire_format(m, None)
    textes = {z["cle"]: "Essai" for z in m.get("zones", m.get("champs", []))}
    html = V.html_video(m, textes, {}, V.lire_couleurs(m, None), fmt=fmt, options=V.lire_options(m, None))
    V.TRAVAUX[cle] = {"etat": "attente", "avance": 0, "debut": 0, "debit": None}
    return threading.Thread(target=V._travail, args=(cle, m, html))


def test_affiche_pendant_une_video(tmp_path):
    lancements = []
    r = A.rendeur()
    origine = r._lancer
    r._lancer = lambda pw: lancements.append(1) or origine(pw)
    fil = _travail(V.VIDEOS["explication_texte"], "essai")
    fil.start()
    png = tmp_path / "a.png"
    A.rendre_png('<div id="affiche" style="width:100px;height:100px;background:red"></div>', 100, 100, str(png))
    fil.join(120)
    r._lancer = origine
    job = V.TRAVAUX.pop("essai")
    assert png.exists() and job["etat"] == "fini", job
    chemin = os.path.join(V.RACINE, job["url"].lstrip("/"))
    assert os.path.getsize(chemin) > 5000 and not os.path.exists(chemin + ".images")
    os.unlink(chemin)
    assert len(lancements) <= 1


def test_video_en_erreur_ne_bloque_pas_les_affiches(tmp_path):
    fil = _travail(V.VIDEOS["explication_texte"], "ratee")
    fil._args = ("ratee", fil._args[1], "<html></html>")  # page sans animation : la capture échoue
    fil.start()
    fil.join(60)
    assert V.TRAVAUX.pop("ratee")["etat"] == "erreur"
    png = tmp_path / "b.png"
    A.rendre_png('<div id="affiche" style="width:100px;height:100px"></div>', 100, 100, str(png))
    assert png.exists()


# ---------------------------------------------------------------- agent contenu (agent.py)
import agent as AGT  # noqa: E402

REGLES = {"nom": "Al Baraka", "activite": "Vente de pagnes et couture", "offres": "Pagne wax 12 000 F\nCouture dès 5 000 F", "contact": "+227 90 00 00 00",
          "semaine": ["texte", "affiche", "video", "texte", "affiche", "video", "texte"], "mots_interdits": "soldes, Pas cher"}


def _faux_agent(monkeypatch, whatsapp="Wax à 12 000 F, au 90 00 00 00", facebook="Couture dès 5 000 F"):
    recus = []

    def faux(consignes, contenu, outil, **k):
        recus.append((outil["name"], consignes, contenu))
        n = outil["name"]
        if n == "programme":
            return {"contenus": [{"creneau": x["creneau"], "sujet": f"Sujet {x['type']}", "message": "Pagne à 12 000 F, -40 % samedi", "raison": "r", "modele": "promo", "video": "lancement_produit"}
                                 for x in json.loads(contenu)["creneaux"]] + [{"creneau": 99, "sujet": "hors", "message": "", "raison": ""}, "illisible"]}
        if n == "publication":
            return {"whatsapp": whatsapp, "facebook": facebook, "a_completer": ["Adresse"]}
        if n == "adaptation":
            return {"compris": "c", "valeurs": {c["cle"]: ("-70 %" if i == 0 else "Pagne wax") for i, c in enumerate(A.MODELES["promo"]["champs"])}, "a_completer": [], "photos": []}
        return {"textes": {"titre_1": "Un pagne *très* beau et long à couper", "titre_2": "WAX", "point_1": "Livré en 48 h", "telephone": "+227 90 00 00 00", "prix": "9 999 F"}}
    monkeypatch.setattr(A, "appeler_claude", faux)
    return recus


@pytest.fixture
def agent_ouvert(monkeypatch):
    monkeypatch.setattr(AGT, "ACTIF", True)
    monkeypatch.setattr(AGT, "POUR_TOUS", True)


def _semaine_prochaine():
    import datetime
    return (AGT.aujourdhui() + datetime.timedelta(days=7)).isoformat()


def test_agent_ferme_par_defaut(cli):
    uid, h = compte(cli)
    assert cli.get("/agent", headers=h).status_code == 404 and cli.get("/capacites").get_json()["agent"] is False


def test_agent_demande_un_compte_et_des_regles(cli, agent_ouvert, monkeypatch):
    recus = _faux_agent(monkeypatch)
    assert cli.get("/agent").status_code == 401 and cli.put("/agent/regles", json=REGLES).status_code == 401
    uid, h = compte(cli, points=50)
    assert cli.post("/agent/programme", json={}, headers=h).get_json()["code"] == "regles" and solde(uid) == 50
    for faux in ({}, {**REGLES, "nom": ""}, {**REGLES, "activite": "x"}, {**REGLES, "semaine": []}, {**REGLES, "semaine": ["autre"]}):
        assert cli.put("/agent/regles", json=faux, headers=h).status_code == 400
    r = cli.put("/agent/regles", json={**REGLES, "ton": "méchant", "heure": "99:99", "offres": "x" * 9000, "retenues": ["a" * 500] * 40, "admin": True}, headers=h).get_json()["regles"]
    assert r["ton"] == "chaleureux" and r["heure"] == "10:00" and len(r["offres"]) == 1500 and len(r["retenues"]) == 12 and "admin" not in r
    assert recus == []


def test_agent_parcours_et_points(cli, agent_ouvert, monkeypatch):
    _faux_agent(monkeypatch, facebook="Couture dès 5 000 F, 15 ans d'expérience, pas cher")
    uid, h = compte(cli, points=60)
    cli.put("/agent/regles", json=REGLES, headers=h)
    r = cli.post("/agent/programme", json={"semaine": _semaine_prochaine()}, headers=h).get_json()
    assert [c["type"] for c in sorted(r["contenus"], key=lambda c: c["jour"])] == REGLES["semaine"] and solde(uid) == 58
    assert all("40" not in c["message"] and "12 000" in c["message"] for c in r["contenus"])  # remise inventée retirée, prix du client gardé
    par = {c["type"]: c for c in r["contenus"]}
    # texte : chiffre inventé retiré, validation refusée tant qu'il manque quelque chose
    c = cli.post("/agent/texte", json={"id": par["texte"]["id"]}, headers=h).get_json()["contenu"]
    assert solde(uid) == 57 and AGT.TROU in c["facebook"] and c["whatsapp"] == "Wax à 12 000 F, au 90 00 00 00" and c["statut"] == "pret"
    assert any("Pas cher" in a for a in c["alertes"])
    u = "/agent/contenu/" + c["id"]
    assert cli.patch(u, json={"statut": "valide"}, headers=h).status_code == 409
    assert cli.patch(u, json={"facebook": "Couture dès 5 000 F", "statut": "valide"}, headers=h).get_json()["contenu"]["statut"] == "valide"
    # déjà prêt, mauvais type : ni appel, ni débit
    assert cli.post("/agent/texte", json={"id": c["id"]}, headers=h).status_code == 409
    assert cli.post("/agent/texte", json={"id": par["video"]["id"]}, headers=h).status_code == 409 and solde(uid) == 57
    a = cli.post("/agent/affiche", json={"id": par["affiche"]["id"]}, headers=h).get_json()["contenu"]
    premier = A.MODELES["promo"]["champs"][0]
    assert premier["cle"] not in a["affiche"]["valeurs"] and premier["label"] in a["a_completer"] and solde(uid) == 54
    v = cli.post("/agent/video", json={"id": par["video"]["id"]}, headers=h).get_json()["contenu"]["video_textes"]
    assert v["titre_1"] == "Un pagne très" and v["point_1"] == "" and v["prix"] == "" and v["telephone"] and solde(uid) == 51
    # nouveau programme : ce qui est préparé reste
    r = cli.post("/agent/programme", json={"semaine": _semaine_prochaine()}, headers=h).get_json()["contenus"]
    assert {c["id"], a["id"]} <= {x["id"] for x in r} and len({x["jour"] for x in r}) == len(r) == 7


def test_agent_correction_retenue(cli, agent_ouvert, monkeypatch):
    recus = _faux_agent(monkeypatch)
    uid, h = compte(cli, points=20)
    cli.put("/agent/regles", json=REGLES, headers=h)
    c = cli.post("/agent/suite", json={"modele": "promo", "textes": {"titre": "Promo -25 %", "prix": "9 000 F"}}, headers=h).get_json()["contenu"]
    assert solde(uid) == 17 and c["type"] == "video" and c["statut"] == "pret"
    r = cli.post("/agent/corriger", json={"id": c["id"], "demande": "toujours vouvoyer", "retenir": True}, headers=h).get_json()
    assert r["regles"]["retenues"] == ["toujours vouvoyer"] and solde(uid) == 16
    cli.post("/agent/programme", json={"semaine": _semaine_prochaine()}, headers=h)
    assert "toujours vouvoyer" in recus[-1][2]


def test_agent_echec_sans_debit(cli, agent_ouvert, monkeypatch):
    uid, h = compte(cli, points=20)
    cli.put("/agent/regles", json=REGLES, headers=h)
    monkeypatch.setattr(A, "appeler_claude", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("secret interne")))
    r = cli.post("/agent/programme", json={"semaine": _semaine_prochaine()}, headers=h)
    assert r.status_code == 500 and "secret" not in r.get_data(as_text=True) and solde(uid) == 20
    _faux_agent(monkeypatch)
    pauvre, h2 = compte(cli, points=1)
    cli.put("/agent/regles", json=REGLES, headers=h2)
    assert cli.post("/agent/programme", json={}, headers=h2).status_code == 402
    assert not AGT._en_cours


def test_agent_contenus_cloisonnes_et_effaces(cli, agent_ouvert, monkeypatch):
    _faux_agent(monkeypatch)
    uid, h = compte(cli, points=30)
    autre, h2 = compte(cli, points=30)
    for x in (h, h2):
        cli.put("/agent/regles", json=REGLES, headers=x)
    cid = cli.post("/agent/programme", json={"semaine": _semaine_prochaine()}, headers=h).get_json()["contenus"][0]["id"]
    for r in (cli.patch("/agent/contenu/" + cid, json={"sujet": "volé"}, headers=h2), cli.delete("/agent/contenu/" + cid, headers=h2), cli.post("/agent/texte", json={"id": cid}, headers=h2),
              cli.post("/agent/corriger", json={"id": cid, "demande": "changer"}, headers=h2)):
        assert r.status_code == 404
    AGT.garder_contenu(autre, {"id": cid, "jour": "2027-01-01", "type": "texte", "statut": "pret", "sujet": "écrasé"})
    assert AGT.contenu_de(uid, cid)["sujet"].startswith("Sujet") and AGT.contenu_de(autre, cid) is None and cli.get("/agent", headers=h2).get_json()["contenus"] == []
    assert cli.post("/compte/supprimer", json={"pin": "1234"}, headers=h).get_json()["ok"]
    assert C.requete("SELECT COUNT(*) FROM agent_contenus WHERE compte = ?", (uid,), un=True)[0] == 0 and AGT.regles_de(uid) is None and AGT.regles_de(autre)


def test_agent_une_preparation_a_la_fois():
    with AGT._Seul("x") as a, AGT._Seul("x") as b:
        assert a and not b
    assert not AGT._en_cours


@pytest.mark.parametrize("texte,attendu", [
    ("Au 91 87 04 34 ou +22791870434", None), ("12.000 F le pagne", None), ("12000F", None), ("3 raisons, 2027", None), ("Prix : 15 000 F", ["15 000"]),
    ("-5 % ce soir", ["5"]), ("Livré en 24h", ["24"]), ("Tel 96 00 00 01", ["96 00 00 01"]), ("+20 pagnes vendus", ["20"])])
def test_agent_aucun_chiffre_invente(texte, attendu, monkeypatch):
    import datetime
    monkeypatch.setattr(AGT, "aujourdhui", lambda: datetime.date(2027, 1, 1))
    r = AGT.lire_regles({**REGLES, "contact": "+227 91 87 04 34"})
    assert AGT.garder_faits(texte, AGT.sources_de(r))[1] == (attendu or [])


def test_agent_reserve_au_proprietaire(cli, monkeypatch):
    """AGENT_CONTENU=1 : seuls le propriétaire et les numéros invités ; les autres ne voient rien."""
    recus = _faux_agent(monkeypatch)
    monkeypatch.setattr(AGT, "ACTIF", True)
    monkeypatch.setattr(AGT, "INVITES", {"22793000009"})
    C.requete("DELETE FROM comptes WHERE telephone IN ('22790000001', '22793000009')")
    moi, h = compte(cli, "90 00 00 01", 20)
    invite, h2 = compte(cli, "93000009", 20)
    autre, h3 = compte(cli, points=20)
    assert cli.get("/capacites").get_json()["agent"] is False and cli.get("/agent").status_code == 404
    assert [cli.get("/compte", headers=x).get_json()["compte"]["agent"] for x in (h, h2, h3)] == [True, True, False]
    assert [cli.get("/agent", headers=x).status_code for x in (h, h2, h3)] == [200, 200, 404]
    assert cli.put("/agent/regles", json=REGLES, headers=h3).status_code == 404 and cli.post("/agent/programme", json={}, headers=h3).status_code == 404
    assert solde(autre) == 20 and recus == []
