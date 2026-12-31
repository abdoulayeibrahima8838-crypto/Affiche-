"""Aperçus de la galerie avec de vraies images d'exemple (static/exemples, personnes fictives créées par IA).
Lancer depuis la racine : python3 outils/apercus_photos.py [id_modele…]"""
import base64
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import app  # noqa: E402
import creation  # noqa: E402
from PIL import Image  # noqa: E402


def suite(prefixe, noms):
    return {f"{prefixe}{i}": n for i, n in enumerate(noms, 1)}


PHOTOS = {
    "vitrine_vignettes": {"modele_photo": "commercante", **suite("photo_", ["gp_foulard", "gp_voile", "gp_pagne", "gp_voile_noir"])},
    "colonne_chaussures": {**suite("photo_", ["gp_bottine", "gp_derby", "gp_noir"]), "produit": "mocassins"},
    "vedette_grille": {"vedette": "mocassins", "grande": "gp_collection",
                       **suite("photo_", ["gp_derby", "gp_mocassin", "gp_sandale", "gp_bottine", "gp_richelieu", "gp_noir"])},
    "rayon_mode": {"tenues": "scene_abaya"},
    "eventail_boutique": {"personnes": "duo", **suite("cote_", ["gp_broderie", "gp_flacon", "gp_foulard", "gp_voile", "gp_couleurs", "gp_pot"]),
                          **suite("photo_", ["gp_portant", "gp_soins", "gp_pagne", "gp_savon"])},
    "centre_macaron": {"scene": "scene_boutique"},
    "voeux_examens": {"portrait": "etudiante"},
    "grande_vente": {"personne": "abaya", "produit": "cosmetiques"},
    "conseil_alerte": {"personne": "costume"},
    "conseil_nuit": {"visuel": "costume"},
    "conseil_definition": {"personne": "commercante"},
    "conseil_raisons": {"personne": "etudiante"},
}


def uri(nom):
    with open(os.path.join("static", "exemples", nom + ".webp"), "rb") as f:
        return "data:image/webp;base64," + base64.b64encode(f.read()).decode()


for i in sys.argv[1:] or PHOTOS:
    m = app.MODELES[i]
    html = app.html_affiche(m, creation.exemples(m), {k: uri(v) for k, v in PHOTOS[i].items()}, m["couleurs"], apercu=True)
    png = f"static/modeles/{i}.png"
    app.rendre_png(html, m["largeur"], m["hauteur"], png, echelle=0.5)
    im = Image.open(png).convert("RGB")
    im.save(f"static/modeles/v/{i}.webp", "WEBP", quality=82, method=6)
    im.quantize(256, dither=Image.Dither.FLOYDSTEINBERG).save(png, optimize=True)
    print(i, os.path.getsize(png) // 1024, "Ko")
