"""Retouches manuelles de la mise en page : déplacer, agrandir, recolorer ou masquer chaque élément.

Chaque élément de l'affiche reçoit un numéro (ordre du document, couches d'ambiance exclues).
Le téléphone envoie, par numéro : décalage x/y, échelle, couleur du texte, couleur du fond, masqué.
Un petit script, identique dans l'aperçu et dans le rendu final, applique ces réglages :
ce que le client voit est ce qu'il obtient.
"""

import html as html_mod
import json
import os
import re

# Bibliothèque d'éléments (formes, flèches, étiquettes, pictogrammes) : même fichier pour l'aperçu et le rendu
with open(os.path.join(os.path.dirname(__file__), "static", "elements.json"), encoding="utf-8") as _f:
    ELEMENTS_BIBLIO = json.load(_f)

# « Poser sur un produit » : script autonome, inclus dans l'aperçu et dans le rendu final
with open(os.path.join(os.path.dirname(__file__), "static", "js", "poser_produit.js"), encoding="utf-8") as _f:
    SCRIPT_PRODUIT = _f.read()

# Polices proposées dans l'éditeur (toutes intégrées au serveur)
POLICES_EDITEUR = ("Poppins", "Montserrat", "Anton", "Archivo Black", "Playfair Display", "Lilita One", "Caveat", "Great Vibes")

COULEUR = re.compile(r"^#[0-9a-fA-F]{6}$")
CLE = re.compile(r"^(@fond|[a-z0-9._:/-]{1,400})$")

SCRIPT = """<script>(function(){
function elements(){return Array.prototype.filter.call(document.querySelectorAll('#affiche *, #calques > *'),function(e){
  return !e.closest('[id^="fx-"]')&&!e.closest('#sel-cadre')&&!(e.parentElement&&e.parentElement.closest('[data-calque],[data-arc]'));});}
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
/* texte en arc : le texte est redessiné sur un chemin courbe (SVG) ; on garde l'original pour revenir */
function arc(e,deg){var t=e.getAttribute('data-arc-t')||e.textContent;var cs=getComputedStyle(e),W=e.clientWidth||e.getBoundingClientRect().width,H=e.clientHeight,fs=parseFloat(cs.fontSize)||40;
  var tw=W;if(!e.hasAttribute('data-arc')){var rg=document.createRange();rg.selectNodeContents(e);tw=rg.getBoundingClientRect().width||W;e.setAttribute('data-arc-w',tw);}else tw=parseFloat(e.getAttribute('data-arc-w'))||W;
  var w=Math.max(fs*2,Math.min(W*1.4,tw*1.08)),x0=cs.textAlign==='left'||cs.textAlign==='start'?0:cs.textAlign==='right'||cs.textAlign==='end'?W-w:(W-w)/2;
  var a=Math.min(Math.abs(deg),300)*Math.PI/180,R=w/2/Math.sin(Math.min(a,3.1)/2),f=R-R*Math.cos(a/2);if(a>Math.PI){R=w/2;f=R;}
  var h=Math.ceil(f+fs*1.4),y=deg>0?f+fs*1.05:fs*.95,d=deg>0?'M'+x0+','+y+' A'+R+','+R+' 0 0,1 '+(x0+w)+','+y:'M'+x0+','+y+' A'+R+','+R+' 0 0,0 '+(x0+w)+','+y;
  e.setAttribute('data-arc',deg);e.setAttribute('data-arc-t',t);if(!e.hasAttribute('data-arc-h'))e.setAttribute('data-arc-h',e.innerHTML);
  var id='arc'+Math.random().toString(36).slice(2,8),mt=deg>0?(H-h):0;
  e.innerHTML='<svg viewBox="0 0 '+W+' '+h+'" width="'+W+'" height="'+h+'" style="display:block;overflow:visible;margin-top:'+mt+'px"><path id="'+id+'" d="'+d+'" fill="none"/><text fill="currentColor" text-anchor="middle" style="font:inherit;letter-spacing:inherit"><textPath href="#'+id+'" startOffset="50%%">'+t.replace(/&/g,'&amp;').replace(/</g,'&lt;')+'</textPath></text></svg>';}
function sansArc(e){if(e.hasAttribute('data-arc-h')){e.innerHTML=e.getAttribute('data-arc-h');['data-arc','data-arc-h','data-arc-t','data-arc-w'].forEach(function(a){e.removeAttribute(a);});}}
function appliquer(R){R=R||{};elements().forEach(function(e){
  var i=cle(e);e.setAttribute('data-ri',i);remettre(e);e.removeAttribute('data-ppq');
  e.removeAttribute('data-bg');  var r=R[i];if(!r||!r.arc)sansArc(e);if(!r)return;
  if(r.pp&&e.tagName==='IMG'&&window.__ppPoser){window.__ppPoser(e,r,poser);return;}  /* posé sur un produit : dessiné à part */
  if(r.bw||r.bh){var W0=e.offsetWidth,H0=e.offsetHeight;if(r.bw&&W0){poser(e,'width',(W0*r.bw)+'px');poser(e,'max-width','none');poser(e,'min-width','0');poser(e,'flex','0 0 auto');}if(r.bh&&H0){poser(e,'height',(H0*r.bh)+'px');poser(e,'max-height','none');}}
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
  if(r.ds){var o=r.ds==1?'drop-shadow(0 8px 14px rgba(0,0,0,.35))':r.ds==2?'drop-shadow(0 14px 10px rgba(0,0,0,.55))':'drop-shadow(0 0 14px rgba(255,255,255,.95)) drop-shadow(0 0 4px rgba(255,255,255,.9))',
    b0=e.style.getPropertyValue('filter');poser(e,'filter',((b0&&b0!=='none')?b0+' ':'')+o);}
  if(r.bg){e.setAttribute('data-bg',r.bg);poser(e,'background-repeat','no-repeat');}
  if(r.tc){poser(e,'-webkit-text-stroke',(r.tw||3)+'px '+r.tc);poser(e,'paint-order','stroke fill');}
  if(r.to)poser(e,'text-shadow',r.to==1?'0 4px 10px rgba(0,0,0,.45)':'0 6px 0 rgba(0,0,0,.45), 0 12px 26px rgba(0,0,0,.55)');
  if(r.td){poser(e,'background-image','linear-gradient(180deg,'+r.td[0]+','+r.td[1]+')');poser(e,'-webkit-background-clip','text');
    poser(e,'background-clip','text');poser(e,'-webkit-text-fill-color','transparent');}
  if(r.ta){var A={l:'left',c:'center',r:'right'}[r.ta],J={l:'flex-start',c:'center',r:'flex-end'}[r.ta];poser(e,'text-align',A);
    var dsp=getComputedStyle(e).display;if(dsp.indexOf('flex')>=0){poser(e,getComputedStyle(e).flexDirection.indexOf('column')>=0?'align-items':'justify-content',J);}}
  if(r.ls!=null)poser(e,'letter-spacing',r.ls+'em');
  if(r.lh)poser(e,'line-height',String(r.lh));
  if(r.fr){if(r.fr==='rond'){poser(e,'aspect-ratio','1');poser(e,'object-fit','cover');poser(e,'border-radius','50%%');}
    else if(r.fr==='arrondi'){poser(e,'border-radius','9%%');poser(e,'object-fit','cover');}
    else if(r.fr==='bord'){poser(e,'border','10px solid #fff');poser(e,'box-shadow','0 10px 30px rgba(0,0,0,.25)');}
    else if(r.fr==='tel'){poser(e,'border','14px solid #111');poser(e,'border-radius','12%%');poser(e,'object-fit','cover');poser(e,'aspect-ratio','9 / 17');poser(e,'box-shadow','0 20px 40px rgba(0,0,0,.35)');}}
  if(r.ra&&(r.bz||r.bx!=null||r.by!=null)){var W=e.clientWidth,H=e.clientHeight;
    if(e.tagName==='IMG'){poser(e,'object-position',((r.bx==null?.5:r.bx)*100)+'%% '+((r.by==null?.5:r.by)*100)+'%%');}
    else if(W&&H){var bs=getComputedStyle(e).backgroundSize,iw=1000*r.ra,ih=1000,k=(bs.indexOf('contain')>=0?Math.min(W/iw,H/ih):Math.max(W/iw,H/ih))*(r.bz||1),
      w=iw*k,h=ih*k;poser(e,'background-size',w+'px '+h+'px');poser(e,'background-position',((W-w)*(r.bx==null?.5:r.bx))+'px '+((H-h)*(r.by==null?.5:r.by))+'px');}}
  if(r.arc)poser(e,'overflow','visible');if(r.arc&&(e.hasAttribute('data-arc')||!e.querySelector('img,div,p,li,ul,svg,br')))arc(e,r.arc);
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
function pastilles(){document.querySelectorAll('[data-bg]').forEach(function(e){
  var c=e.getAttribute('data-bg'),sv={};['transform','rotate','scale'].forEach(function(p){sv[p]=[e.style.getPropertyValue(p),e.style.getPropertyPriority(p)];e.style.setProperty(p,'none','important');});
  var b=e.getBoundingClientRect(),rg=document.createRange();rg.selectNodeContents(e);var L=[];
  Array.prototype.forEach.call(rg.getClientRects(),function(q){if(q.width<1)return;var l=L.find(function(x){return Math.abs(x.t-q.top)<q.height*0.5;});
    if(l){l.g=Math.min(l.g,q.left);l.d=Math.max(l.d,q.right);l.b=Math.max(l.b,q.bottom);l.t=Math.min(l.t,q.top);}else L.push({g:q.left,d:q.right,t:q.top,b:q.bottom});});
  ['transform','rotate','scale'].forEach(function(p){if(sv[p][0])e.style.setProperty(p,sv[p][0],sv[p][1]);else e.style.removeProperty(p);});
  var fs=parseFloat(getComputedStyle(e).fontSize)||30,px=fs*0.28,py=fs*0.06,img=[],pos=[],tl=[],col=encodeURIComponent(c);
  L.forEach(function(l){var w=l.d-l.g+2*px,h=l.b-l.t+2*py,rx=Math.min(h/2,fs*0.22);
    img.push('url("data:image/svg+xml,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+h+'"><rect width="'+w+'" height="'+h+'" rx="'+rx+'" fill="'+c+'"/></svg>')+'")');
    pos.push((l.g-b.left-px)+'px '+(l.t-b.top-py)+'px');tl.push(w+'px '+h+'px');});
  if(!img.length)return;poser(e,'background-image',img.join(','));poser(e,'background-position',pos.join(','));poser(e,'background-size',tl.join(','));
  poser(e,'background-color','transparent');poser(e,'background-repeat','no-repeat');poser(e,'overflow','visible');});}
window.__pastilles=pastilles;
function tout(R){R=R||{};window.__ppR=R;Array.prototype.forEach.call(document.querySelectorAll('[id^="fx-pp-"]'),function(c){c.remove();});appliquer(R);fond(R);pastilles();}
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
            for k, bas, haut in (("bz", 1.0, 4.0), ("bx", 0.0, 1.0), ("by", 0.0, 1.0), ("ra", 0.1, 10.0), ("ls", -0.1, 0.6), ("lh", 0.7, 2.5), ("bw", 0.2, 4.0), ("bh", 0.2, 4.0)):
                if r.get(k) is not None and r.get(k) != "":
                    v[k] = max(bas, min(haut, round(float(r[k]), 3)))
            if r.get("arc"):
                v["arc"] = max(-300, min(300, int(r["arc"])))
            if r.get("ta") in ("l", "c", "r"):
                v["ta"] = r["ta"]
            if r.get("fr") in ("rond", "arrondi", "bord", "tel"):
                v["fr"] = r["fr"]
            if r.get("k") in (1, True):
                v["k"] = 1
            if r.get("m") in ("h", "v", "hv"):
                v["m"] = r["m"]
            if r.get("ff") in POLICES_EDITEUR:
                v["ff"] = r["ff"]
            if r.get("fw") in (400, 500, 700, 800, 900):
                v["fw"] = r["fw"]
            if r.get("fi") in (1, 2):
                v["fi"] = r["fi"]
            if isinstance(r.get("g"), int) and 1 <= r["g"] <= 99:
                v["g"] = r["g"]
            if r.get("ds") in (1, 2, 3):
                v["ds"] = r["ds"]
            if COULEUR.match(str(r.get("bg", ""))):
                v["bg"] = r["bg"]
            if r.get("to") in (1, 2):
                v["to"] = r["to"]
            pp = lire_produit(r.get("pp"))
            if pp:
                v["pp"] = pp
            td = r.get("td")
            if isinstance(td, list) and len(td) == 2 and all(COULEUR.match(str(x)) for x in td):
                v["td"] = td
        except (TypeError, ValueError):
            pass
        if v:
            sortie[cle] = v
    return sortie


def lire_produit(pp):
    """« Poser sur un produit » : 4 coins (haut-gauche, haut-droite, bas-droite, bas-gauche, en pixels de l'affiche),
    forme (p plate, c courbée, t tissu), arrondi, relief, lumière, rendu autocollant."""
    if not isinstance(pp, dict) or not isinstance(pp.get("q"), list) or len(pp["q"]) != 8:
        return None
    try:
        sortie = {"q": [max(-2000, min(10000, round(float(x)))) for x in pp["q"]], "f": pp.get("f") if pp.get("f") in ("p", "c", "t") else "p"}
        for k in ("a", "re", "lu"):
            if pp.get(k) is not None and pp.get(k) != "":
                sortie[k] = max(0.0, min(1.0, round(float(pp[k]), 2)))
    except (TypeError, ValueError):
        return None
    if pp.get("st") in (1, True):
        sortie["st"] = 1
    return sortie


def appliquer_retouches(html, retouches, toujours=False):
    """Ajoute le script de retouches. En aperçu (toujours=True) il est mis même vide, pour l'éditeur."""
    if not retouches and not toujours:
        return html
    pp = ""
    if toujours or any(isinstance(r, dict) and r.get("pp") for r in retouches.values()):
        pp = "<script>" + SCRIPT_PRODUIT + "</script>"
    return html.replace("</body>", pp + SCRIPT % json.dumps(retouches) + "</body>", 1)


# ------------------------------------------------------------------ images ajoutées librement (« calques »)
#
# Pour les affiches qui montrent des images sans emplacement prévu : le client ajoute une image
# (photo, logo partenaire, objet détouré…), puis la place et la redimensionne dans l'éditeur.

MAX_CALQUES = 12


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
            if c.get("el") in ELEMENTS_BIBLIO:
                sortie.append({"n": n, "l": l, "el": c["el"]})
            else:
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
        if c.get("el"):  # élément de la bibliothèque (forme, flèche, étiquette…) : couleur = celle du texte de l'élément
            b = ELEMENTS_BIBLIO[c["el"]]
            imgs.append(f'<div data-calque="{c["n"]}" style="position:absolute;left:50%;top:{hauteur // 2}px;transform:translate(-50%,-50%);'
                        f'width:{round(largeur * c["l"])}px;color:#E3141F;line-height:0;pointer-events:auto">'
                        f'<svg viewBox="{b["vb"]}" style="display:block;width:100%;height:auto;overflow:visible">{b["svg"]}</svg></div>')
            continue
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
