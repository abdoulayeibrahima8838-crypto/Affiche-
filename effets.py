"""Ambiance d'une affiche : lumières, zones sombres, ombres, halo et éléments créatifs.

Fonctionne sur tous les modèles sans les modifier :
- une couche « dessous » est insérée comme premier enfant de #affiche : au-dessus du fond,
  mais derrière les photos et les textes (étincelles, bokeh, rayons…) ;
- une couche « dessus » est ajoutée en fin de page : lumières et zones sombres, très douces,
  et les éléments quand le fond est une grande photo qui cacherait la couche du dessous ;
- un petit script ajoute halo et ombre aux photos détourées (marquées « #fx-d »).

Les positions des éléments sont calculées dans le téléphone (pour éviter les textes)
et envoyées avec la demande ; ici on se contente de les valider et de les dessiner.
"""

import json

AMBIANCES = {
    "naturel": {"lumiere": 0, "ombre": 0, "sombre": 0, "halo": 0, "elements": "aucun", "teinte": "chaude"},
    "lumineux": {"lumiere": 2, "ombre": 1, "sombre": 0, "halo": 1, "elements": "etincelles", "teinte": "chaude"},
    "contraste": {"lumiere": 1, "ombre": 2, "sombre": 2, "halo": 0, "elements": "aucun", "teinte": "froide"},
    "festif": {"lumiere": 1, "ombre": 1, "sombre": 0, "halo": 1, "elements": "confettis", "teinte": "accent"},
    "premium": {"lumiere": 1, "ombre": 1, "sombre": 1, "halo": 1, "elements": "bokeh", "teinte": "or"},
}
ELEMENTS = ("aucun", "etincelles", "bokeh", "confettis", "formes", "rayons")
TEINTES = {
    "chaude": ("255,190,90", "255,232,160"),
    "froide": ("140,205,255", "255,255,255"),
    "or": ("242,180,92", "255,226,150"),
    "accent": (None, "255,255,255"),  # None : couleur d'accent du modèle
}
LOGOS = ("logo", "ecusson")


def lire_effets(brut):
    """Valide les effets reçus du téléphone. Renvoie None si rien à faire."""
    if isinstance(brut, str):
        try:
            brut = json.loads(brut or "{}")
        except ValueError:
            return None
    if not isinstance(brut, dict):
        return None
    base = dict(AMBIANCES.get(brut.get("ambiance"), AMBIANCES["naturel"]))
    e = {"ambiance": brut.get("ambiance") if brut.get("ambiance") in AMBIANCES else "perso"}
    for k in ("lumiere", "ombre", "sombre", "halo"):
        try:
            e[k] = max(0, min(2, int(brut.get(k, base[k]))))
        except (TypeError, ValueError):
            e[k] = base[k]
    e["elements"] = brut.get("elements") if brut.get("elements") in ELEMENTS else base["elements"]
    e["teinte"] = brut.get("teinte") if brut.get("teinte") in TEINTES else base["teinte"]
    e["couche"] = "dessus" if brut.get("couche") == "dessus" else "dessous"
    pts = []
    for p in (brut.get("placements") or [])[:60]:
        try:
            pts.append({"x": float(p["x"]), "y": float(p["y"]), "s": max(4.0, min(400.0, float(p["s"]))),
                        "r": float(p.get("r", 0)) % 360, "c": int(p.get("c", 0)) % 5, "v": int(p.get("v", 0)) % 3,
                        "o": max(0.1, min(1.0, float(p.get("o", 1))))})
        except (KeyError, TypeError, ValueError):
            continue
    e["placements"] = pts
    if not any(e[k] for k in ("lumiere", "ombre", "sombre", "halo")) and (e["elements"] == "aucun" or not pts):
        return None
    return e


def marquer_photos(photos, modele=None):
    """Marque les photos détourées (PNG transparent, place prévue pour un détourage, hors logos) pour le halo et l'ombre."""
    detourees = {p["cle"] for p in (modele or {}).get("photos", []) if p.get("detourer")} if modele else None
    return {cle: (v + "#fx-d" if v.startswith("data:image/png") and not cle.startswith(LOGOS)
                  and (detourees is None or cle in detourees) else v)
            for cle, v in photos.items()}


def _couleur(c, accent):
    return ["var(--a)", "var(--p)", "#ffffff", "#FF5A5F", "#3BC9DB"][c] if accent else \
        ["#FFD45A", "#ffffff", "var(--a)", "#FFB347", "#FFE9A8"][c]


def _element(type_, p):
    x, y, s, r, o = p["x"], p["y"], p["s"], p["r"], p["o"]
    pos = f"position:absolute;left:{x - s / 2:.0f}px;top:{y - s / 2:.0f}px;width:{s:.0f}px;height:{s:.0f}px;opacity:{o:.2f};"
    if type_ == "etincelles":
        coul = _couleur(p["c"] % 3, False)
        return (f'<svg style="{pos}overflow:visible;filter:drop-shadow(0 0 {s / 4:.0f}px {coul})" viewBox="0 0 100 100">'
                f'<path d="M50 0 C54 38 62 46 100 50 C62 54 54 62 50 100 C46 62 38 54 0 50 C38 46 46 38 50 0Z" fill="{coul}"/></svg>')
    if type_ == "bokeh":
        coul = ["rgba(255,226,150,.55)", "rgba(255,255,255,.45)", "rgba(242,180,92,.5)"][p["c"] % 3]
        return f'<div style="{pos}border-radius:50%;background:radial-gradient(circle,{coul} 0%,{coul} 45%,transparent 70%);filter:blur({s / 14:.1f}px)"></div>'
    if type_ == "confettis":
        coul = _couleur(p["c"], True)
        h = s * (0.45 if p["v"] else 1)
        return (f'<div style="position:absolute;left:{x - s / 2:.0f}px;top:{y - h / 2:.0f}px;width:{s:.0f}px;height:{h:.0f}px;'
                f'opacity:{o:.2f};background:{coul};border-radius:{2 if p["v"] else s / 2:.0f}px;transform:rotate({r:.0f}deg);'
                f'box-shadow:0 2px 4px rgba(0,0,0,.15)"></div>')
    if type_ == "formes":
        if p["v"] == 0:
            return f'<div style="{pos}border-radius:50%;border:{max(3, s / 22):.0f}px solid rgba(255,255,255,.55)"></div>'
        if p["v"] == 1:
            return (f'<div style="{pos}background-image:radial-gradient(rgba(255,255,255,.6) 22%,transparent 26%);'
                    f'background-size:{s / 5:.0f}px {s / 5:.0f}px"></div>')
        return (f'<svg style="{pos}" viewBox="0 0 100 100"><path d="M50 15V85M15 50H85" stroke="var(--a)" '
                f'stroke-width="12" stroke-linecap="round" transform="rotate({r:.0f} 50 50)"/></svg>')
    if type_ == "rayons":
        t = 2.4 * s
        return (f'<div style="position:absolute;left:{x - t / 2:.0f}px;top:{y - t / 2:.0f}px;width:{t:.0f}px;height:{t:.0f}px;'
                f'opacity:{o:.2f};mix-blend-mode:screen;border-radius:50%;'
                f'background:repeating-conic-gradient(from {r:.0f}deg,rgba(255,255,255,.55) 0deg 4deg,transparent 4deg 15deg);'
                f'-webkit-mask:radial-gradient(circle,#000 8%,transparent 68%);mask:radial-gradient(circle,#000 8%,transparent 68%)"></div>')
    return ""


def _lumieres(e, largeur, hauteur):
    morceaux = []
    n = e["lumiere"]
    if n:
        c1, c2 = TEINTES[e["teinte"]]
        c1 = c1 or c2
        a = 0.28 * n
        morceaux.append(
            f'<div style="position:absolute;inset:0;mix-blend-mode:screen;background:'
            f'radial-gradient(ellipse 22% 18% at 90% 7%,rgba(255,250,235,{min(1, a * 1.6):.2f}),transparent 70%),'
            f'radial-gradient(ellipse 55% 45% at 92% 6%,rgba({c2},{a * 0.8:.2f}),transparent 70%),'
            f'radial-gradient(ellipse 40% 35% at 6% 52%,rgba({c2},{a * 0.6:.2f}),transparent 70%),'
            f'linear-gradient(125deg,rgba({c2},{a * 0.35:.2f}) 0%,transparent 30%)"></div>')
        morceaux.append(f'<div style="position:absolute;inset:0;mix-blend-mode:soft-light;opacity:{0.16 * n:.2f};'
                        f'background:radial-gradient(ellipse 70% 55% at 88% 8%,rgb({c1}),transparent 75%)"></div>')
        if e["teinte"] == "accent":
            morceaux.append(f'<div style="position:absolute;inset:0;mix-blend-mode:soft-light;opacity:{0.25 * n:.2f};'
                            f'background:radial-gradient(ellipse 60% 50% at 85% 10%,var(--a),transparent 70%)"></div>')
    n = e["sombre"]
    if n:
        morceaux.append(
            f'<div style="position:absolute;inset:0;background:'
            f'radial-gradient(ellipse 85% 75% at 50% 45%,transparent 55%,rgba(0,0,0,{0.22 * n:.2f}) 100%),'
            f'linear-gradient(180deg,rgba(0,0,0,{0.10 * n:.2f}) 0%,transparent 18%,transparent 78%,rgba(0,0,0,{0.14 * n:.2f}) 100%)"></div>')
    return "".join(morceaux)


SCRIPT_PHOTOS = """<script>(function(){var h=%d,o=%d;if(!h&&!o)return;
document.querySelectorAll('#affiche *').forEach(function(e){var s=getComputedStyle(e);
var m=(e.tagName==='IMG'&&(e.getAttribute('src')||'').indexOf('#fx-d')>=0)||s.backgroundImage.indexOf('#fx-d')>=0;
if(!m||s.filter.indexOf('blur')>=0)return;var f=s.filter==='none'?'':s.filter;
if(h)f+=' drop-shadow(0 0 '+(18*h)+'px rgba(255,255,255,'+(0.35*h)+'))';
if(o)f+=' drop-shadow('+(6*o)+'px '+(16*o)+'px '+(14*o)+'px rgba(0,0,0,'+(0.22*o)+'))';
e.style.filter=f.trim();});})();</script>"""


def appliquer_effets(html, e, largeur, hauteur):
    """Ajoute l'ambiance au HTML d'une affiche déjà rendue."""
    if not e:
        return html
    elems = ""
    if e["elements"] != "aucun":
        elems = "".join(_element(e["elements"], p) for p in e["placements"])
    cadre = f"position:absolute;left:0;top:0;width:{largeur}px;height:{hauteur}px;overflow:hidden;pointer-events:none;"
    dessous = f'<div id="fx-dessous" style="{cadre}">{elems}</div>' if elems and e["couche"] == "dessous" else ""
    dessus_contenu = (elems if e["couche"] == "dessus" else "") + _lumieres(e, largeur, hauteur)
    dessus = f'<div id="fx-dessus" style="{cadre}z-index:50">{dessus_contenu}</div>' if dessus_contenu else ""
    if dessous:
        i = html.find('id="affiche"')
        if i >= 0:
            fin = html.find(">", i) + 1
            html = html[:fin] + dessous + html[fin:]
    script = SCRIPT_PHOTOS % (e["halo"], e["ombre"])
    return html.replace("</body>", dessus + script + "</body>", 1)
