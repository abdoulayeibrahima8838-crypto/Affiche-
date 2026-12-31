"""Vrai changement de format : l'affiche est recomposée pour un statut ou un carré, au lieu d'être posée sur un fond.

Chaque modèle qui le permet porte ses plans dans modele.json, clé « formats » (voir outils/formats_lot4.py)."""
import json

TAILLES = {"story": (1080, 1920), "carre": (1080, 1080)}

# Replace les blocs nommés (data-z). « zoom » agrandit textes, traits et marges ensemble, et laisse libres
# translate/scale/rotate, utilisés par les retouches du client : elles suivent donc le bloc.
SCRIPT = """<script>(function(R,L,H){
var A=document.getElementById('affiche');if(!A)return;
function n(v){v=parseFloat(v);return isNaN(v)?0:v;}
// « b3 » : bloc nommé (data-z) ; « .titre » : classe d'un bloc direct de l'affiche ; « .titre@2 » : le deuxième
function blocs(nom){if(/^[\\w-]+$/.test(nom)&&nom!=='svg')return Array.from(A.querySelectorAll('[data-z="'+nom+'"]'));
  var p=nom.split('@'),l=Array.from(A.children).filter(function(e){return e.matches(p[0]);});return p[1]?l.slice(p[1]-1,p[1]):l;}
var T=[];R.forEach(function(r){r.n.forEach(function(nom){blocs(nom).forEach(function(e){
  var c=getComputedStyle(e);T.push([e,r,e.offsetLeft===undefined?n(c.left):e.offsetLeft,e.offsetTop===undefined?n(c.top):e.offsetTop]);});});});
T.forEach(function(t){var e=t[0],r=t[1],z=r.z,x,y,s=e.style;
  if(r.r){if(e.tagName==='svg')e.setAttribute('preserveAspectRatio','none');x=r.r[0];y=r.r[1];s.width=r.r[2]/z+'px';s.height=r.r[3]/z+'px';}
  else{x=(t[2]-r.de[0])*z+r.a[0];y=(t[3]-r.de[1])*z+r.a[1];}
  // bloc tendu entre deux bords (left + right, top + bottom) : sa taille est gardée quand on le détache
  if(!r.r){var c=getComputedStyle(e),w=c.width,h=c.height;s.left=c.left;s.top=c.top;s.right='auto';s.bottom='auto';
    if(Math.abs(n(getComputedStyle(e).width)-n(w))>1)s.width=w;if(Math.abs(n(getComputedStyle(e).height)-n(h))>1)s.height=h;}
  s.right='auto';s.bottom='auto';s.left=x/z+'px';s.top=y/z+'px';if(z!==1)s.zoom=z;});
[A,document.body].forEach(function(e){e.style.width=L+'px';e.style.height=H+'px';});
})(%s,%d,%d);</script>"""


def possible(modele, fmt):
    return fmt in TAILLES and bool((modele.get("formats") or {}).get(fmt))


def recomposer(html, modele, fmt):
    l, h = TAILLES[fmt]
    regles = json.dumps(modele["formats"][fmt], separators=(",", ":")).replace("<", "\\u003c")
    return html.replace("</body>", SCRIPT % (regles, l, h) + "</body>", 1)


def suivre_ajouts(retouches, modele, fmt):
    """Textes et images ajoutés par le client : même place relative dans le nouveau format."""
    l, h = TAILLES[fmt]
    kx, ky = l / modele["largeur"], h / modele["hauteur"]
    sortie = {}
    for cle, r in (retouches or {}).items():
        if cle.startswith("calque:") and isinstance(r, dict) and "pp" not in r:
            r = dict(r)
            if r.get("x"):
                r["x"] = round(r["x"] * kx)
            if r.get("y"):
                r["y"] = round(r["y"] * ky)
            if ky < 1:
                r["s"] = round((r.get("s") or 1) * ky, 3)
        sortie[cle] = r
    return sortie


def etirer_effets(effets, modele, fmt):
    """Confettis, ballons… : répartis sur toute la nouvelle surface."""
    if not effets or not effets.get("placements"):
        return effets
    l, h = TAILLES[fmt]
    kx, ky = l / modele["largeur"], h / modele["hauteur"]
    return {**effets, "placements": [{**p, "x": p["x"] * kx, "y": p["y"] * ky} for p in effets["placements"]]}
