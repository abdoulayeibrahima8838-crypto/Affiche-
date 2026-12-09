"""Retouches manuelles de la mise en page : déplacer, agrandir, recolorer ou masquer chaque élément.

Chaque élément de l'affiche reçoit un numéro (ordre du document, couches d'ambiance exclues).
Le téléphone envoie, par numéro : décalage x/y, échelle, couleur du texte, couleur du fond, masqué.
Un petit script, identique dans l'aperçu et dans le rendu final, applique ces réglages :
ce que le client voit est ce qu'il obtient.
"""

import json
import re

COULEUR = re.compile(r"^#[0-9a-fA-F]{6}$")
CLE = re.compile(r"^(@fond|[a-z0-9._:/-]{1,400})$")

SCRIPT = """<script>(function(){
function elements(){return Array.prototype.filter.call(document.querySelectorAll('#affiche *, #calques > img'),function(e){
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
  if(r.s&&r.s!==1)poser(e,'scale',String(r.s));
  if(r.c){if(e instanceof SVGElement&&e.tagName!=='svg')poser(e,'fill',r.c);else poser(e,'color',r.c);}
  if(r.f){poser(e,'background-color',r.f);poser(e,'background-image','none');}
  if(r.h)poser(e,'visibility','hidden');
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
        except (TypeError, ValueError):
            continue
        for k in ("c", "f"):
            if COULEUR.match(str(r.get(k, ""))):
                v[k] = r[k]
        if r.get("h"):
            v["h"] = 1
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
            sortie.append({"n": n, "l": l})
    return sortie


def appliquer_calques(html, calques, sources, largeur, hauteur):
    """Pose les images ajoutées au-dessus du modèle, centrées au départ ; l'éditeur les déplace ensuite."""
    imgs = []
    for c in calques:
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
