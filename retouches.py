"""Retouches manuelles de la mise en page : déplacer, agrandir, recolorer ou masquer chaque élément.

Chaque élément de l'affiche reçoit un numéro (ordre du document, couches d'ambiance exclues).
Le téléphone envoie, par numéro : décalage x/y, échelle, couleur du texte, couleur du fond, masqué.
Un petit script, identique dans l'aperçu et dans le rendu final, applique ces réglages :
ce que le client voit est ce qu'il obtient.
"""

import html as html_mod
import json
import re

# Polices proposées dans l'éditeur (toutes intégrées au serveur)
POLICES_EDITEUR = ("Poppins", "Montserrat", "Anton", "Archivo Black", "Playfair Display", "Lilita One", "Caveat", "Great Vibes")

COULEUR = re.compile(r"^#[0-9a-fA-F]{6}$")
CLE = re.compile(r"^(@fond|[a-z0-9._:/-]{1,400})$")

SCRIPT = """<script>(function(){
function elements(){return Array.prototype.filter.call(document.querySelectorAll('#affiche *, #calques > *'),function(e){
  return !e.closest('[id^="fx-"]')&&!e.closest('#sel-cadre');});}
/* Clé stable : chemin de « balise.classes » avec le rang parmi les frères du même genre.
   Ajouter ou enlever un texte facultatif ailleurs ne décale donc pas les retouches. */
function genre(e){return e.tagName.toLowerCase()+'.'+Array.prototype.filter.call(e.classList,function(c){return c!=='fit';}).sort().join('.');}
function cle(e){if(e.hasAttribute('data-calque'))return 'calque:'+e.getAttribute('data-calque');var morceaux=[];for(var x=e;x&&x.id!=='affiche';x=x.parentElement){var g=genre(x),n=0;
  for(var s=x.previousElementSibling;s;s=s.previousElementSibling){if(genre(s)===g&&!(s.id||'').startsWith('fx-'))n++;}
  morceaux.unshift(g+':'+n);}return morceaux.join('/');}
/* On ne touche qu'aux propriétés qu'on modifie, et on remet exactement leur valeur d'origine :
   le reste du style (photos en fond, tailles ajustées) reste intact. */
function poser(e,p,v){var o=JSON.parse(e.getAttribute('data-ro')||'{}');
  if(!(p in o))o[p]=[e.style.getPropertyValue(p),e.style.getPropertyPriority(p)];
  e.setAttribute('data-ro',JSON.stringify(o));e.style.setProperty(p,v,'important');}
function remettre(e){var o=JSON.parse(e.getAttribute('data-ro')||'{}');
  Object.keys(o).forEach(function(p){if(o[p][0])e.style.setProperty(p,o[p][0],o[p][1]);else e.style.removeProperty(p);});
  e.removeAttribute('data-ro');}
function appliquer(R){R=R||{};elements().forEach(function(e){
  var i=cle(e);e.setAttribute('data-ri',i);remettre(e);
  var r=R[i];if(!r)return;
  if(r.x||r.y)poser(e,'translate',(r.x||0)+'px '+(r.y||0)+'px');
  var sx=(r.s||1)*(r.sw||1),sy=(r.s||1)*(r.sh||1);if(r.m&&r.m.indexOf('h')>=0)sx=-sx;if(r.m&&r.m.indexOf('v')>=0)sy=-sy;
  if(sx!==1||sy!==1)poser(e,'scale',sx+' '+sy);
  if(r.ff)poser(e,'font-family',"'"+r.ff+"', sans-serif");
  if(r.fw)poser(e,'font-weight',String(r.fw));
  if(r.fi)poser(e,'font-style',r.fi===1?'italic':'normal');
  if(r.c){if(e instanceof SVGElement&&e.tagName!=='svg')poser(e,'fill',r.c);else poser(e,'color',r.c);}
  if(r.f){poser(e,'background-color',r.f);poser(e,'background-image','none');}
  if(r.h)poser(e,'visibility','hidden');
  if(r.r)poser(e,'rotate',r.r+'deg');
  if(r.o!==undefined&&r.o<1)poser(e,'opacity',String(r.o));
  if(r.z){var a=document.getElementById('affiche');if(a)a.style.isolation='isolate';
    if(getComputedStyle(e).position==='static')poser(e,'position','relative');poser(e,'z-index',r.z>0?'30':'-1');}
  if(r.fl){var f=r.fl,t=[];if(f.l!=null&&f.l!==1)t.push('brightness('+f.l+')');if(f.c!=null&&f.c!==1)t.push('contrast('+f.c+')');
    if(f.s!=null&&f.s!==1)t.push('saturate('+f.s+')');if(f.se)t.push('sepia('+f.se+')');if(f.h)t.push('hue-rotate('+f.h+'deg)');if(f.b)t.push('blur('+f.b+'px)');
    if(t.length){var base=e.style.getPropertyValue('filter');poser(e,'filter',((base&&base!=='none')?base+' ':'')+t.join(' '));}}
  if(r.tc){poser(e,'-webkit-text-stroke',(r.tw||3)+'px '+r.tc);poser(e,'paint-order','stroke fill');}
  if(r.to)poser(e,'text-shadow',r.to==1?'0 4px 10px rgba(0,0,0,.45)':'0 6px 0 rgba(0,0,0,.45), 0 12px 26px rgba(0,0,0,.55)');
  if(r.td){poser(e,'background-image','linear-gradient(180deg,'+r.td[0]+','+r.td[1]+')');poser(e,'-webkit-background-clip','text');
    poser(e,'background-clip','text');poser(e,'-webkit-text-fill-color','transparent');}
  if(r.fd){var D={b:'to bottom',h:'to top',g:'to left',d:'to right'},m=r.fd==='c'?'radial-gradient(ellipse at center,#000 45%%,transparent 75%%)':'linear-gradient('+D[r.fd]+',#000 '+(100-(r.fl2||45))+'%%,transparent)';
    poser(e,'-webkit-mask-image',m);poser(e,'mask-image',m);}
});}
/* Arrière-plan : couleur du fond de l'affiche et des grands calques de fond (sans photo ni texte) */
function fond(R){var a=document.getElementById('affiche');if(!a)return;var c=(R['@fond']||{}).f;
  var cibles=[a].concat(Array.prototype.filter.call(a.querySelectorAll('*'),function(e){
    if(e.closest('[id^="fx-"]'))return false;var r=e.getBoundingClientRect(),s=getComputedStyle(e);
    return r.width*r.height>0.8*a.clientWidth*a.clientHeight&&s.backgroundImage.indexOf('url(')<0&&!(e.textContent||'').trim();}));
  cibles.forEach(function(e){remettreFond(e);if(c){poser(e,'background-color',c);poser(e,'background-image','none');}});}
function remettreFond(e){var o=JSON.parse(e.getAttribute('data-rof')||'null');if(o){['background-color','background-image'].forEach(function(p,i){
  if(o[i])e.style.setProperty(p,o[i]);else e.style.removeProperty(p);});e.removeAttribute('data-rof');}
  e.setAttribute('data-rof',JSON.stringify([e.style.getPropertyValue('background-color'),e.style.getPropertyValue('background-image')]));}
function tout(R){R=R||{};appliquer(R);fond(R);}
window.__retouches=tout;tout(%s);})();</script>"""


def lire_retouches(brut):
    if isinstance(brut, str):
        try:
            brut = json.loads(brut or "{}")
        except ValueError:
            return {}
    if not isinstance(brut, dict):
        return {}
    sortie = {}
    for cle, r in list(brut.items())[:200]:
        cle = str(cle)
        if not CLE.match(cle) or not isinstance(r, dict):
            continue
        v = {}
        try:
            if r.get("x"):
                v["x"] = max(-3000, min(3000, round(float(r["x"]))))
            if r.get("y"):
                v["y"] = max(-3000, min(3000, round(float(r["y"]))))
            if r.get("s"):
                s = max(0.2, min(4.0, round(float(r["s"]), 3)))
                if s != 1:
                    v["s"] = s
            for k in ("sw", "sh"):
                if r.get(k):
                    e = max(0.2, min(4.0, round(float(r[k]), 3)))
                    if e != 1:
                        v[k] = e
        except (TypeError, ValueError):
            continue
        for k in ("c", "f"):
            if COULEUR.match(str(r.get(k, ""))):
                v[k] = r[k]
        if r.get("h"):
            v["h"] = 1
        try:
            if r.get("r"):
                v["r"] = max(-180, min(180, round(float(r["r"]))))
            if r.get("o") is not None and float(r["o"]) < 1:
                v["o"] = max(0.05, min(1.0, round(float(r["o"]), 2)))
            if r.get("z") in (1, -1):
                v["z"] = r["z"]
            if isinstance(r.get("fl"), dict):
                f, fl = r["fl"], {}
                for k, (a, b) in {"l": (0.2, 2.5), "c": (0.2, 2.5), "s": (0, 3), "b": (0, 20), "se": (0, 1), "h": (-180, 180)}.items():
                    if f.get(k) is not None:
                        fl[k] = max(a, min(b, round(float(f[k]), 2)))
                if fl:
                    v["fl"] = fl
            if COULEUR.match(str(r.get("tc", ""))):
                v["tc"] = r["tc"]
                v["tw"] = max(1, min(12, round(float(r.get("tw") or 3))))
            if r.get("fd") in ("b", "h", "g", "d", "c"):
                v["fd"] = r["fd"]
                if r.get("fl2"):
                    v["fl2"] = max(10, min(90, round(float(r["fl2"]))))
            if r.get("m") in ("h", "v", "hv"):
                v["m"] = r["m"]
            if r.get("ff") in POLICES_EDITEUR:
                v["ff"] = r["ff"]
            if r.get("fw") in (400, 500, 700, 800, 900):
                v["fw"] = r["fw"]
            if r.get("fi") in (1, 2):
                v["fi"] = r["fi"]
            if r.get("to") in (1, 2):
                v["to"] = r["to"]
            td = r.get("td")
            if isinstance(td, list) and len(td) == 2 and all(COULEUR.match(str(x)) for x in td):
                v["td"] = td
        except (TypeError, ValueError):
            pass
        if v:
            sortie[cle] = v
    return sortie


def appliquer_retouches(html, retouches, toujours=False):
    """Ajoute le script de retouches. En aperçu (toujours=True) il est mis même vide, pour l'éditeur."""
    if not retouches and not toujours:
        return html
    return html.replace("</body>", SCRIPT % json.dumps(retouches) + "</body>", 1)


# ------------------------------------------------------------------ images ajoutées librement (« calques »)
#
# Pour les affiches qui montrent des images sans emplacement prévu : le client ajoute une image
# (photo, logo partenaire, objet détouré…), puis la place et la redimensionne dans l'éditeur.

MAX_CALQUES = 8


def lire_calques(brut):
    if isinstance(brut, str):
        try:
            brut = json.loads(brut or "[]")
        except ValueError:
            return []
    sortie = []
    for c in (brut if isinstance(brut, list) else [])[:MAX_CALQUES]:
        try:
            n = int(c.get("n"))
            l = max(0.05, min(1.0, float(c.get("l", 0.35))))
        except (TypeError, ValueError, AttributeError):
            continue
        if 1 <= n <= 20 and n not in [x["n"] for x in sortie]:
            texte = str(c.get("t") or "").strip()[:240]
            sortie.append({"n": n, "l": l, "t": texte} if texte else {"n": n, "l": l})
    return sortie


def polices_utilisees(retouches, calques):
    """Polices à charger en plus de celles du modèle : choisies dans l'éditeur, ou textes ajoutés."""
    familles = {r["ff"] for r in (retouches or {}).values() if isinstance(r, dict) and r.get("ff") in POLICES_EDITEUR}
    if any(c.get("t") for c in calques or []):
        familles.add("Poppins")
    return familles


def appliquer_calques(html, calques, sources, largeur, hauteur):
    """Pose les images ajoutées au-dessus du modèle, centrées au départ ; l'éditeur les déplace ensuite."""
    imgs = []
    for c in calques:
        if c.get("t"):  # texte ajouté
            texte = html_mod.escape(c["t"]).replace("\n", "<br>")
            imgs.append(f'<div data-calque="{c["n"]}" style="position:absolute;left:50%;top:{hauteur // 2}px;transform:translate(-50%,-50%);'
                        f'width:max-content;max-width:{round(largeur * 0.9)}px;text-align:center;font-family:\'Poppins\',sans-serif;'
                        f'font-weight:800;font-size:{round(largeur * 0.06)}px;line-height:1.12;color:#fff;'
                        f'text-shadow:0 3px 12px rgba(0,0,0,.35);white-space:pre-wrap;pointer-events:auto">{texte}</div>')
            continue
        src = sources.get(f"calque_{c['n']}")
        if not src:
            continue
        w = round(largeur * c["l"])
        imgs.append(f'<img data-calque="{c["n"]}" src="{src}" alt="" style="position:absolute;left:{(largeur - w) // 2}px;'
                    f'top:{hauteur // 2}px;width:{w}px;height:auto;transform:translateY(-50%);pointer-events:auto">')
    if not imgs:
        return html
    couche = (f'<div id="calques" style="position:absolute;left:0;top:0;width:{largeur}px;height:{hauteur}px;'
              f'overflow:hidden;z-index:45;pointer-events:none">{"".join(imgs)}</div>')
    return html.replace("</body>", couche + "</body>", 1)
