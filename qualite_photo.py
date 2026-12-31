"""Contrôle qualité et amélioration douce des photos envoyées (netteté, lumière, contraste, taille).

Mesures faites sur une copie réduite (800 px au plus) :
- netteté : 99e centile de |laplacien| rapporté au contraste (écart-type) — un flou se voit même sur une photo sombre ou terne ;
- luminosité moyenne (0-255) et contraste (écart-type des gris) ;
- taille réelle en pixels.
Seuils réglés sur de vraies photos de téléphone et leurs versions floutées, assombries, ternies.
"""
import io

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

import securite

try:
    import cv2
except Exception:  # pragma: no cover - OpenCV absent : mesures en Pillow
    cv2 = None

NET_FLOUE = 0.35      # en dessous : floue
NET_LEGERE = 0.60     # en dessous : peu nette
LUM_SOMBRE = 70
LUM_CLAIRE = 212
CONTRASTE_TERNE = 30
COTE_MIN = 500        # plus petit côté (px) : en dessous, l'image sera pixelisée sur l'affiche


def _gris_reduit(im):
    g = im.convert("L")
    g.thumbnail((800, 800))
    return np.asarray(g, dtype=np.float32)


def analyser(im):
    """Mesures d'une image PIL (RGB ou RGBA). Les zones transparentes (logo détouré) sont ignorées."""
    largeur, hauteur = im.size
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        rgba = im.convert("RGBA")
        fond = Image.new("RGBA", rgba.size, (128, 128, 128, 255))
        fond.alpha_composite(rgba)
        im = fond.convert("RGB")
    a = _gris_reduit(im)
    if cv2 is not None:
        lap = cv2.Laplacian(a, cv2.CV_32F)
    else:
        lap = np.asarray(Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.FIND_EDGES), dtype=np.float32)
    contraste = float(a.std())
    nettete = float(np.percentile(np.abs(lap), 99)) / max(contraste, 10.0)
    return {"largeur": largeur, "hauteur": hauteur, "nettete": round(nettete, 2),
            "luminosite": round(float(a.mean()), 1), "contraste": round(contraste, 1)}


def defauts(mesures, logo=False):
    """Liste de défauts lisibles (« floue », « sombre »…) ; vide si la photo est bonne.
    Un logo n'est contrôlé que sur sa taille (les aplats ne sont pas un défaut)."""
    if not mesures:
        return []
    d = []
    if not logo:
        if mesures["nettete"] < NET_FLOUE:
            d.append("floue")
        elif mesures["nettete"] < NET_LEGERE:
            d.append("un peu floue")
        if mesures["luminosite"] < LUM_SOMBRE:
            d.append("sombre")
        elif mesures["luminosite"] > LUM_CLAIRE:
            d.append("trop claire")
        if mesures["contraste"] < CONTRASTE_TERNE:
            d.append("terne")
    if min(mesures["largeur"], mesures["hauteur"]) < (200 if logo else COTE_MIN):
        d.append(f"petite ({mesures['largeur']}×{mesures['hauteur']} px)")
    return d


def conseil(defs):
    """Phrase courte à dire à l'utilisateur."""
    if not defs:
        return ""
    if "floue" in defs:
        return "Une photo plus nette donnera un meilleur résultat : l'amélioration automatique ne rattrape pas un vrai flou."
    if any(x in defs for x in ("sombre", "terne", "trop claire", "un peu floue")):
        return "L'option ameliorer peut corriger la lumière, le contraste et un léger manque de netteté."
    return "Une photo plus grande donnera une image plus fine."


def ameliorer(im, mesures=None):
    """Correction douce : niveaux automatiques, lumière des photos sombres, couleurs, netteté et bruit légers.
    Garde la transparence. Ne prétend pas réparer un flou fort."""
    mesures = mesures or analyser(im)
    alpha = None
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        alpha = im.getchannel("A")
    rgb = im.convert("RGB")
    # 1. niveaux automatiques (1 % de chaque côté coupé)
    rgb = ImageOps.autocontrast(rgb, cutoff=1, preserve_tone=True) if "preserve_tone" in ImageOps.autocontrast.__code__.co_varnames \
        else ImageOps.autocontrast(rgb, cutoff=1)
    # 2. photo sombre : courbe gamma pour remonter les tons moyens vers ~118
    moy = float(np.asarray(rgb.convert("L"), dtype=np.float32).mean())
    if moy < 100:
        cible = 118.0
        gamma = max(0.45, min(1.0, np.log(cible / 255) / np.log(max(moy, 8) / 255)))
        table = [min(255, round(255 * (i / 255) ** gamma)) for i in range(256)]
        rgb = rgb.point(table * 3)
        # le bruit des photos sombres ressort : léger débruitage
        if cv2 is not None:
            arr = cv2.fastNlMeansDenoisingColored(np.asarray(rgb)[:, :, ::-1].copy(), None, 3, 3, 7, 15)
            rgb = Image.fromarray(arr[:, :, ::-1])
    elif moy > LUM_CLAIRE:
        rgb = ImageEnhance.Brightness(rgb).enhance(0.92)
    # 3. couleurs un peu plus vives, contraste si terne
    rgb = ImageEnhance.Color(rgb).enhance(1.08)
    if mesures.get("contraste", 99) < CONTRASTE_TERNE + 10:
        rgb = ImageEnhance.Contrast(rgb).enhance(1.12)
    # 4. netteté modérée (adaptée à la taille de l'image)
    rayon = max(1.0, min(3.0, max(rgb.size) / 900))
    rgb = rgb.filter(ImageFilter.UnsharpMask(radius=rayon, percent=70 if mesures.get("nettete", 1) < NET_LEGERE else 45, threshold=3))
    if alpha is not None:
        rgb = rgb.convert("RGBA")
        rgb.putalpha(alpha)
    return rgb


def analyser_octets(donnees):
    try:
        im = ImageOps.exif_transpose(securite.ouvrir_image(io.BytesIO(donnees)))
        im.load()
        return analyser(im)
    except Exception:
        return None
