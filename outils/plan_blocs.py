"""Liste les blocs posés sur l'affiche et leur place : python3 outils/plan_blocs.py id… (aide pour écrire formats_*.py)"""
import sys

ids = sys.argv[1:]
sys.argv = [sys.argv[0], "vitrine_vignettes"]
from apercus_photos import PHOTOS, SANS_SILHOUETTE, TEXTES, app, creation, uri  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

JS = """()=>{const A=document.getElementById('affiche');const L=[];
[...A.children].forEach((e,i)=>{if(/^(STYLE|SCRIPT|DEFS)$/.test(e.tagName))return;const c=getComputedStyle(e);
 const x=e.offsetLeft===undefined?parseFloat(c.left)||0:e.offsetLeft,y=e.offsetTop===undefined?parseFloat(c.top)||0:e.offsetTop;
 const w=parseFloat(c.width)||0,h=parseFloat(c.height)||0;
 const t=(e.textContent||'').trim().replace(/\\s+/g,' ').slice(0,38);
 L.push(`${e.tagName.toLowerCase()}.${e.getAttribute('class')||''}${e.id?'#'+e.id:''}${e.dataset.photo?' ph='+e.dataset.photo:''} [${Math.round(x)},${Math.round(y)} ${Math.round(w)}x${Math.round(h)}]${c.position!=='absolute'?' '+c.position:''}${c.fontSize!=='16px'&&t?' f'+parseInt(c.fontSize):''}${e.childElementCount?' n'+e.childElementCount:''}${c.zIndex!=='auto'?' z'+c.zIndex:''}${e.tagName==='svg'?' vb='+e.getAttribute('viewBox'):''} ${t}`)});
return L.join('\\n')}"""
with sync_playwright() as p:
    pg = p.chromium.launch().new_page()
    for i in ids:
        m = app.MODELES[i]
        html = app.html_affiche(m, {**creation.exemples(m), **TEXTES.get(i, {})}, {k: uri(v) for k, v in PHOTOS.get(i, {}).items()}, m["couleurs"], apercu=i not in SANS_SILHOUETTE)
        pg.set_viewport_size({"width": m["largeur"], "height": m["hauteur"]})
        pg.set_content(html, wait_until="load")
        pg.evaluate(app.SCRIPT_AJUSTEMENT)
        print(f"== {i} {m['largeur']}x{m['hauteur']}\n{pg.evaluate(JS)}")
