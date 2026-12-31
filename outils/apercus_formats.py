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
    for f in m["formats"]:
        l, h = formats.TAILLES[f]
        app.rendre_png(formats.recomposer(base, m, f), l, h, f"{dossier}/{i}_{f}.png", echelle=1)
    print(i)
