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
function elements(){return Array.prototype.filter.call(document.querySelectorAll('#affiche *'),function(e){
  return !e.closest('[id^="fx-"]')&&!e.closest('#sel-cadre');});}
/* Clé stable : chemin de « balise.classes » avec le rang parmi les frères du même genre.
   Ajouter ou enlever un texte facultatif ailleurs ne décale donc pas les retouches. */
function genre(e){return e.tagName.toLowerCase()+'.'+Array.prototype.filter.call(e.classList,function(c){return c!=='fit';}).sort().join('.');}
function cle(e){var morceaux=[];for(var x=e;x&&x.id!=='affiche';x=x.parentElement){var g=genre(x),n=0;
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
