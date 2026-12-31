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
    # anciens modèles
    "action": {"personne_photo": "commercante", "rangement_photo": "portant"},
    "central": {"personne_photo": "commercante", "equipement_photo": "portant"},
    "service": {"scene_photo": "scene_boutique"},
    "equipe": {"equipe_photo": "fond_equipe"},
    "agence_split": {"portrait_photo": "costume"},
    "anniv_chiffre": {"personne_photo": "commercante"},
    "anniv_rouge": {"personne_photo": "abaya"},
    "appli_notification": {"personne": "costume_f"},
    "appli_promo_scene": {"scene": "portant"},
    "arc_sombre": {"portrait_photo": "costume"},
    "beaute_sombre": {"portrait_photo": "commercante", "produits_photo": "cosmetiques"},
    "btp_services": {"ouvrier_photo": "artisan", "chantier_photo": "villa", "photo_1": "villa_facade", "photo_2": "villa_balcon"},
    "cadre_minimal": {"photo": "large_commercante"},
    "candidat": {"personne_photo": "costume"},
    "celebration_cercle": {"groupe": "fond_equipe"},
    "chantier_etapes": {"portrait_photo": "artisan"},
    "citation_paysage": {"photo": "large_costume"},
    "collage_3": suite("photo_", ["gp_portant", "gp_derby", "gp_soins"]),
    "collage_5": suite("photo_", ["fond_equipe", "fond_commercante", "fond_etudiante", "fond_artisan", "fond_abaya"]),
    "collage_7": suite("photo_", ["gp_portant", "gp_broderie", "gp_couleurs", "gp_bottine", "gp_foulard", "gp_noir", "gp_soins"]),
    "colonne_produit": {"produit_photo": "plat"},
    "commerce": {"personne_photo": "commercante", **suite("mosaique_", ["gp_soins", "gp_portant", "gp_savon", "gp_plat"])},
    "comparaison_deux": {"personne_1": "commercante", "personne_2": "costume"},
    "conference_orateur": {"personne": "artisan"},
    "conference_pass": {"personne": "abaya_f"},
    "conseil_avant_apres": {"image_avant": "gp_plat_sombre", "image_apres": "gp_plat"},
    "ecole": {"eleves_photo": "etudiante"},
    "evenement_cercle": {"portrait": "costume"},
    "fete_nationale_collage": suite("photo_", ["fond_equipe", "fond_commercante", "fond_artisan", "fond_etudiante", "fond_costume", "gp_pagne", "fond_abaya"]),
    "food": {"gros_plan_photo": "gp_plat_zoom", "produit_photo": "plat"},
    "formation_avantages": {"personne": "commercante"},
    "formation_bloc": {"personne": "costume"},
    "formation_duo": {"personne_2": "costume"},
    "formation_losanges": {"portrait_photo": "commercante_f", **suite("photo_", ["gp_foulard", "gp_pagne", "gp_voile"])},
    "formation_verre": {"visuel": "costume"},
    "forum_jours": {"personne": "etudiante"},
    "jeu_equations": {"objet_a": "mocassins", "objet_b": "cosmetiques", "objet_c": "plat"},
    "offre_avantages": {"objet": "cosmetiques"},
    "hexagones": suite("photo_", ["fond_commercante", "fond_costume", "fond_etudiante", "fond_abaya", "fond_artisan"]),
    "immo_bloc": {"personne_photo": "costume_f", "maison_photo": "villa"},
    "immo_cercles": {"photo_1": "villa_entree", "photo_2": "villa", "photo_3": "villa_balcon"},
    "journee": {"lieu_photo": "villa", "salle_photo": "salle"},
    "concours_produit": {"produit": "livre", "fond": "salle"},
    "offre_produit_prix": {"produit": "tshirt"},
    "gamme_ruban": {"visuel": "voiture", **suite("produit_", ["bidon_rouge", "bidon_noir", "bidon_or", "bidon_bleu", "bidon_vert", "bidon_rouge", "bidon_noir", "bidon_or"])},
    "titre_produits": {"produits": "bidons_marge"},
    "main_objet": {"main": "bidon_rouge"},
    "question_bulle": {"objet": "voiture"},
    "question_chiffre": {"gauche": "bidon_rouge", "droite": "bidon_or", "centre": "voiture"},
    "quiz": {"image": "voiture"},
    "reseau_villes": {"lieu": "villa"},
    "livraison_ruban": {"livreur_photo": "artisan"},
    "livraison_statut": {"livreur_photo": "artisan"},
    "mai_outils": {"outils_photo": "artisan_f"},
    "masterclass": {"orateur_photo": "costume", "invite_photo": "commercante", "fond_photo": "salle"},
    "mois_appel": {"personne": "etudiante"},
    "offre_ruban": {"portrait_photo": "commercante"},
    "polaroid_objet": {"objet_photo": "abaya_f", "photo": "large_commercante"},
    "porte": {"eleves_photo": "etudiante"},
    "portes_ouvertes": {"personne_1": "etudiante", "personne_2": "costume"},
    "portrait": {"portrait_photo": "fond_commercante"},
    "portrait_qr": {"portrait": "marge_costume"},
    "prestataire_portrait": {"personne": "costume"},
    "promo": {"personnage_photo": "commercante"},
    "promo_carte_objet": {"objet": "abaya"},
    "question_reseaux": {"personne": "abaya"},
    "recrutement_profils": {"objet": "costume_f"},
    "salon_colonnes": {"photo_1": "fond_commercante", "photo_2": "fond_abaya", "photo_3": "gp_soins"},
    "sensibilisation_vague": {"personne": "artisan"},
    "service_atelier": {"technicien": "large_artisan", "produits": "bidons", "vehicules": "voiture"},
    "slogan": {"objet_photo": "mocassins"},
    "soiree_tapis": {"personnes": "duo"},
    "teaser_voile": {"photo": "fond_etudiante"},
    "telephone": {"personne_photo": "commercante"},
    "thematique": {"personnages_photo": "etudiante_f"},
    "travail_portrait": {"travailleur_photo": "artisan"},
    "trois_cartes": {"portrait_photo": "abaya", **suite("photo_", ["gp_foulard", "gp_soins", "gp_savon"])},
    "vague_shopping": {"personne_photo": "duo"},
    "voeux": {"personne_photo": "etudiante"},
}
# textes d'exemple propres à l'aperçu, quand la photo montre autre chose que l'exemple du modèle
TEXTES = {
    "conference_orateur": {"question": "comment bien débuter ?"},
    "colonne_produit": {"titre_2": "Riz au gras", "texte": "Commandez dès maintenant votre riz au poulet grillé à un prix imbattable."},
    "food": {"produit": "Le riz au poulet grillé"},
}
# modèles où les emplacements sans photo restent vides au lieu de montrer une silhouette
SANS_SILHOUETTE = {"arc_sombre", "service_atelier", "livraison_ruban", "formation_duo", "offre_avantages", "titre_produits"}


def uri(nom):
    with open(os.path.join("static", "exemples", nom + ".webp"), "rb") as f:
        return "data:image/webp;base64," + base64.b64encode(f.read()).decode()


for i in sys.argv[1:] or PHOTOS:
    m = app.MODELES[i]
    html = app.html_affiche(m, {**creation.exemples(m), **TEXTES.get(i, {})}, {k: uri(v) for k, v in PHOTOS[i].items()}, m["couleurs"], apercu=i not in SANS_SILHOUETTE)
    png = f"static/modeles/{i}.png"
    app.rendre_png(html, m["largeur"], m["hauteur"], png, echelle=0.5)
    im = Image.open(png).convert("RGB")
    if im.width > 540:
        im.thumbnail((540, 2000), Image.LANCZOS)
    im.save(f"static/modeles/v/{i}.webp", "WEBP", quality=82, method=6)
    im.quantize(256, dither=Image.Dither.FLOYDSTEINBERG).save(png, optimize=True)
    print(i, os.path.getsize(png) // 1024, "Ko")
