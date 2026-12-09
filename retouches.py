"""Retouches manuelles de la mise en page : déplacer, agrandir, recolorer ou masquer chaque élément.

Chaque élément de l'affiche reçoit un numéro (ordre du document, couches d'ambiance exclues).
Le téléphone envoie, par numéro : décalage x/y, échelle, couleur du texte, couleur du fond, masqué.
Un petit script, identique dans l'aperçu et dans le rendu final, applique ces réglages :
ce que le client voit est ce qu'il obtient.
"""

import json
import re

COULEUR = re.compile(r"^#[0-9a-fA-F]{6}$")
CLE = re.compile(r"^[a-z0-9._:/-]{1,400}$")

SCRIPT = """<script>(function(){
var PROPS=['translate','scale','color','background','visibility','fill'];
function elements(){return Array.prototype.filter.call(document.querySelectorAll('#affiche *'),function(e){
  return !e.closest('[id^="fx-"]')&&!e.closest('#sel-cadre');});}
/* Clé stable : chemin de « balise.classes » avec le rang parmi les frères du même genre.
   Ajouter ou enlever un texte facultatif ailleurs ne décale donc pas les retouches. */
function genre(e){return e.tagName.toLowerCase()+'.'+Array.prototype.filter.call(e.classList,function(c){return c!=='fit';}).sort().join('.');}
function cle(e){var morceaux=[];for(var x=e;x&&x.id!=='affiche';x=x.parentElement){var g=genre(x),n=0;
  for(var s=x.previousElementSibling;s;s=s.previousElementSibling){if(genre(s)===g&&!(s.id||'').startsWith('fx-'))n++;}
  morceaux.unshift(g+':'+n);}return morceaux.join('/');}
function appliquer(R){R=R||{};elements().forEach(function(e){
  var i=cle(e);e.setAttribute('data-ri',i);
  if(!e.hasAttribute('data-ro')){var o={};PROPS.forEach(function(p){o[p]=e.style.getPropertyValue(p);});e.setAttribute('data-ro',JSON.stringify(o));}
  var o=JSON.parse(e.getAttribute('data-ro'));PROPS.forEach(function(p){if(o[p])e.style.setProperty(p,o[p]);else e.style.removeProperty(p);});
  var r=R[i];if(!r)return;
  if(r.x||r.y)e.style.setProperty('translate',(r.x||0)+'px '+(r.y||0)+'px','important');
  if(r.s&&r.s!==1){e.style.setProperty('scale',String(r.s),'important');e.style.transformOrigin=e.style.transformOrigin||'center';}
  if(r.c){if(e instanceof SVGElement&&e.tagName!=='svg')e.style.setProperty('fill',r.c,'important');else e.style.setProperty('color',r.c,'important');}
  if(r.f)e.style.setProperty('background',r.f,'important');
  if(r.h)e.style.setProperty('visibility','hidden','important');
});}
window.__retouches=appliquer;appliquer(%s);})();</script>"""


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
