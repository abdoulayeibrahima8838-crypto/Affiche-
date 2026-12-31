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
import threading
import time
import uuid
from itertools import islice

from jinja2 import FileSystemLoader, nodes, pass_context, pass_eval_context, select_autoescape
from jinja2.runtime import markup_join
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
    """Premier tri sur la source du gabarit. La vraie protection est le nettoyage par liste blanche de la page
    remplie (app.html_perso → connecteur.nettoyer_page)."""
    if re.search(r"</script", html, re.I):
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


def segments_mev(texte):
    """Découpe un texte autour des *mots en valeur* : les morceaux de rang pair sont à mettre en valeur.
    « ** » compte comme « * » ; un astérisque resté seul est retiré (il ne colore pas la fin du texte)."""
    s = str(texte or "").replace("**", "*")
    if s.count("*") % 2:
        i = s.rfind("*")
        s = s[:i] + s[i + 1:]
    return s.split("*")


# ------------------------------------------------------------------ gabarit d'un visiteur : exécution bornée
TOURS_MAX, APPELS_MAX, TEXTE_MAX, PAGE_MAX, DUREE_MAX = 3000, 3000, 20000, 1_000_000, 10
METHODES_OK = {"split", "rsplit", "splitlines", "strip", "lstrip", "rstrip", "upper", "lower", "title", "capitalize", "startswith",
               "endswith", "find", "index", "count", "items", "keys", "values", "get", "isdigit", "partition", "replace"}
_etat = threading.local()


class GabaritTropLourd(ValueError):
    pass


def _compter(quoi, n=1):
    """Compteurs d'un remplissage : tours de boucle et appels, avec une durée maximale."""
    e = getattr(_etat, "compte", None)
    if e is None:
        return
    e[quoi] = e.get(quoi, 0) + n
    if e[quoi] > (TOURS_MAX if quoi == "tours" else APPELS_MAX) or time.time() > e["fin"]:
        raise GabaritTropLourd("gabarit trop lourd")


def _mesurer(v, maxi=TEXTE_MAX):
    if isinstance(v, (str, list, tuple, dict, range)) and len(v) > maxi:
        raise GabaritTropLourd("gabarit trop lourd")
    return v


@pass_context
def _filtre_boucle(contexte, valeurs):
    liste = list(islice(valeurs, 501))
    _mesurer(liste, 500)
    _compter("tours", len(liste) + 1)
    return liste


@pass_context
def _filtre_coller(contexte, morceaux):
    if sum(len(str(x)) for x in morceaux) > TEXTE_MAX:
        raise GabaritTropLourd("gabarit trop lourd")
    return markup_join(morceaux)


def _remplacer(s, ancien, nouveau, nombre=-1):
    s, ancien, nouveau = (x if isinstance(x, str) else str(x) for x in (s, ancien, nouveau))
    if len(s) + s.count(ancien) * len(nouveau) > TEXTE_MAX:
        raise GabaritTropLourd("gabarit trop lourd")
    return s.replace(ancien, nouveau, -1 if nombre is None else nombre)


class GabaritBorne(SandboxedEnvironment):
    """Bac à sable Jinja où un gabarit ne peut ni tourner sans fin, ni remplir la mémoire :
    boucles comptées, textes et nombres plafonnés, méthodes choisies, durée maximale."""
    intercepted_binops = frozenset(["+", "*", "**", "%"])

    def _parse(self, source, name, filename):
        arbre = super()._parse(source, name, filename)
        if name is None:  # gabarit d'un visiteur (nos fichiers communs ont un nom)
            for n in list(arbre.find_all((nodes.For, nodes.Concat))):
                if isinstance(n, nodes.For):
                    n.iter = nodes.Filter(n.iter, "_boucle", [], [], None, None, lineno=n.lineno)
                else:
                    n.nodes = [nodes.Filter(nodes.List(n.nodes, lineno=n.lineno), "_coller", [], [], None, None, lineno=n.lineno)]
            arbre.set_environment(self)
        return arbre

    def call_binop(self, context, operator, left, right):
        nombres = isinstance(left, (int, float)) and isinstance(right, (int, float))
        if operator == "+" and not nombres:
            if isinstance(left, (str, list, tuple)) and isinstance(right, (str, list, tuple)) and len(left) + len(right) > TEXTE_MAX:
                raise GabaritTropLourd("gabarit trop lourd")
        elif not nombres or abs(left) > 1e9 or abs(right) > (1e9 if operator != "**" else 8):
            raise GabaritTropLourd("gabarit trop lourd")
        return super().call_binop(context, operator, left, right)

    def call(self, contexte, objet, *args, **kwargs):
        _compter("appels")
        porteur, nom = getattr(objet, "__self__", None), getattr(objet, "__name__", "")
        if nom in ("format", "format_map") or (isinstance(porteur, (str, bytes, int, float, list, tuple, dict)) and nom not in METHODES_OK):
            raise GabaritTropLourd("fonction non permise dans un gabarit")
        if nom == "replace" and isinstance(porteur, str):
            return type(porteur)(_remplacer(porteur, *args, **kwargs))
        return _mesurer(super().call(contexte, objet, *args, **kwargs), PAGE_MAX)


def remplir_perso(env, gabarit, **valeurs):
    """Remplit le gabarit d'un visiteur dans des limites fixes. Lève une erreur s'il les dépasse."""
    _etat.compte = {"fin": time.time() + DUREE_MAX}
    try:
        sortie, taille = [], 0
        for morceau in env.from_string(gabarit).generate(**valeurs):
            taille += len(morceau)
            if taille > PAGE_MAX:
                raise GabaritTropLourd("gabarit trop lourd")
            sortie.append(morceau)
        return "".join(sortie)
    finally:
        _etat.compte = None


def environnement(dossier_modeles):
    """Jinja en bac à sable : un gabarit écrit par l'IA ne peut rien faire d'autre que remplir l'affiche."""
    env = GabaritBorne(loader=FileSystemLoader(dossier_modeles), autoescape=select_autoescape(["html"]))
    env.filters["mev"] = segments_mev
    env.globals["icone_contact"] = icone_contact
    env.globals["range"] = lambda *a: _mesurer(range(*a), 500)
    for nom in ("lipsum", "cycler", "joiner"):
        env.globals.pop(nom, None)
    for nom in ("attr", "center", "format", "indent", "pprint", "tojson", "urlize", "wordwrap", "xmlattr", "batch", "slice", "filesizeformat"):
        env.filters.pop(nom, None)  # peuvent fabriquer un texte ou une liste démesurés
    joindre = env.filters["join"]

    @pass_eval_context
    def join(ctx, valeurs, d="", attribute=None):
        valeurs = list(islice(valeurs, 501))
        if len(valeurs) > 500 or sum(len(str(v)) for v in valeurs) + len(valeurs) * len(str(d)) > TEXTE_MAX:
            raise GabaritTropLourd("gabarit trop lourd")
        return joindre(ctx, valeurs, d, attribute)

    env.filters.update({"_boucle": _filtre_boucle, "_coller": _filtre_coller, "replace": _remplacer, "join": join})
    return env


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

# ---------------------------------------------------------------------------
# Icône d'un contact d'après son contenu : site web, compte de réseau, téléphone, e-mail…
_ICONES_CONTACT = {
    "web": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
    "instagram": '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r=".6"/>',
    "facebook": '<rect x="3" y="3" width="18" height="18" rx="4"/><path d="M15.5 7.5h-1.8A1.7 1.7 0 0 0 12 9.2V21M9 12.5h6"/>',
    "tiktok": '<path d="M13.5 3v11.6a3.6 3.6 0 1 1-3.6-3.6"/><path d="M13.5 3c.4 2.7 2.4 4.7 5.2 5"/>',
    "youtube": '<rect x="2.5" y="5.5" width="19" height="13" rx="4"/><path d="m10 9 5 3-5 3z"/>',
    "whatsapp": '<path d="M3 21l1.6-5A9 9 0 1 1 8 19.4z"/><path d="M9 9c0 3 3 6 6 6l1.5-1.5-2-1-1 1c-1-.5-2-1.5-2.5-2.5l1-1-1-2z"/>',
    "tel": '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2z"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
    "reseau": '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/>',
    "boutique": '<path d="M3.5 9.5 5 4h14l1.5 5.5M4.5 9.5V20h15V9.5M3.5 9.5h17M9.5 20v-5.5h5V20"/>',
}
_RE_DOMAINE = re.compile(r"^(?:https?://)?(?:www\.)?[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*\.[a-z]{2,}(?:[/?#]\S*)?$")
_RE_MAIL = re.compile(r"^[\w.+-]+@[\w-]+(?:\.[\w-]+)+$")


def type_contact(texte, defaut="reseau"):
    """« web », « instagram », « facebook », « tiktok », « youtube », « whatsapp », « tel », « mail » ou « reseau »."""
    t = str(texte or "").strip().lower()
    if not t:
        return "boutique"
    for cle, mots in (("facebook", ("facebook", "fb.com", "fb.me")), ("tiktok", ("tiktok",)), ("youtube", ("youtube", "youtu.be")),
                      ("whatsapp", ("whatsapp", "wa.me")), ("instagram", ("instagram", "insta ", "instagr.am"))):
        if any(m in t for m in mots):
            return cle
    if re.match(r"^ig\s*[:/]", t):
        return "instagram"
    premier = re.split(r"\s+[|·•/]\s+|\s{2,}", t)[0].strip()
    if _RE_MAIL.match(premier):
        return "mail"
    chiffres = re.sub(r"\D", "", premier)
    if len(chiffres) >= 8 and re.fullmatch(r"[+\d\s().-]+", premier):
        return "tel"
    if premier.startswith(("http://", "https://", "www.")) or _RE_DOMAINE.match(premier):
        return "web"
    return defaut


def icone_contact(texte, c="currentColor", defaut="reseau", taille=None):
    """Pictogramme SVG adapté au contenu (globe pour un site, téléphone pour un numéro…)."""
    from markupsafe import Markup
    genre = type_contact(texte, defaut)
    dim = ' width="%d" height="%d"' % (int(taille), int(taille)) if taille else ""
    return Markup('<svg%s viewBox="0 0 24 24" fill="none" stroke="%s" stroke-width="2.2" stroke-linecap="round" '
                  'stroke-linejoin="round" data-contact="%s">%s</svg>' % (dim, Markup.escape(c), genre, _ICONES_CONTACT[genre]))
