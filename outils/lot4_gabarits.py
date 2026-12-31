"""Gabarits HTML du lot 4 (voir gen_modeles_lot4.py)."""
import re

TETE = """<!DOCTYPE html>
<html lang="fr"><head><meta charset="UTF-8">
<style>
{{ polices|safe }}
:root { --p: {{ c.principale }}; --a: {{ c.accent }}; }
{% import "_commun/studio.html" as s %}{% import "_commun/kit.html" as k %}{{ s.base() }}
#affiche .mv { font-weight: 800; }
"""


def page(css, corps):
    return TETE + css + "\n</style></head>\n<body>\n<div id=\"affiche\">\n" + corps + "\n</div>\n</body></html>\n"


G = {}

G["vitrine_vignettes"] = page("""
#affiche { background: linear-gradient(170deg, #FFF 45%, color-mix(in srgb, var(--a) 16%, #FFF)); color: #2A0A40; }
.h1 { left: 56px; width: 600px; height: 98px; font: 900 80px 'Playfair Display'; white-space: nowrap; }
.item { display: flex; align-items: center; gap: 16px; height: 68px; font-size: 32px; font-weight: 600; color: #fff; }
.item i { flex: none; width: 34px; height: 34px; border-radius: 50%; background: #fff; color: var(--p); display: flex; align-items: center; justify-content: center; }
""", """
  <div class="a" style="right:-90px;top:-120px;width:640px;height:860px;border-radius:0 0 50% 50%;background:linear-gradient(160deg,color-mix(in srgb,var(--a) 30%,#fff),color-mix(in srgb,var(--a) 8%,#fff))"></div>
  {{ s.perso(p, 'modele_photo', 'right:-10px;top:40px;width:540px;height:740px', apercu, c.principale) }}
  <div class="a" style="left:56px;top:48px;width:460px;height:110px;display:flex;align-items:center;gap:18px">
    {% if p.logo %}<img src="{{ p.logo }}" style="max-height:104px;max-width:120px">{% endif %}
    <div style="min-width:0"><div class="fit un" style="width:330px;height:66px;font:900 50px 'Playfair Display';color:var(--p)">{{ t.nom }}</div>
    <div class="fit un" style="width:330px;height:30px;font-size:19px;letter-spacing:.26em;text-transform:uppercase;font-weight:600">{{ t.genre }}</div></div>
  </div>
  <div class="a h1 fit" style="top:200px">{{ t.titre_1 }}</div>
  <div class="a h1 fit" style="top:294px;color:var(--p)">{{ t.titre_2 }}</div>
  <div class="a h1 fit" style="top:388px">{{ t.titre_3 }}</div>
  <div class="a fit" style="left:60px;top:510px;width:470px;height:96px;font-size:29px;line-height:1.45">{{ t.sous_titre }}</div>
  <div class="a" style="left:0;top:640px;width:510px;padding:30px 30px 30px 56px;border-radius:0 44px 44px 0;background:linear-gradient(150deg,var(--p),color-mix(in srgb,var(--p) 65%,var(--a)));box-shadow:0 26px 44px -18px rgba(40,0,70,.45)">
    {% for i in liste('art_', 5) %}{% if t['art_%d' % i] %}<div class="item"><i>{{ s.ico('envoi', 18, 'currentColor', 2.6) }}</i><span class="fit un" style="flex:1">{{ t['art_%d' % i] }}</span></div>{% endif %}{% endfor %}
  </div>
  {% for i in range(1, 5) %}{{ s.photo(p, 'photo_%d' % i, 'left:%dpx;top:%dpx;width:232px;height:232px;border-radius:30px;border:7px solid #fff;box-shadow:0 18px 30px -14px rgba(40,0,70,.4)' % (540 + ((i-1) % 2) * 250, 730 + ((i-1) // 2) * 250), apercu) }}{% endfor %}
  <div class="a" style="left:0;top:1236px;width:1080px;height:114px;background:var(--p);color:#fff;display:flex;align-items:center;justify-content:space-between;padding:0 56px;gap:30px">
    <div style="display:flex;align-items:center;gap:14px;font-size:32px;font-weight:700">{{ s.ico('tel', 36, '#fff') }}<span class="fit un" style="width:390px;height:42px">{{ t.telephone }}</span></div>
    <div style="display:flex;align-items:center;gap:14px;font-size:28px">{{ s.ico('lieu', 36, '#fff') }}<span class="fit un" style="width:390px;height:38px">{{ t.adresse }}</span></div>
  </div>""")

G["colonne_chaussures"] = page("""
#affiche { background: #FBF6F0; color: #24150C; }
.nom { left: 54px; width: 620px; height: 180px; font: 900 164px 'Montserrat'; line-height: 1.05; white-space: nowrap; letter-spacing: -.02em; }
.li { display: flex; align-items: center; gap: 16px; height: 54px; font-size: 27px; font-weight: 600; }
.li i { flex: none; width: 15px; height: 15px; transform: rotate(45deg); background: var(--a); }
""", """
  <div class="a" style="right:0;top:0;width:356px;height:1190px;background:linear-gradient(180deg,var(--p),color-mix(in srgb,var(--p) 65%,#000))"></div>
  {% for i in range(1, 4) %}{{ s.photo(p, 'photo_%d' % i, 'left:756px;top:%dpx;width:292px;height:350px;border-radius:26px;border:6px solid rgba(255,255,255,.92)' % (32 + (i-1) * 382), apercu) }}{% endfor %}
  <div class="a nom fit" style="top:70px"><span style="line-height:1">{{ t.nom_1 }}</span></div>
  <div class="a nom fit acc" style="top:232px"><span style="line-height:1">{{ t.nom_2 }}</span></div>
  <div class="a" style="left:60px;top:436px;width:10px;height:104px;background:var(--a)"></div>
  <div class="a fit" style="left:92px;top:438px;width:540px;height:104px;font-size:33px;font-weight:600;line-height:1.5">{{ t.slogan }}</div>
  <div class="a" style="left:56px;top:584px;width:660px;border-radius:30px;background:#fff;box-shadow:0 26px 44px -22px rgba(80,40,10,.4);padding:0 0 22px">
    <div style="display:inline-block;margin:-4px 0 14px 30px;padding:14px 30px;border-radius:0 0 18px 18px;background:var(--p);color:#fff;font-size:25px;font-weight:700;text-transform:uppercase;letter-spacing:.08em"><span class="fit un" style="display:block;width:300px;height:32px">{{ t.titre_offre }}</span></div>
    <div style="padding:0 36px">{% for i in liste('offre_', 4) %}{% if t['offre_%d' % i] %}<div class="li"><i></i><span class="fit un" style="flex:1">{{ t['offre_%d' % i] }}</span></div>{% endif %}{% endfor %}</div>
  </div>
  {{ s.objet(p, 'produit', 'left:40px;top:910px;width:680px;height:280px;filter:drop-shadow(0 26px 22px rgba(0,0,0,.3))', apercu, c.principale) }}
  <div class="a" style="left:0;top:1190px;width:1080px;height:160px;background:#24150C;color:#fff;display:flex;align-items:center;justify-content:space-between;padding:0 54px">
    <div style="display:flex;align-items:center;gap:18px"><span style="width:70px;height:70px;border-radius:50%;background:var(--a);display:flex;align-items:center;justify-content:center">{{ s.ico('tel', 34, '#fff') }}</span>
      <div style="font-size:30px;font-weight:700"><div class="fit un" style="width:390px;height:40px">{{ t.telephone }}</div>{% if t.telephone_2 %}<div class="fit un" style="width:390px;height:40px">{{ t.telephone_2 }}</div>{% endif %}</div></div>
    {% if t.reseau %}<div style="display:flex;align-items:center;gap:12px;font-size:28px">{{ s.ico('arobase', 34, c.accent) }}<span class="fit un" style="width:340px;height:38px">{{ t.reseau }}</span></div>{% endif %}
  </div>""")

G["rayon_mode"] = page("""
#affiche { background: radial-gradient(circle at 70% 40%, #FFF 0 30%, #FBEAF1); color: #3A0A22; }
.li { height: 70px; display: flex; align-items: center; justify-content: center; font-size: 29px; font-weight: 600; border-top: 2px solid rgba(255,255,255,.35); }
""", """
  {{ s.perso(p, 'tenues', 'left:390px;top:300px;width:670px;height:900px', apercu, c.principale) }}
  <div class="a" style="left:56px;top:44px;width:520px">
    <div style="display:flex;gap:6px;color:var(--p);font-size:30px">★ ★ ★</div>
    <div class="fit un" style="width:520px;height:118px;font:900 92px 'Playfair Display';color:var(--p)">{{ t.nom }}</div>
    <div class="fit un" style="width:480px;height:84px;font-family:'Great Vibes';font-size:66px;margin:-14px 0 0 90px">{{ t.mot }}</div>
  </div>
  {% if t.tagline %}<div class="a" style="right:0;top:64px;width:360px;height:88px;background:var(--a);color:#fff;border-radius:44px 0 0 44px;display:flex;align-items:center;justify-content:center;padding:0 26px;font-size:21px;font-weight:600;text-align:center"><span class="fit" style="width:300px;max-height:64px">{{ t.tagline }}</span></div>{% endif %}
  <div class="a" style="left:56px;top:390px;width:330px;border-radius:26px;background:linear-gradient(165deg,var(--p),var(--a));color:#fff;box-shadow:0 28px 40px -20px rgba(110,0,60,.55);padding-bottom:12px">
    <div style="margin:-30px 22px 14px;height:66px;border-radius:14px;background:#fff;color:var(--p);display:flex;align-items:center;justify-content:center;font-size:27px;font-weight:700;box-shadow:0 12px 20px -10px rgba(0,0,0,.3)"><span class="fit un" style="max-width:260px">{{ t.titre_liste }}</span></div>
    {% for i in liste('art_', 3) %}{% if t['art_%d' % i] %}<div class="li"><span class="fit un" style="max-width:290px">{{ t['art_%d' % i] }}</span></div>{% endif %}{% endfor %}
  </div>
  <div class="a" style="left:0;top:1030px;width:1080px;height:320px;background:var(--p);clip-path:polygon(0 0,100% 46%,100% 100%,0 100%)"></div>
  <div class="a" style="left:0;top:1060px;width:1080px;height:290px;background:var(--a);clip-path:polygon(0 14%,100% 56%,100% 100%,0 100%)"></div>
  <div class="a" style="left:56px;top:1176px;width:540px;color:#fff;font-weight:700">
    <div style="display:flex;align-items:center;gap:14px;font-size:38px">{{ s.ico('tel', 38, '#fff') }}<span class="fit un" style="width:450px;height:50px">{{ t.telephone }}</span></div>
    {% if t.reseau %}<div style="display:flex;align-items:center;gap:14px;font-size:27px;font-weight:500;margin-top:14px">{{ s.ico('arobase', 32, '#fff') }}<span class="fit un" style="width:450px;height:36px">{{ t.reseau }}</span></div>{% endif %}
  </div>
  {% if t.bouton %}<div class="a" style="right:56px;top:1206px;width:310px;height:92px;border-radius:46px;background:#fff;color:var(--p);display:flex;align-items:center;justify-content:center;gap:12px;font-size:30px;font-weight:700"><span class="fit un" style="max-width:220px">{{ t.bouton }}</span>{{ s.ico('envoi', 30) }}</div>{% endif %}""")

G["eventail_boutique"] = page("""
#affiche { background: linear-gradient(180deg, #FFF, #F4F0FF 60%, #FFF); color: #1D1340; }
.li { height: 46px; border-radius: 23px; background: #fff; box-shadow: 0 8px 18px -10px rgba(60,30,140,.45); display: flex; align-items: center; justify-content: center; font-size: 23px; font-weight: 600; margin-bottom: 10px; }
.cote { width: 220px; height: 250px; border-radius: 24px; border: 6px solid #fff; box-shadow: 0 16px 28px -16px rgba(40,20,100,.5); }
""", """
  <div class="a" style="left:-200px;top:-260px;width:520px;height:520px;border-radius:50%;background:color-mix(in srgb,var(--a) 45%,transparent)"></div>
  <div class="a" style="right:-200px;top:-260px;width:520px;height:520px;border-radius:50%;background:color-mix(in srgb,var(--a) 45%,transparent)"></div>
  {% for i in range(1, 7) %}{% set g = i <= 3 %}{% set k = (i - 1) % 3 %}{{ s.photo(p, 'cote_%d' % i, 'left:%dpx;top:%dpx;transform:rotate(%ddeg)' % ((-34 if k != 1 else 6) if g else (894 if k != 1 else 854), 210 + k * 265, (-8 if g else 8)), apercu, 'cote') }}{% endfor %}
  <div class="a fit un" style="left:240px;top:30px;width:600px;height:140px;text-align:center;font:900 118px 'Playfair Display';color:var(--p)">{{ t.nom }}</div>
  <div class="a fit un" style="left:240px;top:170px;width:600px;height:44px;text-align:center;font-size:30px;font-weight:700;letter-spacing:.28em">{{ t.genre }}</div>
  <div class="a fit un" style="left:240px;top:222px;width:600px;height:42px;text-align:center;font-size:27px;font-style:italic">{{ t.slogan }}</div>
  <div class="a" style="left:375px;top:290px;width:330px">
    <div class="un" style="height:54px;border-radius:14px;background:var(--p);color:#fff;font-size:26px;font-weight:700;display:flex;align-items:center;justify-content:center;margin-bottom:14px"><span class="fit un" style="max-width:300px">{{ t.titre_liste }}</span></div>
    {% for i in liste('art_', 5) %}{% if t['art_%d' % i] %}<div class="li"><span class="fit un" style="max-width:290px">{{ t['art_%d' % i] }}</span></div>{% endif %}{% endfor %}
  </div>
  {{ s.perso(p, 'personnes', 'left:240px;top:648px;width:600px;height:352px', apercu, c.principale) }}
  {% for i in range(1, 5) %}{{ s.photo(p, 'photo_%d' % i, 'left:%dpx;top:1000px;width:234px;height:200px;border-radius:24px;border:6px solid #fff;box-shadow:0 14px 26px -14px rgba(40,20,100,.55)' % (45 + (i-1) * 252), apercu) }}{% endfor %}
  <div class="a" style="left:0;top:1230px;width:1080px;height:120px;background:linear-gradient(90deg,var(--p),color-mix(in srgb,var(--p) 55%,var(--a)));color:#fff;display:flex;align-items:center;justify-content:space-between;padding:0 45px;font-weight:700">
    <div style="display:flex;align-items:center;gap:14px;font-size:26px">{{ s.ico('tel', 34, '#fff') }}<div><div class="fit un" style="width:320px;height:34px">{{ t.telephone }}</div>{% if t.telephone_2 %}<div class="fit un" style="width:320px;height:34px">{{ t.telephone_2 }}</div>{% endif %}</div></div>
    {% if t.reseau %}<div style="display:flex;align-items:center;gap:12px;font-size:28px">{{ s.ico('arobase', 34, '#fff') }}<span class="fit un" style="width:360px;height:38px">{{ t.reseau }}</span></div>{% endif %}
  </div>""")

G["centre_macaron"] = page("""
#affiche { background: #FFF8F2; color: #3A0F24; }
.li { display: flex; align-items: center; gap: 12px; width: 50%; height: 52px; font-size: 23px; font-weight: 600; }
.li:only-child { width: 100%; }
.li i { flex: none; width: 34px; height: 34px; border-radius: 9px; background: var(--p); color: #fff; display: flex; align-items: center; justify-content: center; }
""", """
  <div class="a" style="left:90px;top:520px;width:900px;height:900px;border-radius:50%;background:color-mix(in srgb,var(--a) 28%,#FFF8F2)"></div>
  <div class="a" style="left:-140px;top:-140px;width:340px;height:340px;border-radius:50%;border:44px solid color-mix(in srgb,var(--p) 16%,transparent)"></div>
  <div class="a" style="left:140px;top:36px;width:800px;height:100px;display:flex;align-items:center;justify-content:center">{% if p.logo %}<img src="{{ p.logo }}" style="max-height:100px;max-width:420px">{% endif %}</div>
  <div class="a fit un" style="left:60px;top:140px;width:960px;height:126px;text-align:center;font:900 96px 'Montserrat';color:var(--p)">{{ t.nom }}</div>
  <div class="a fit un" style="left:140px;top:270px;width:800px;height:46px;text-align:center;font-size:31px;font-weight:600">{{ t.devise }}</div>
  <div class="a" style="left:220px;top:342px;width:640px;border-radius:34px;background:#fff;box-shadow:0 24px 40px -22px rgba(90,10,50,.45);padding:22px 34px 24px">
    <div style="text-align:center;font-size:25px;font-weight:700;color:var(--p);text-transform:uppercase;letter-spacing:.14em;margin-bottom:8px"><span class="fit un" style="display:inline-block;max-width:560px">{{ t.titre_liste }}</span></div>
    <div style="display:flex;flex-wrap:wrap">{% for i in liste('art_', 5) %}{% if t['art_%d' % i] %}<div class="li"><i>{{ s.ico('coche', 22, 'currentColor', 3.4) }}</i><span class="fit un" style="flex:1">{{ t['art_%d' % i] }}</span></div>{% endif %}{% endfor %}</div>
  </div>
  {{ s.perso(p, 'scene', 'left:190px;top:620px;width:700px;height:590px', apercu, c.principale) }}
  {% if t.macaron %}<div class="a" style="right:44px;top:640px;width:230px;height:230px;border-radius:50%;background:var(--a);border:10px solid #fff;box-shadow:0 20px 30px -14px rgba(0,0,0,.35);transform:rotate(9deg);display:flex;align-items:center;justify-content:center;text-align:center;font:900 38px 'Montserrat';color:#3A0F24"><span class="fit" style="width:180px;max-height:150px;line-height:1.15">{{ t.macaron }}</span></div>{% endif %}
  {% if t.phrase %}<div class="a fit" style="left:50px;top:720px;width:230px;height:200px;font:italic 400 40px 'Playfair Display';color:var(--p);line-height:1.3;transform:rotate(-5deg)">{{ t.phrase }}</div>{% endif %}
  <div class="a" style="left:60px;top:1210px;width:960px;height:100px;border-radius:50px;background:var(--p);color:#fff;display:flex;align-items:center;justify-content:center;gap:50px;font-weight:700">
    <div style="display:flex;align-items:center;gap:14px;font-size:34px">{{ s.ico('tel', 36, '#fff') }}<span class="fit un" style="max-width:380px;height:46px">{{ t.telephone }}</span></div>
    {% if t.reseau %}<div style="display:flex;align-items:center;gap:12px;font-size:28px;font-weight:600">{{ s.ico('arobase', 34, '#fff') }}<span class="fit un" style="max-width:340px;height:38px">{{ t.reseau }}</span></div>{% endif %}
  </div>""")

G["vedette_grille"] = page("""
#affiche { background: radial-gradient(circle at 75% 28%, color-mix(in srgb, var(--p) 70%, #fff) 0 2%, var(--p) 55%); color: #fff; }
.nom { left: 56px; width: 500px; height: 128px; font: 900 100px 'Playfair Display'; white-space: nowrap; }
.li { display: flex; align-items: center; gap: 14px; height: 46px; font-size: 25px; }
.li i { flex: none; width: 26px; height: 3px; background: var(--a); }
""", """
  <div class="a" style="left:560px;top:90px;width:560px;height:560px;border-radius:50%;border:2px solid color-mix(in srgb,var(--a) 55%,transparent)"></div>
  <svg class="a" style="left:60px;top:44px" width="96" height="52" viewBox="0 0 96 52" fill="var(--a)"><path d="M4 44 0 8l24 18L48 0l24 26L96 8l-4 36z"/><rect x="4" y="46" width="88" height="6" rx="3"/></svg>
  <div class="a nom fit" style="top:104px">{{ t.nom_1 }}</div>
  <div class="a nom fit acc" style="top:228px">{{ t.nom_2 }}</div>
  <div class="a fit un" style="left:62px;top:366px;width:500px;height:66px;font-family:'Caveat';font-size:52px">{{ t.slogan }}</div>
  <div class="a" style="left:56px;top:470px;height:50px;padding:0 24px;border-radius:8px;background:var(--a);color:var(--p);font-size:23px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;display:flex;align-items:center"><span class="fit un" style="max-width:340px">{{ t.titre_liste }}</span></div>
  <div class="a" style="left:58px;top:540px;width:420px">{% for i in liste('art_', 5) %}{% if t['art_%d' % i] %}<div class="li"><i></i><span class="fit un" style="flex:1">{{ t['art_%d' % i] }}</span></div>{% endif %}{% endfor %}</div>
  {{ s.objet(p, 'vedette', 'left:470px;top:130px;width:590px;height:640px;filter:drop-shadow(0 34px 30px rgba(0,0,0,.55))', apercu, c.accent) }}
  <div class="a" style="left:30px;top:800px;width:1020px;height:420px;border-radius:30px;background:var(--a)"></div>
  {{ s.photo(p, 'grande', 'left:52px;top:822px;width:376px;height:376px;border-radius:18px', apercu) }}
  {% for i in range(1, 7) %}{{ s.photo(p, 'photo_%d' % i, 'left:%dpx;top:%dpx;width:185px;height:180px;border-radius:18px' % (446 + ((i-1) % 3) * 197, 822 + ((i-1) // 3) * 196), apercu) }}{% endfor %}
  <div class="a" style="left:40px;top:1256px;width:1000px;height:56px;display:flex;align-items:center;justify-content:space-between;font-size:25px;font-weight:600">
    <div style="display:flex;align-items:center;gap:10px">{% if t.adresse %}{{ s.ico('lieu', 30, c.accent) }}<span class="fit un" style="max-width:300px;height:34px">{{ t.adresse }}</span>{% endif %}</div>
    <div style="display:flex;align-items:center;gap:10px">{{ s.ico('tel', 30, c.accent) }}<span class="fit un" style="max-width:300px;height:34px">{{ t.telephone }}</span></div>
    <div style="display:flex;align-items:center;gap:10px">{% if t.reseau %}{{ s.ico('arobase', 30, c.accent) }}<span class="fit un" style="max-width:260px;height:34px">{{ t.reseau }}</span>{% endif %}</div>
  </div>""")

G["voeux_examens"] = page("""
#affiche { background: radial-gradient(circle at 70% 35%, var(--a), var(--p) 75%); color: #fff; }
.geant { left: 48px; width: 700px; height: 176px; font: 900 164px 'Montserrat'; white-space: nowrap; letter-spacing: -.02em; -webkit-background-clip: text; background-clip: text; color: transparent; background-image: linear-gradient(180deg, #fff 35%, #F5C9A0); }
""", """
  <svg class="a" style="left:0;top:0" width="1080" height="1350" fill="none" stroke="rgba(255,255,255,.09)" stroke-width="2"><circle cx="820" cy="560" r="300"/><circle cx="820" cy="560" r="420"/><circle cx="820" cy="560" r="540"/></svg>
  <div class="a" style="left:52px;top:44px;width:760px;height:96px;display:flex;align-items:center;gap:20px">
    {% if p.logo %}<img src="{{ p.logo }}" style="max-height:94px;max-width:120px">{% endif %}
    <div><div class="fit un" style="width:600px;height:36px;font-size:27px;font-weight:700">{{ t.organisation }}</div><div class="fit un" style="width:600px;height:32px;font-size:23px;opacity:.85">{{ t.organisation_2 }}</div></div>
  </div>
  <div class="a geant fit" style="top:176px">{{ t.titre_1 }}</div>
  <div class="a geant fit" style="top:344px">{{ t.titre_2 }}</div>
  <div class="a geant fit" style="top:512px">{{ t.titre_3 }}</div>
  <div class="a fit un" style="left:58px;top:704px;width:600px;height:52px;font-size:39px;font-weight:700;letter-spacing:.02em">{{ t.occasion }}</div>
  <div class="a" style="left:60px;top:768px;width:110px;height:7px;background:#F5C9A0"></div>
  {{ s.perso(p, 'portrait', 'right:-30px;top:500px;width:680px;height:850px', apercu, '#FFFFFF') }}
  {% if t.badge %}<div class="a" style="left:56px;top:826px;height:70px;padding:0 30px;border-radius:35px;border:3px solid rgba(255,255,255,.8);display:flex;align-items:center;font-size:27px;font-weight:600"><span class="fit un" style="max-width:420px">{{ t.badge }}</span></div>{% endif %}
  <div class="a" style="left:40px;top:970px;width:560px;border-radius:30px;background:#fff;color:var(--p);box-shadow:0 30px 44px -20px rgba(0,0,0,.5);padding:24px 34px 28px">
    <div class="fit un" style="width:490px;height:92px;font:900 76px 'Montserrat'">{{ t.prenom }}</div>
    <div class="fit un" style="width:490px;height:36px;font-size:25px;font-weight:700;color:#222">{{ t.nom }}</div>
    {% if t.fonction %}<div class="fit" style="width:490px;max-height:96px;margin-top:12px;border-top:4px solid var(--a);padding-top:10px;font-size:29px;font-weight:600;color:#222">{{ t.fonction }}</div>{% endif %}
  </div>""")

G["grande_vente"] = page("""
#affiche { background: radial-gradient(circle at 30% 30%, color-mix(in srgb, var(--p) 78%, #fff), var(--p) 60%); color: #fff; }
.gr { font-family: 'Lilita One'; white-space: nowrap; line-height: 1.02; text-shadow: 0 8px 0 rgba(0,0,0,.28); }
.li { display: flex; align-items: center; gap: 12px; min-height: 50px; font-size: 25px; font-weight: 600; }
""", """
  <div class="a" style="left:52px;top:40px;width:560px;height:100px;display:flex;align-items:center;gap:18px">{% if p.logo %}<img src="{{ p.logo }}" style="max-height:92px;max-width:140px">{% endif %}<span class="fit un" style="width:380px;height:56px;font:400 44px 'Lilita One'">{{ t.nom }}</span></div>
  <div class="a" style="right:48px;top:40px;width:330px;text-align:right;color:var(--a);font-weight:700"><div class="fit un" style="height:34px;font-size:23px">{{ t.du }}</div><div style="font:400 46px 'Lilita One';color:#fff">{% for ligne in (t.dates or '').split('/') %}<div class="fit un" style="height:54px">{{ ligne.strip() }}</div>{% endfor %}</div></div>
  <div class="a fit un" style="left:60px;top:168px;width:120px;height:52px;font-family:'Great Vibes','Poppins';font-size:44px;font-style:italic">{{ t.petit }}</div>
  <div class="a gr fit" style="left:54px;top:196px;width:580px;height:200px;font-size:190px;color:var(--a)">{{ t.titre_1 }}</div>
  <div class="a gr fit" style="left:60px;top:398px;width:560px;height:100px;font-size:88px">{{ t.titre_2 }}</div>
  <div class="a gr fit" style="left:60px;top:498px;width:600px;height:130px;font-size:116px;color:var(--a)">{{ t.titre_3 }}</div>
  {{ s.perso(p, 'personne', 'right:-20px;top:300px;width:540px;height:912px', apercu, '#FFFFFF') }}
  <svg class="a" style="left:590px;top:180px;transform:rotate(16deg)" width="120" height="130" viewBox="0 0 120 130"><path d="M60 14c-26 0-34 20-34 42v24L12 100h96L94 80V56c0-22-8-42-34-42z" fill="var(--a)"/><circle cx="60" cy="112" r="14" fill="var(--a)"/><path d="M60 14C40 2 22 4 20 18c-1 10 24 8 40-4zm0 0c20-12 38-10 40 4 1 10-24 8-40-4z" fill="#C62828"/></svg>
  <div class="a" style="left:52px;top:668px;width:460px;border-radius:30px;background:#FFF7E6;color:#4A1415;padding:22px 30px 24px;box-shadow:0 26px 40px -20px rgba(0,0,0,.55)">
    <div class="fit un" style="height:46px;font:400 38px 'Lilita One';color:var(--p)">{{ t.titre_lot }}</div>
    {% for i in liste('lot_', 3) %}{% if t['lot_%d' % i] %}<div class="li">{{ s.ico('coche', 28, c.principale, 3.2) }}<span class="fit un" style="flex:1">{{ t['lot_%d' % i] }}</span></div>{% endif %}{% endfor %}
  </div>
  {{ s.objet(p, 'produit', 'left:40px;top:950px;width:330px;height:220px;filter:drop-shadow(0 20px 16px rgba(0,0,0,.4))', apercu, c.accent) }}
  <div class="a" style="left:400px;top:930px;width:260px;height:260px;border-radius:50%;background:var(--a);color:var(--p);border:8px solid #fff;display:flex;flex-direction:column;align-items:center;justify-content:center;transform:rotate(-8deg);box-shadow:0 20px 30px -12px rgba(0,0,0,.45)"><div class="fit un" style="width:210px;height:76px;text-align:center;font:400 62px 'Lilita One'">{{ t.prix }}</div><div class="fit un" style="width:200px;height:40px;text-align:center;font-size:30px;font-weight:800">{{ t.devise_prix }}</div></div>
  <div class="a" style="left:0;top:1212px;width:1080px;height:96px;background:#FFF7E6;color:var(--p);display:flex;align-items:center;justify-content:center;gap:60px;font:400 40px 'Lilita One'">
    <div style="display:flex;align-items:center;gap:14px">{{ s.ico('tel', 38) }}<span class="fit un" style="max-width:420px;height:52px">{{ t.telephone }}</span></div>
    {% if t.telephone_2 %}<div style="display:flex;align-items:center;gap:14px">{{ s.ico('tel', 38) }}<span class="fit un" style="max-width:420px;height:52px">{{ t.telephone_2 }}</span></div>{% endif %}
  </div>
  <div class="a fit un" style="left:60px;top:1312px;width:960px;height:30px;text-align:center;font-size:20px;opacity:.85">{{ t.conditions }}</div>""")

PIED_CONSEIL = """
  <div class="a" style="left:40px;top:1256px;width:1000px;height:60px;display:flex;align-items:center;justify-content:space-between;gap:20px;font-size:25px;font-weight:600">
    <div style="display:flex;align-items:center;gap:20px">{{ s.ico('coeur', 30) }}{{ s.ico('bulle', 30) }}{{ s.ico('envoi', 30) }}<span class="fit un" style="max-width:300px;height:34px;margin-left:8px">{{ t.reseau }}</span></div>
    <div style="display:flex;align-items:center;gap:12px">{{ s.ico('tel', 30) }}<span class="fit un" style="max-width:300px;height:34px">{{ t.telephone }}</span>{{ s.ico('signet', 30) }}</div>
  </div>"""

MARQUE_HAUT = """<div class="a" style="left:56px;top:40px;width:600px;height:60px;display:flex;align-items:center;gap:14px"><span style="width:44px;height:44px;border-radius:12px;background:var(--a);flex:none;display:flex;align-items:center;justify-content:center">{{ s.ico('courbe', 28, '#fff', 2.6) }}</span><span class="fit un" style="width:520px;height:38px;font-size:28px;font-weight:700">{{ t.marque }}</span></div>"""

G["conseil_alerte"] = page("""
#affiche { background: radial-gradient(circle at 80% 45%, #E8442A, var(--p) 45%, color-mix(in srgb, var(--p) 45%, #000)); color: #fff; }
.g { left: 56px; width: 720px; height: 148px; font: italic 900 122px 'Playfair Display'; white-space: nowrap; }
.li { display: flex; align-items: center; gap: 14px; height: 58px; font-size: 26px; font-weight: 600; }
.li i { flex: none; width: 36px; height: 36px; border-radius: 50%; background: #fff; color: var(--p); display: flex; align-items: center; justify-content: center; }
.txt .mv { color: #FFC9A0; }
""", MARQUE_HAUT + """
  {{ s.perso(p, 'personne', 'right:-30px;top:400px;width:520px;height:850px;-webkit-mask-image:linear-gradient(#000 82%,transparent)', apercu, '#FFFFFF') }}
  <div class="a fit un" style="left:60px;top:132px;width:600px;height:50px;font-size:36px;font-weight:700;letter-spacing:.3em">{{ t.surtitre }}</div>
  <div class="a g fit" style="top:178px">{{ t.titre_1 }}</div>
  <div class="a g fit" style="top:320px">{{ t.titre_2 }}</div>
  <div class="a fit txt" style="left:60px;top:500px;width:560px;height:150px;font-size:28px;line-height:1.55">{{ k.colorer(t.texte, 'mv') }}</div>
  {% if t.bulle %}<div class="a" style="left:56px;top:680px;height:74px;padding:0 34px;border-radius:37px 37px 37px 8px;background:#fff;color:var(--p);display:flex;align-items:center;font:900 30px 'Montserrat'"><span class="fit un" style="max-width:470px">{{ t.bulle }}</span></div>{% endif %}
  {% if t.encadre %}<div class="a" style="left:56px;top:778px;width:540px;border-radius:18px;background:var(--a);padding:18px 26px;font-size:25px;font-weight:600"><div class="fit" style="max-height:76px">{{ t.encadre }}</div></div>{% endif %}
  {% if t.aide %}<div class="a" style="left:56px;top:912px;width:540px;height:66px;border-radius:18px;background:#14090A;display:flex;align-items:center;justify-content:center;font:900 26px 'Montserrat'"><span class="fit un" style="max-width:500px">{{ t.aide }}</span></div>{% endif %}
  <div class="a" style="left:60px;top:1000px;width:700px;text-shadow:0 2px 8px rgba(0,0,0,.6)">{% for i in liste('point_', 4) %}{% if t['point_%d' % i] %}<div class="li"><i>{{ s.ico('coche', 22, 'currentColor', 3.4) }}</i><span class="fit un" style="flex:1">{{ t['point_%d' % i] }}</span></div>{% endif %}{% endfor %}</div>
""" + PIED_CONSEIL)

G["conseil_nuit"] = page("""
#affiche { background: radial-gradient(circle at 85% 30%, var(--p), color-mix(in srgb, var(--p) 35%, #000) 38%, #0B0708 75%); color: #fff; }
.g { left: 56px; width: 700px; height: 112px; font: 900 92px 'Montserrat'; white-space: nowrap; text-transform: uppercase; -webkit-background-clip: text; background-clip: text; color: transparent; background-image: linear-gradient(180deg, #FFF1C2, var(--a) 55%, #C8902E); }
.carte { left: 56px; width: 560px; border-radius: 24px; border: 2px solid rgba(255,255,255,.22); background: rgba(255,255,255,.08); padding: 24px 30px; font-size: 26px; line-height: 1.55; }
.carte .mv, .st .mv { color: var(--a); }
""", MARQUE_HAUT + """
  <svg class="a" style="left:0;top:0" width="1080" height="1350" fill="none" stroke="rgba(255,255,255,.08)" stroke-width="2"><path d="M620 0 1080 460M760 0 1080 320M900 0 1080 180"/></svg>
  {{ s.perso(p, 'visuel', 'right:-40px;top:460px;width:540px;height:790px;-webkit-mask-image:linear-gradient(#000 82%,transparent)', apercu, '#F6CE6E') }}
  <div class="a fit un" style="left:58px;top:152px;width:700px;height:58px;font-size:44px;font-weight:700">{{ t.surtitre }}</div>
  <div class="a g fit" style="top:214px">{{ t.titre_1 }}</div>
  <div class="a g fit" style="top:322px">{{ t.titre_2 }}</div>
  <div class="a fit st" style="left:58px;top:446px;width:600px;height:100px;font-size:33px;font-weight:600">{{ k.colorer(t.sous_titre, 'mv') }}</div>
  {% if t.texte %}<div class="a carte" style="top:590px"><div class="fit" style="max-height:170px">{{ k.colorer(t.texte, 'mv') }}</div></div>{% endif %}
  {% if t.texte_2 %}<div class="a carte" style="top:842px"><div class="fit" style="max-height:128px">{{ k.colorer(t.texte_2, 'mv') }}</div></div>{% endif %}
  <div class="a" style="left:56px;top:1070px;width:620px;display:flex;flex-direction:column;align-items:flex-start;gap:18px">
    {% if t.etiquette %}<div style="height:66px;padding:0 30px;border-radius:12px;background:var(--a);color:#2A1503;display:flex;align-items:center;font:900 26px 'Montserrat';transform:rotate(-2deg)"><span class="fit un" style="max-width:520px">{{ t.etiquette }}</span></div>{% endif %}
    {% if t.etiquette_2 %}<div style="height:66px;padding:0 30px;border-radius:12px;background:#fff;color:var(--p);display:flex;align-items:center;font:900 26px 'Montserrat'"><span class="fit un" style="max-width:520px">{{ t.etiquette_2 }}</span></div>{% endif %}
  </div>
""" + PIED_CONSEIL)

G["conseil_definition"] = page("""
#affiche { background: radial-gradient(circle at 20% 20%, color-mix(in srgb, var(--p) 80%, #F55), var(--p) 40%, color-mix(in srgb, var(--p) 35%, #000)); color: #fff; }
.txt .mv { color: var(--p); }
""", MARQUE_HAUT + """
  <div class="a fit un" style="left:58px;top:160px;width:964px;height:100px;font:900 76px 'Playfair Display'">{{ t.surtitre }}</div>
  <div class="a fit un" style="left:58px;top:262px;width:964px;height:154px;font:italic 900 122px 'Playfair Display';color:var(--a)">{{ t.titre }}</div>
  {{ s.perso(p, 'personne', 'right:-30px;top:460px;width:530px;height:790px;-webkit-mask-image:linear-gradient(#000 82%,transparent)', apercu, '#FFFFFF') }}
  <div class="a" style="left:56px;top:500px;width:540px;border-radius:36px;background:#fff;color:#1F0D0E;padding:40px 40px 44px;box-shadow:0 0 60px rgba(255,190,120,.45)">
    <div style="font:900 90px 'Playfair Display';color:var(--p);height:56px;line-height:1">“</div>
    <div class="fit txt" style="max-height:440px;font-size:32px;line-height:1.6">{{ k.colorer(t.texte, 'mv') }}</div>
  </div>
  {% if t.appel %}<div class="a" style="left:56px;top:1150px;height:72px;max-width:640px;padding:0 32px;border-radius:36px;background:var(--a);color:#3A0A02;display:flex;align-items:center;gap:12px;font-size:27px;font-weight:700"><span class="fit un" style="max-width:520px">{{ t.appel }}</span>{{ s.ico('envoi', 28) }}</div>{% endif %}
""" + PIED_CONSEIL)

G["conseil_raisons"] = page("""
#affiche { background: radial-gradient(circle at 80% 30%, color-mix(in srgb, var(--p) 75%, #F84), var(--p) 40%, color-mix(in srgb, var(--p) 40%, #000)); color: #fff; }
.li { display: flex; align-items: center; gap: 16px; height: 78px; font-size: 27px; font-weight: 600; border-bottom: 2px solid rgba(255,255,255,.16); }
.li:last-child { border: 0; }
.li i { flex: none; width: 42px; height: 42px; border-radius: 12px; background: var(--a); color: #4A0A02; display: flex; align-items: center; justify-content: center; }
.intro .mv { color: var(--a); }
.note { width: 230px; height: 96px; background: #FFF3A8; color: #3A2A02; font: italic 700 30px 'Poppins'; display: flex; align-items: center; justify-content: center; box-shadow: 0 16px 24px -12px rgba(0,0,0,.6); }
""", MARQUE_HAUT + """
  <div class="a fit un" style="left:58px;top:134px;width:964px;height:86px;font:900 66px 'Playfair Display'">{{ t.titre_1 }}</div>
  <div class="a fit un" style="left:58px;top:222px;width:964px;height:150px;font:italic 900 126px 'Playfair Display';color:var(--a);text-transform:uppercase">{{ t.titre_2 }}</div>
  <div class="a fit un" style="left:58px;top:374px;width:964px;height:82px;font:900 62px 'Playfair Display'">{{ t.titre_3 }}</div>
  {{ s.perso(p, 'personne', 'right:-30px;top:520px;width:470px;height:730px;-webkit-mask-image:linear-gradient(#000 82%,transparent)', apercu, '#FFFFFF') }}
  <div class="a fit intro" style="left:60px;top:500px;width:540px;height:84px;font-size:28px">{{ k.colorer(t.intro, 'mv') }}</div>
  <div class="a" style="left:56px;top:600px;width:600px;border-radius:30px;border:3px solid rgba(255,255,255,.55);background:rgba(30,0,0,.28);padding:8px 26px">{% for i in liste('point_', 5) %}{% if t['point_%d' % i] %}<div class="li"><i>{{ s.ico('envoi', 24, 'currentColor', 2.6) }}</i><span class="fit un" style="flex:1">{{ t['point_%d' % i] }}</span></div>{% endif %}{% endfor %}</div>
  {% if t.note_1 %}<div class="a note" style="left:800px;top:396px;transform:rotate(7deg)"><span class="fit un" style="max-width:200px">{{ t.note_1 }}</span></div>{% endif %}
  {% if t.note_2 %}<div class="a note" style="left:680px;top:1010px;transform:rotate(-8deg)"><span class="fit un" style="max-width:200px">{{ t.note_2 }}</span></div>{% endif %}
  {% if t.note_3 %}<div class="a note" style="left:820px;top:1130px;transform:rotate(5deg)"><span class="fit un" style="max-width:200px">{{ t.note_3 }}</span></div>{% endif %}
""" + PIED_CONSEIL)


def reperes(html):
    """Nomme chaque bloc posé directement sur l'affiche (data-z="b1", "b2"…) : les autres formats les replacent."""
    tete, corps = html.split('<div id="affiche">\n', 1)
    n, lignes = 0, []
    for ligne in corps.split("\n"):
        if re.match(r" {0,2}(\{% if [^%]*%\})?<(div|svg) class=\"a[ \"]", ligne):
            n += 1
            ligne = re.sub(r"<(div|svg) class=\"a", lambda m: f'<{m.group(1)} data-z="b{n}" class="a', ligne, count=1)
        lignes.append(ligne)
    return tete + '<div id="affiche">\n' + "\n".join(lignes)


def gabarit(nom):
    return reperes(G[nom])
