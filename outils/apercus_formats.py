"""Planche de contrôle des autres formats : python3 outils/apercus_formats.py dossier [id…]"""
import os
import sys

dossier, ids = sys.argv[1], sys.argv[2:]
sys.argv = [sys.argv[0], "vitrine_vignettes"]
from apercus_photos import PHOTOS, SANS_SILHOUETTE, TEXTES, app, creation, uri  # noqa: E402
import formats  # noqa: E402
from PIL import Image  # noqa: E402

os.makedirs(dossier, exist_ok=True)
for i in ids or [k for k, m in app.MODELES.items() if m.get("formats")]:
    m = app.MODELES[i]
    base = app.html_affiche(m, {**creation.exemples(m), **TEXTES.get(i, {})}, {k: uri(v) for k, v in PHOTOS.get(i, {}).items()}, m["couleurs"], apercu=i not in SANS_SILHOUETTE)
    vues = [Image.open(f"static/modeles/{i}.png").convert("RGB")]
    for f in ("story", "carre"):
        l, h = formats.TAILLES[f]
        p = f"{dossier}/{i}_{f}.png"
        app.rendre_png(formats.recomposer(base, m, f), l, h, p, echelle=1)
        vues.append(Image.open(p).convert("RGB"))
    H = 1100
    vues = [v.resize((round(v.width * (H if n else 700) / v.height) if n < 2 else 800, (H if n else 700) if n < 2 else 800)) for n, v in enumerate(vues)]
    pl = Image.new("RGB", (sum(v.width for v in vues) + 40, H), "#888")
    x = 0
    for v in vues:
        pl.paste(v, (x, 0)); x += v.width + 20
    pl.save(f"{dossier}/pl_{i}.jpg", quality=85)
    print(i)
