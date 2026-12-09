"""Créer un nouveau modèle d'affiche (« skill ») à partir d'une affiche jointe.

Claude (Sonnet) regarde l'affiche et écrit un modèle complet : la fiche (champs obligatoires et
facultatifs, photos, étapes) et le gabarit HTML. Le serveur le rend avec des exemples, puis Claude
compare le rendu à l'affiche d'origine et corrige une fois. Le modèle est ensuite renvoyé à
l'interface, où le client le remplit comme les autres.

Sécurité : le gabarit écrit par l'IA est nettoyé (pas de script, pas de ressource externe), rendu
dans un environnement Jinja « bac à sable », et le navigateur de rendu bloque tout accès réseau.
"""

import json
import re
import uuid

from jinja2 import FileSystemLoader, select_autoescape
from jinja2.sandbox import SandboxedEnvironment

FORMATS = {"4:5": (1080, 1350), "3:4": (1080, 1440), "1:1": (1080, 1080), "9:16": (1080, 1920), "A4": (1240, 1754)}

CONSIGNES_CREATION = """Tu es directeur artistique et intégrateur. Un client au Niger montre une affiche qui lui plaît.
Tu crées un MODÈLE réutilisable qui reprend fidèlement sa MISE EN PAGE (positions, proportions, formes,
hiérarchie typographique, couleurs, décor, ambiance), pour que le client y mette SES informations.

Originalité (absolu) : ne recopie jamais les textes, noms, logos, numéros, adresses ni les photos de l'affiche.
Chaque texte devient un champ à remplir avec un exemple générique et neutre ; chaque photo devient un emplacement
de photo ; un logo devient le champ photo « logo ».

Fiche du modèle :
- champs : clé en snake_case ASCII, libellé clair en français, exemple générique, « max » = nombre de caractères qui
  tient VRAIMENT dans la zone à la taille prévue, « requis » vrai pour l'essentiel (titre, contact principal…).
  Un titre sur plusieurs lignes = un champ par ligne. Une liste = un champ par élément (les derniers facultatifs).
- photos : TOUTE zone d'image de l'affiche (personne, produit, lieu, bâtiment, objet, mosaïque, capture, logo de partenaire)
  devient un emplacement de photo, sans exception ; clé en snake_case (« logo » pour le logo), libellé qui dit quoi photographier, « detourer » vrai pour une
  personne ou un objet posé sans fond, faux pour une photo de fond, de lieu ou une capture.
- etapes : 2 à 5 étapes courtes et logiques ; chaque champ et chaque photo dans exactement une étape.
- polices : uniquement parmi la liste fournie, 1 à 3, choisies pour ressembler aux polices de l'affiche.
- couleurs : principale et accent relevées sur l'affiche (#RRGGBB).
- format : le plus proche du format de l'affiche.

Gabarit HTML (Jinja) — respecte exactement ces règles :
- Squelette : <!DOCTYPE html><html lang="fr"><head><meta charset="UTF-8">{% import "_commun/icones.html" as ic %}<style>
  {{ polices|safe }} puis ton CSS</style></head><body><div id="affiche"> … </div></body></html>
- CSS de base : * { box-sizing: border-box; margin: 0; padding: 0; }  body et #affiche aux dimensions exactes du format ;
  #affiche { position: relative; overflow: hidden; } ; :root { --p: {{ c.principale }}; --a: {{ c.accent }}; }
  Les couleurs de marque passent par var(--p) et var(--a) (et color-mix pour les nuances) ; le reste peut être fixe.
- Tout est en position absolue, en pixels, au format choisi. Chaque texte est dans une boîte de largeur ET hauteur fixes
  avec la classe « fit » (.fit { overflow: hidden; min-width: 0; }) : la police est réduite automatiquement si le texte
  est trop long. Une ligne de titre : white-space: nowrap. Un paragraphe : retour à la ligne normal.
- Textes : {{ t.cle }}. Un champ facultatif est entouré de {% if t.cle %} … {% endif %}.
- Photos : {{ ic.photo(p.cle, 'classe', '', apercu, silhouette) }} sur une div positionnée par sa classe, avec
  background-size: cover (fond, lieu) ou contain + background-repeat: no-repeat + background-position: center bottom
  (personne détourée). Logo : {% if p.logo %}<img src="{{ p.logo }}" style="max-width:…;max-height:…">{% endif %}.
- Icônes disponibles : {{ ic.tel('#couleur') }} ic.pin ic.insta ic.mail ic.wa ic.web ic.check, dans une boîte de taille fixe.
- Décor (formes, vagues, cercles, rubans, rayons, étoiles, motifs) : CSS (dégradés, clip-path, border-radius) ou SVG en ligne.
- Interdit : <script>, attributs on…, <link>, <iframe>, @import, url(http…), images externes, polices non listées.
- Lisibilité : contraste suffisant, marges de 40 px au moins sur les bords, aucun texte qui en chevauche un autre ni un visage."""

CONSIGNES_REVUE = """Tu compares le rendu d'un modèle d'affiche (2e image, rempli avec des exemples) à l'affiche d'origine (1re image).
Corrige le gabarit pour que la MISE EN PAGE ressemble davantage à l'originale (positions, proportions, tailles de texte,
formes, couleurs, décor) et corrige tout défaut : texte coupé ou trop petit, chevauchements, zones vides, contraste faible.
Garde les mêmes clés de champs et de photos, les mêmes règles de gabarit, et ne recopie aucun texte, logo ni photo de l'originale.
Renvoie le gabarit complet corrigé, et un court résumé en français de ce que tu as amélioré."""


def outil_creation(polices):
    return {
        "name": "modele_affiche",
        "description": "Modèle d'affiche réutilisable : fiche et gabarit HTML.",
        "input_schema": {"type": "object", "properties": {
            "lisible": {"type": "boolean", "description": "Faux si l'image n'est pas une affiche exploitable."},
            "nom": {"type": "string", "description": "Nom court du modèle, ex. « Promo – titre géant et vague »"},
            "domaine": {"type": "string", "description": "Domaine d'activité, ex. Commerce et mode"},
            "description": {"type": "string", "description": "Pour quoi utiliser ce modèle, une phrase"},
            "format": {"type": "string", "enum": list(FORMATS)},
            "polices": {"type": "array", "items": {"type": "string", "enum": polices}},
            "couleurs": {"type": "object", "properties": {"principale": {"type": "string"}, "accent": {"type": "string"}},
                         "required": ["principale", "accent"]},
            "champs": {"type": "array", "items": {"type": "object", "properties": {
                "cle": {"type": "string"}, "label": {"type": "string"}, "exemple": {"type": "string"},
                "max": {"type": "integer"}, "requis": {"type": "boolean"}}, "required": ["cle", "label", "exemple", "max", "requis"]}},
            "photos": {"type": "array", "items": {"type": "object", "properties": {
                "cle": {"type": "string"}, "label": {"type": "string"}, "detourer": {"type": "boolean"}},
                "required": ["cle", "label", "detourer"]}},
            "etapes": {"type": "array", "items": {"type": "object", "properties": {
                "titre": {"type": "string"}, "champs": {"type": "array", "items": {"type": "string"}},
                "photos": {"type": "array", "items": {"type": "string"}}}, "required": ["titre", "champs", "photos"]}},
            "gabarit": {"type": "string", "description": "Le gabarit HTML Jinja complet"},
        }, "required": ["lisible", "nom", "domaine", "description", "format", "polices", "couleurs", "champs", "photos", "etapes", "gabarit"]},
    }


OUTIL_REVUE = {
    "name": "gabarit_corrige",
    "description": "Gabarit corrigé après comparaison avec l'affiche d'origine.",
    "input_schema": {"type": "object", "properties": {
        "gabarit": {"type": "string"}, "resume": {"type": "string"}}, "required": ["gabarit", "resume"]},
}

CLE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
COULEUR = re.compile(r"^#[0-9a-fA-F]{6}$")


def nettoyer_gabarit(html):
    """Retire tout ce qui pourrait exécuter du code ou joindre internet."""
    html = re.sub(r"<script\b.*?</script\s*>", "", html, flags=re.S | re.I)
    html = re.sub(r"<(script|iframe|object|embed|link|meta(?![^>]*charset)|base|form|input)\b[^>]*>", "", html, flags=re.I)
    html = re.sub(r"\son[a-z]+\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", "", html, flags=re.I)
    html = re.sub(r"@import[^;]*;", "", html, flags=re.I)
    html = re.sub(r"url\(\s*['\"]?\s*(https?:|//|javascript:)[^)]*\)", "none", html, flags=re.I)
    html = re.sub(r"(src|href)\s*=\s*(['\"])\s*(https?:|//|javascript:)[^'\"]*\2", r'\1=""', html, flags=re.I)
    # les imports Jinja ne peuvent viser que les icônes communes
    html = re.sub(r"{%-?\s*(include|extends|from)\b[^%]*%}", "", html)
    html = re.sub(r"{%-?\s*import\s+(?!\"_commun/icones\.html\"|'_commun/icones\.html')[^%]*%}", "", html)
    return html


def valider_fiche(brut, polices_dispo):
    """Contrôle et normalise la fiche écrite par l'IA. Lève ValueError si inutilisable."""
    largeur, hauteur = FORMATS.get(brut.get("format"), FORMATS["4:5"])
    champs, vus = [], set()
    for ch in brut.get("champs") or []:
        cle = str(ch.get("cle", "")).strip().lower()
        if not CLE.match(cle) or cle in vus:
            continue
        vus.add(cle)
        champs.append({"cle": cle, "label": str(ch.get("label") or cle)[:60], "exemple": str(ch.get("exemple") or "")[:160],
                       "max": max(4, min(220, int(ch.get("max") or 30))), **({"requis": True} if ch.get("requis") else {})})
    photos = []
    for ph in brut.get("photos") or []:
        cle = str(ph.get("cle", "")).strip().lower()
        if not CLE.match(cle) or cle in vus:
            continue
        vus.add(cle)
        photos.append({"cle": cle, "label": str(ph.get("label") or cle)[:60], "detourer": bool(ph.get("detourer"))})
    if not champs:
        raise ValueError("aucun champ")
    if not any(c.get("requis") for c in champs):
        champs[0]["requis"] = True
    cles_ch, cles_ph = {c["cle"] for c in champs}, {p["cle"] for p in photos}
    etapes, places = [], set()
    for et in (brut.get("etapes") or [])[:6]:
        c = [x for x in et.get("champs") or [] if x in cles_ch and x not in places]
        p = [x for x in et.get("photos") or [] if x in cles_ph and x not in places]
        places.update(c + p)
        if c or p:
            etapes.append({"titre": str(et.get("titre") or "Vos informations")[:40], "champs": c, "photos": p})
    reste_c = [c["cle"] for c in champs if c["cle"] not in places]
    reste_p = [p["cle"] for p in photos if p["cle"] not in places]
    if reste_c or reste_p:
        etapes.append({"titre": "Autres informations", "champs": reste_c, "photos": reste_p})
    couleurs = brut.get("couleurs") or {}
    polices = [p for p in brut.get("polices") or [] if p in polices_dispo][:3] or ["Montserrat", "Poppins"]
    return {
        "id": "perso_" + uuid.uuid4().hex[:10], "perso": True,
        "nom": str(brut.get("nom") or "Mon modèle")[:60], "categorie": "perso",
        "domaine": str(brut.get("domaine") or "Mes modèles")[:40],
        "description": str(brut.get("description") or "")[:240],
        "largeur": largeur, "hauteur": hauteur, "polices": polices,
        "couleurs": {"principale": couleurs.get("principale") if COULEUR.match(str(couleurs.get("principale", ""))) else "#1F5FD0",
                     "accent": couleurs.get("accent") if COULEUR.match(str(couleurs.get("accent", ""))) else "#F4B740"},
        "champs": champs, "photos": photos, "etapes": etapes,
    }


def environnement(dossier_modeles):
    """Jinja en bac à sable : un gabarit écrit par l'IA ne peut rien faire d'autre que remplir l'affiche."""
    return SandboxedEnvironment(loader=FileSystemLoader(dossier_modeles), autoescape=select_autoescape(["html"]))


def valider_modele_client(m, polices_dispo):
    """Un modèle perso renvoyé par le téléphone (gardé chez le client) : on revérifie tout."""
    if not isinstance(m, dict) or not str(m.get("id", "")).startswith("perso_") or not isinstance(m.get("gabarit"), str):
        raise ValueError("modèle invalide")
    if len(m["gabarit"]) > 60000:
        raise ValueError("gabarit trop long")
    fiche = valider_fiche({**m, "format": next((k for k, v in FORMATS.items() if v == (m.get("largeur"), m.get("hauteur"))), "4:5")},
                          polices_dispo)
    fiche["id"] = re.sub(r"[^a-z0-9_]", "", str(m["id"]))[:20]
    fiche["nom"], fiche["domaine"], fiche["description"] = (str(m.get(k) or fiche[k])[:240] for k in ("nom", "domaine", "description"))
    fiche["etapes"] = fiche["etapes"]
    fiche["gabarit"] = nettoyer_gabarit(m["gabarit"])
    return fiche


def exemples(modele):
    return {c["cle"]: c.get("exemple", "") for c in modele["champs"]}


def json_court(m):
    return json.dumps({k: m[k] for k in ("nom", "largeur", "hauteur", "champs", "photos")}, ensure_ascii=False)
