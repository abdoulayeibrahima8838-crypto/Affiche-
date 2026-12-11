"""Fiches des modèles du lot 3 : applications, agences, créateurs, sensibilisation (mises en page seules, textes originaux).
Lancer : python3 outils/gen_modeles_lot3.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from gen_modeles_marque import ch, ph, ecrire  # noqa: E402
from gen_modeles_evenements import liste, pers, LOGO, TEL, ADR  # noqa: E402

APP = "Applications et numérique"
FORM = "Formations et événements pro"
PERSO = "Créateurs et marques personnelles"
ONG = "Institutions et ONG"
COM = "Commerce et mode"
BLEU = {"principale": "#2A55D8", "accent": "#F26B1D"}

CAPTURE = ph("capture", "Capture d'écran de l'application ou du site", False,
             "Capture d'écran prise sur le téléphone : elle est placée dans le téléphone de l'affiche.")
STORES = [ch("magasins", "Texte au-dessus des boutons de téléchargement", "Disponible dès maintenant !", 40, False),
          ch("store_1", "Bouton 1", "App Store", 14, False, "Laissez vide pour retirer le bouton."),
          ch("store_2", "Bouton 2", "Google Play", 14, False, "Laissez vide pour retirer le bouton.")]
SITE_QR = ch("lien", "Lien du code QR", "monappli.com", 40, False, "Le code QR mène à cette adresse. Laissez vide pour le retirer.")
EMAIL = ch("email", "E-mail", "contact@monentreprise.com", 40, False)
SITE = ch("site", "Site web", "www.monentreprise.com", 40, False)

M = []


def m(**kw):
    M.append(kw)


# 1. Carrousel conseil – avant / après
m(id="conseil_avant_apres", nom="Carrousel – conseil avant / après", categorie="service", domaine=PERSO,
  description="Diapositive de carrousel pour partager un conseil : numéro géant, titre sur 2 lignes, problème expliqué, comparaison « Avant / Après » avec deux images, bonne pratique en bandeau, auteur et pagination.",
  largeur=1080, hauteur=1350, polices=["Montserrat", "Poppins"], couleurs={"principale": "#E31B23", "accent": "#1A1A1A"},
  champs=[ch("numero", "Numéro du conseil", "03", 3, True), ch("etiquette", "Étiquette", "Astuce", 14, False),
          ch("titre_1", "Titre, ligne 1", "Une photo", 18, True), ch("titre_2", "Titre, ligne 2 (en couleur)", "trop sombre", 20, False),
          ch("texte", "Explication", "Un produit mal éclairé ne donne pas envie : le client passe à la publication suivante.", 120, False),
          ch("avant", "Libellé de gauche", "Avant", 12, False), ch("apres", "Libellé de droite", "Après", 12, False),
          ch("bulle", "Bulle sur l'image de gauche", "On voit quoi… ?", 22, False),
          ch("conseil", "Bonne pratique (bandeau)", "Photographiez près d'une fenêtre, en journée.", 70, True),
          ch("auteur", "Votre nom", "Votre Nom", 24, False), ch("metier", "Votre métier", "Photographe · Formateur", 34, False),
          ch("page", "Pagination", "03 / 07", 8, False)],
  photos=[ph("image_avant", "Image « Avant »", False), ph("image_apres", "Image « Après »", False), LOGO],
  etapes=[{"titre": "Le conseil", "champs": ["numero", "etiquette", "titre_1", "titre_2", "texte"], "photos": ["logo"]},
          {"titre": "Avant / après", "champs": ["avant", "apres", "bulle", "conseil"], "photos": ["image_avant", "image_apres"]},
          {"titre": "Signature", "champs": ["auteur", "metier", "page"], "photos": []}])

# 2. Formation – programme en pastilles
m(id="formation_pastilles", nom="Formation – programme en pastilles", categorie="evenement", domaine=FORM,
  description="Formation ou atelier : grand titre + sous-titre dans une pastille, « Programme » manuscrit, points du programme en pastilles de deux couleurs, grand encadré avec le nombre de places, la date et l'heure, logo et condition en bas.",
  largeur=1080, hauteur=1350, polices=["Poppins", "Montserrat", "Great Vibes"], couleurs={"principale": "#C2257A", "accent": "#C93A22"},
  listes=[{"prefixe": "prog_", "suffixes": [""], "base": 5, "max": 6}],
  champs=[ch("surtitre", "Surtitre", "INITIATION À LA COUTURE", 34, False), ch("titre", "Grand titre", "Atelier", 12, True),
          ch("sous_titre", "Sous-titre (dans la pastille)", "pour les débutantes", 26, True), ch("programme", "Mot manuscrit", "Programme :", 14, False),
          *liste("prog_", "Point du programme", ["Choisir son tissu", "Prendre les mesures", "Couper un patron simple", "Coudre à la machine", "Finitions et repassage"], 32),
          ch("nombre", "Chiffre", "8", 3, True), ch("nombre_texte", "Texte du chiffre", "places disponibles", 22, False),
          ch("precision", "Précision", "pour les femmes du quartier et des environs.", 60, False),
          ch("date", "Date", "Samedi 14 mars 2027", 30, True), ch("heure", "Heure", "9H00", 8, True),
          ch("organisateur", "Nom de l'organisateur", "Atelier des Couturières", 40, False),
          ch("condition", "Condition", "Les conditions d'inscription sont dans la légende de cette publication !", 90, False)],
  photos=[LOGO],
  etapes=[{"titre": "Le titre", "champs": ["surtitre", "titre", "sous_titre"], "photos": ["logo"]},
          {"titre": "Le programme", "champs": ["programme", *[f"prog_{i}" for i in range(1, 6)]], "photos": []},
          {"titre": "Places et date", "champs": ["nombre", "nombre_texte", "precision", "date", "heure", "organisateur", "condition"], "photos": []}])

CONTACT_BAR = [ch("marque", "Nom de la marque", "MON AGENCE", 18, False), ch("marque_slogan", "Slogan sous le nom", "VOTRE PARTENAIRE DIGITAL", 30, False),
               EMAIL, SITE, TEL, SITE_QR]

# 3. Agence – chiffre clé et réalisations
m(id="chiffre_realisations", nom="Agence – chiffre clé et réalisations", categorie="service", domaine=APP,
  description="Mettre en avant votre expérience : chiffre géant (« +80 ») avec étiquette, texte, liste cochée dans un cadre en verre, capture de votre travail dans un ordinateur et barre de contact avec code QR.",
  largeur=1080, hauteur=1080, polices=["Montserrat", "Poppins"], couleurs=dict(BLEU),
  listes=[{"prefixe": "type_", "suffixes": [""], "base": 6, "max": 7}],
  champs=[ch("chiffre", "Chiffre clé", "+80", 5, True), ch("chiffre_label", "Étiquette du chiffre", "CLIENTS", 12, True),
          ch("texte", "Texte", "Depuis quatre ans, nous créons des sites, des logos et des campagnes pour des commerces de toutes tailles.", 160, False),
          ch("titre_liste", "Titre de la liste", "Nos services ?", 22, False),
          *liste("type_", "Élément", ["Sites vitrines", "Boutiques en ligne", "Logos et chartes", "Publicités réseaux", "Applications", "Etc."], 24),
          *CONTACT_BAR],
  photos=[ph("capture", "Capture d'écran de votre travail (site, page…)", False), LOGO],
  etapes=[{"titre": "Le chiffre", "champs": ["chiffre", "chiffre_label", "texte"], "photos": ["capture"]},
          {"titre": "La liste", "champs": ["titre_liste", *[f"type_{i}" for i in range(1, 7)]], "photos": []},
          {"titre": "Contact", "champs": [c["cle"] for c in CONTACT_BAR], "photos": ["logo"]}])

# 4. Comparaison humoristique en deux colonnes
m(id="comparaison_deux", nom="Comparaison – « ce qu'il dit / ce qu'il veut »", categorie="service", domaine=APP,
  description="Publication humoristique ou pédagogique en deux colonnes : deux titres, une bulle de discussion, deux photos de la même personne (contente / perplexe) et une barre de contact.",
  largeur=1080, hauteur=1080, polices=["Lilita One", "Poppins"], couleurs=dict(BLEU),
  champs=[ch("titre_gauche", "Titre de gauche", "Ce que le client demande", 30, True), ch("titre_droite", "Titre de droite", "Ce qu'il attend vraiment", 30, True),
          ch("qui", "Qui parle", "Client", 14, False), ch("bulle", "Bulle de discussion", "Fais un petit logo simple, rien de compliqué.", 70, True),
          ch("bulle_2", "Petite note à droite (facultatif)", "Et un peu comme celui-là…", 30, False), *CONTACT_BAR],
  photos=[pers("personne_1", "Photo de gauche (contente)"), pers("personne_2", "Photo de droite (perplexe)"),
          ph("fond_droite", "Image derrière la photo de droite (facultatif)", False), LOGO],
  etapes=[{"titre": "Les deux colonnes", "champs": ["titre_gauche", "titre_droite", "qui", "bulle", "bulle_2"], "photos": ["personne_1", "personne_2", "fond_droite"]},
          {"titre": "Contact", "champs": [c["cle"] for c in CONTACT_BAR], "photos": ["logo"]}])

# 5. Formation – cartes en verre
m(id="formation_verre", nom="Formation – cartes en verre", categorie="evenement", domaine=FORM,
  description="Formation pratique : titre géant, badge de niveau, phrase d'accroche, cartes en verre (programme, prérequis, dates, prix, places, horaires), visuel à droite et barre de contact blanche avec code QR.",
  largeur=1080, hauteur=1080, polices=["Montserrat", "Poppins"], couleurs=dict(BLEU),
  listes=[{"prefixe": "prog_", "suffixes": [""], "base": 6, "max": 6}],
  champs=[ch("surtitre", "Surtitre", "Formation pratique en", 30, False), ch("titre_1", "Titre, ligne 1", "MONTAGE", 9, True),
          ch("titre_2", "Titre, ligne 2", "VIDÉO", 9, False), ch("badge_1", "Badge, haut", "Niveau débutant", 18, False),
          ch("badge_2", "Badge, bas", "100% PRATIQUE", 14, False), ch("accroche", "Phrase d'accroche", "Montez vos vidéos sur téléphone et sur ordinateur", 70, False),
          ch("titre_programme", "Titre du programme", "Programme", 16, False),
          *liste("prog_", "Point du programme", ["Filmer proprement au téléphone", "Couper et assembler les plans", "Ajouter textes et musique",
                                                 "Corriger les couleurs", "Créer des vidéos pour les réseaux", "Exporter au bon format"], 40),
          ch("titre_prerequis", "Titre des prérequis", "Prérequis", 16, False),
          ch("prerequis", "Prérequis (séparés par ;)", "Un téléphone récent ; Un ordinateur ; Être motivé", 90, False),
          ch("dates", "Dates", "Du *3 MARS* au *21 MARS*", 30, True, "Les *mots entre astérisques* sont en gras."),
          ch("prix", "Prix", "60.000 CFA", 14, True), ch("places", "Places", "15 places", 18, False), ch("horaires", "Horaires", "17H - 20H", 14, False),
          ch("appel", "Appel à l'action", "Inscrivez-vous dès maintenant !", 40, False), *CONTACT_BAR],
  photos=[ph("visuel", "Visuel à droite (capture du logiciel, matériel…)"), LOGO],
  etapes=[{"titre": "Le titre", "champs": ["surtitre", "titre_1", "titre_2", "badge_1", "badge_2", "accroche"], "photos": ["visuel"]},
          {"titre": "Programme", "champs": ["titre_programme", *[f"prog_{i}" for i in range(1, 7)], "titre_prerequis", "prerequis"], "photos": []},
          {"titre": "Infos pratiques", "champs": ["dates", "prix", "places", "horaires", "appel"], "photos": []},
          {"titre": "Contact", "champs": [c["cle"] for c in CONTACT_BAR], "photos": ["logo"]}])

# 6. Célébration – photo dans un cercle et barre d'infos
m(id="celebration_cercle", nom="Célébration – groupe en cercle", categorie="evenement", domaine=ONG,
  description="Journée d'honneur, culte, cérémonie ou assemblée : grand titre en dégradé, ruban, thème, texte d'invitation, photo de groupe dans un grand cercle, barre date / heure / lieu.",
  largeur=1080, hauteur=1260, polices=["Montserrat", "Poppins"], couleurs={"principale": "#E8740E", "accent": "#7A0F1C"},
  champs=[ch("organisation", "Organisation", "ASSOCIATION DES JEUNES DU QUARTIER", 40, False), ch("badge", "Badge", "VENEZ !", 10, False),
          ch("titre_1", "Titre, ligne 1", "JOURNÉE", 12, True), ch("titre_2", "Titre, ligne 2", "DES BÉNÉVOLES", 16, False), ch("titre_3", "Titre, ligne 3", "2027", 12, False),
          ch("ruban", "Ruban", "Grande cérémonie de remerciements", 50, False), ch("theme_label", "Étiquette verticale", "THÈME", 8, False),
          ch("theme", "Thème", "Servir sans compter", 40, False), ch("reference", "Référence ou sous-thème", "Merci pour votre engagement", 40, False),
          ch("texte", "Texte d'invitation", "Venons remercier ensemble celles et ceux qui donnent leur temps toute l'année pour notre quartier.", 160, False),
          ch("cercle_texte", "Texte dans le cercle", "MERCI !", 20, False),
          ch("date", "Date", "DIMANCHE 7 mars 2027", 30, True), ch("heure", "Heure", "9:00", 8, True), ch("lieu", "Lieu", "Maison des jeunes", 30, True),
          ch("pied", "Pied de page", "Organisé par le bureau de l'association", 50, False)],
  photos=[ph("groupe", "Photo de groupe (vue d'en haut ou en cercle)", False), LOGO],
  etapes=[{"titre": "Le titre", "champs": ["organisation", "badge", "titre_1", "titre_2", "titre_3", "ruban"], "photos": ["logo", "groupe"]},
          {"titre": "Thème et texte", "champs": ["theme_label", "theme", "reference", "texte", "cercle_texte"], "photos": []},
          {"titre": "Date et lieu", "champs": ["date", "heure", "lieu", "pied"], "photos": []}])

# 7. Marque personnelle – portrait et code QR
m(id="portrait_qr", nom="Marque personnelle – portrait et QR WhatsApp", categorie="service", domaine=PERSO,
  description="Se présenter comme indépendant : grand portrait (effet crayon en option), logo, slogan dans une carte, code QR vers WhatsApp avec flèche, bandeau bicolore avec contacts et phrase d'accroche.",
  largeur=1080, hauteur=1080, polices=["Poppins", "Montserrat"], couleurs={"principale": "#1E3FC6", "accent": "#F4D21C"},
  champs=[ch("marque", "Nom de la marque", "STUDIO KARA", 18, True), ch("reseaux", "Compte réseaux", "studio.kara", 24, False),
          ch("slogan_carte", "Texte de la carte (une ligne par idée, séparées par ;)", "Votre idée ; + ; Mon savoir-faire ; = ; Réussite", 70, False),
          ch("qr_texte", "Texte près du code QR", "Scannez pour m'écrire sur WhatsApp", 40, False),
          ch("whatsapp", "Numéro WhatsApp du code QR", "+227 90 00 00 00", 20, True, "Le code QR ouvre une discussion WhatsApp avec ce numéro."),
          TEL, ch("telephone_2", "Deuxième numéro", "", 20, False),
          ch("accroche", "Phrase d'accroche", "Un projet ? Écrivez-moi !", 40, False), ch("effet", "Effet du portrait (crayon ou normal)", "crayon", 8, False, "Écrivez « crayon » pour un effet dessin, « normal » sinon.")],
  photos=[ph("portrait", "Votre portrait (photo nette, de face)", False), LOGO],
  etapes=[{"titre": "Vous", "champs": ["marque", "reseaux", "slogan_carte", "effet"], "photos": ["portrait", "logo"]},
          {"titre": "Contact", "champs": ["qr_texte", "whatsapp", "telephone", "telephone_2", "accroche"], "photos": []}])

# 8. Conférence – bloc date et orateur
m(id="conference_orateur", nom="Conférence – bloc date et orateur", categorie="evenement", domaine=FORM,
  description="Conférence, causerie ou panel : titre jaune et question en blanc, bloc date (jour géant, mois, année, heure), carte de l'orateur, lieu et grande photo détourée sur fond quadrillé.",
  largeur=1080, hauteur=1080, polices=["Montserrat", "Poppins"], couleurs={"principale": "#1B1FD8", "accent": "#F2B705"},
  champs=[ch("titre_1", "Titre, ligne 1", "L'ÉPARGNE", 16, True), ch("titre_2", "Titre, ligne 2", "DES JEUNES :", 16, False),
          ch("question", "Question ou sous-titre", "comment commencer avec peu d'argent ?", 60, False),
          ch("jour", "Jour", "14", 2, True), ch("mois", "Mois", "Mars", 8, True), ch("annee", "Année", "2027", 4, False),
          ch("heure", "Heure", "*17h* 00 à *19h* 00", 26, True, "Les *mots entre astérisques* sont en gras."),
          ch("orateur_label", "Étiquette", "Intervenant", 14, False), ch("orateur", "Nom de l'orateur", "Issa MOUSSA", 24, True),
          ch("lieu", "Lieu", "À la Maison des jeunes du Plateau", 60, True)],
  photos=[pers("personne", "Photo détourée (orateur ou personne illustrant le thème)"), LOGO],
  etapes=[{"titre": "Le sujet", "champs": ["titre_1", "titre_2", "question"], "photos": ["personne", "logo"]},
          {"titre": "Date, orateur, lieu", "champs": ["jour", "mois", "annee", "heure", "orateur_label", "orateur", "lieu"], "photos": []}])

# 9. Journée portes ouvertes
m(id="portes_ouvertes", nom="Journée portes ouvertes", categorie="ecole", domaine="Écoles",
  description="Portes ouvertes d'une école, université ou entreprise : mot manuscrit + grand titre sur 3 lignes, liste « Découvrez » dans une carte, deux personnes souriantes, date, heure, lieu, entrée libre et contact.",
  largeur=1080, hauteur=1350, polices=["Poppins", "Great Vibes", "Montserrat"], couleurs={"principale": "#1530C9", "accent": "#FFD400"},
  listes=[{"prefixe": "decouvrir_", "suffixes": [""], "base": 3, "max": 4}],
  champs=[ch("manuscrit", "Mot manuscrit", "Journée", 12, False), ch("titre_1", "Titre, ligne 1", "portes", 10, True),
          ch("titre_2", "Titre, ligne 2 (couleur)", "ouvertes aux", 14, False), ch("titre_3", "Titre, ligne 3", "nouveaux élèves", 18, False),
          ch("decouvrir", "Mot manuscrit de la liste", "Découvrez", 12, False),
          *liste("decouvrir_", "À découvrir", ["Nos classes et nos enseignants", "Les activités et les clubs", "Les salles et les équipements"], 50),
          ch("date", "Date", "Samedi *13 mars 2027*", 26, True), ch("heure", "Heure", "*09h* 00 à *13h* 00", 22, True),
          ch("entree", "Bandeau", "ENTRÉE LIBRE ET GRATUITE", 28, False), ch("lieu", "Lieu", "Complexe scolaire du Fleuve, Niamey", 50, True),
          ch("inscription", "Texte d'inscription", "Inscrivez-vous dès maintenant", 40, False), ch("contact", "E-mail ou téléphone", "contact@monecole.com", 40, False)],
  photos=[pers("personne_1", "Personne 1 (devant)"), pers("personne_2", "Personne 2 (derrière, à droite)"), LOGO],
  etapes=[{"titre": "Le titre", "champs": ["manuscrit", "titre_1", "titre_2", "titre_3"], "photos": ["logo", "personne_1", "personne_2"]},
          {"titre": "À découvrir", "champs": ["decouvrir", "decouvrir_1", "decouvrir_2", "decouvrir_3"], "photos": []},
          {"titre": "Date et contact", "champs": ["date", "heure", "entree", "lieu", "inscription", "contact"], "photos": []}])

# 10. Marque personnelle – question et réseaux
m(id="question_reseaux", nom="Créateur – question et réseaux", categorie="service", domaine=PERSO,
  description="Faire grandir sa communauté : portrait à gauche, grande question en capitales avec un mot en couleur, texte avec mots en gras, pastille des réseaux et flèche, signature.",
  largeur=1080, hauteur=1350, polices=["Montserrat", "Poppins"], couleurs={"principale": "#E1199B", "accent": "#111111"},
  champs=[ch("titre_1", "Titre, ligne 1", "TU VEUX AUSSI", 16, True), ch("titre_2", "Titre, ligne 2", "APPRENDRE LA", 16, False),
          ch("titre_3", "Titre, ligne 3 (couleur)", "PÂTISSERIE ?", 16, False),
          ch("texte", "Texte (mots en gras entre *astérisques*)", "Alors, suis-moi sur mes *réseaux sociaux* pour ne rien manquer de mes *recettes, astuces et vidéos*.", 170, True),
          ch("reseau_1", "Réseau 1", "Facebook", 12, False), ch("reseau_2", "Réseau 2", "TikTok", 12, False), ch("reseau_3", "Réseau 3", "Instagram", 12, False),
          ch("signature", "Signature", "Mariam Gâteaux", 30, False)],
  photos=[pers("personne", "Votre photo (détourée, de profil ou de trois-quarts)")],
  etapes=[{"titre": "Le message", "champs": ["titre_1", "titre_2", "titre_3", "texte"], "photos": ["personne"]},
          {"titre": "Réseaux", "champs": ["reseau_1", "reseau_2", "reseau_3", "signature"], "photos": []}])

# 11. Sensibilisation – forme ondulée
m(id="sensibilisation_vague", nom="Sensibilisation – titre et forme ondulée", categorie="evenement", domaine=ONG,
  description="Campagne de sensibilisation ou journée mondiale : titre en relief sur 2 lignes, grande forme ondulée avec le message (mots en gras), personne souriante en bas et symboles discrets.",
  largeur=1080, hauteur=1300, polices=["Playfair Display", "Poppins"], couleurs={"principale": "#E8148C", "accent": "#C2185B"},
  champs=[ch("titre_1", "Titre, ligne 1", "Novembre", 12, True), ch("titre_2", "Titre, ligne 2", "BLEU !", 10, False),
          ch("message", "Message (mots en gras entre *astérisques*)", "*Derrière ce sourire,* il y a une vie à protéger. Messieurs : *un dépistage à temps peut tout changer.*", 170, True),
          ch("symbole", "Symbole en filigrane (ruban, cœur, goutte, étoile)", "ruban", 8, False, "ruban, cœur, goutte ou étoile."),
          ch("signature", "Signature (facultatif)", "Association Santé Plus", 40, False)],
  photos=[pers("personne", "Personne souriante (détourée)")],
  etapes=[{"titre": "Le message", "champs": ["titre_1", "titre_2", "message", "symbole", "signature"], "photos": ["personne"]}])

# 12. Vœux du mois – appel entrant
m(id="mois_appel", nom="Vœux du mois – appel entrant", categorie="fete", domaine="Fêtes et vœux",
  description="Souhaiter un bon mois de façon originale : avatar et nom en haut, carte en verre avec un « appel entrant » du mois, phrase élégante, nom du mois en lettres géantes, personne détourée et contacts.",
  largeur=1080, hauteur=1350, polices=["Anton", "Playfair Display", "Poppins", "Great Vibes"], couleurs={"principale": "#7B3FF2", "accent": "#C77DFF"},
  champs=[ch("nom_1", "Nom, ligne 1", "Ali", 12, True), ch("nom_2", "Nom, ligne 2", "Créations", 14, False),
          ch("appel_1", "Appel, ligne 1", "Bonjour", 12, False), ch("appel_2", "Appel, ligne 2", "Mars", 12, True),
          ch("phrase", "Phrase", "Excellent mois", 22, False), ch("liaison", "Petit mot manuscrit", "de", 4, False),
          ch("mois", "Mois (lettres géantes)", "MARS", 9, True), TEL, ch("reseau", "Compte réseau", "Ali Créations", 24, False)],
  photos=[ph("avatar", "Avatar ou logo rond", False), pers("personne", "Personne détourée (assise, souriante…)")],
  etapes=[{"titre": "Vous", "champs": ["nom_1", "nom_2"], "photos": ["avatar", "personne"]},
          {"titre": "Le mois", "champs": ["appel_1", "appel_2", "phrase", "liaison", "mois", "telephone", "reseau"], "photos": []}])

# 13. Offre produit – prix en lignes
m(id="offre_produit_prix", nom="Offre – produit et prix en lignes", categorie="boutique", domaine=COM,
  description="Présenter un service ou un produit avec ses tarifs : titre en relief sur 3 lignes, produit détouré avec halo, trois lignes de prix, remarque encadrée, pastille « à partir de », slogan et pied de contacts avec logo rond.",
  largeur=1080, hauteur=1080, polices=["Montserrat", "Poppins"], couleurs={"principale": "#F28A00", "accent": "#FFD84D"},
  champs=[ch("hashtag", "Mot-dièse", "#MON ATELIER", 20, False), ch("titre_1", "Titre, ligne 1", "IMPRESSION", 12, True),
          ch("titre_2", "Titre, ligne 2", "DE T-SHIRTS", 12, False), ch("titre_3", "Titre, ligne 3", "(Personnalisés)", 18, False),
          *[ch(f"prix_{i}", f"Ligne de prix {i}", e, 90, i == 1, "Mots en gras entre *astérisques*.") for i, e in enumerate(
              ["Création de votre visuel à partir de *5000 FCFA*", "Impression en petite quantité à partir de *2500 FCFA le t-shirt*",
               "Commande de plus de 50 pièces à partir de *1800 FCFA le t-shirt*"], 1)],
          ch("remarque", "Remarque (NB)", "*NB :* livraison sous trois jours après validation de la maquette.", 120, False),
          ch("apartir_label", "Étiquette de la pastille", "À PARTIR DE", 14, False), ch("apartir", "Prix de la pastille", "1800 fcfa", 12, False),
          ch("slogan", "Slogan (bandeau)", "Votre atelier d'impression et de création", 60, False),
          ch("contact_1", "Contact 1", "Niamey : (+227) *90 00 00 00*", 40, True), ch("contact_2", "Contact 2", "Zinder : (+227) *80 00 00 00*", 40, False),
          SITE],
  photos=[ph("produit", "Produit (détouré)"), LOGO],
  etapes=[{"titre": "Le titre", "champs": ["hashtag", "titre_1", "titre_2", "titre_3"], "photos": ["produit", "logo"]},
          {"titre": "Les prix", "champs": ["prix_1", "prix_2", "prix_3", "remarque", "apartir_label", "apartir"], "photos": []},
          {"titre": "Contact", "champs": ["slogan", "contact_1", "contact_2", "site"], "photos": []}])

# 14. Tutoriel d'application – étape
m(id="tuto_etape", nom="Application – étape d'un tutoriel", categorie="service", domaine=APP,
  description="Expliquer votre application étape par étape (série de publications) : numéro, titre avec mots en couleur, explication, capture d'écran dans un téléphone, zoom sur un bouton et logo.",
  largeur=1080, hauteur=1080, polices=["Poppins", "Montserrat"], couleurs={"principale": "#1E5BD8", "accent": "#1E5BD8"},
  champs=[ch("numero", "Numéro de l'étape", "3", 2, True), ch("titre", "Titre (mots en couleur entre *astérisques*)", "Choisissez *votre mode de paiement* avant de *valider*", 70, True),
          ch("texte", "Explication (mots en gras entre *astérisques*)", "Après avoir rempli votre adresse, sélectionnez *Mobile Money ou espèces* puis confirmez la commande.", 160, False),
          ch("zoom_texte", "Texte sous l'image zoomée", "Le bouton *Paiement* se trouve en bas de l'écran du panier", 90, False),
          ch("marque", "Nom de l'application", "MonAppli", 18, False)],
  photos=[CAPTURE, ph("zoom", "Image zoomée (bouton, icône…)", False), LOGO],
  etapes=[{"titre": "L'étape", "champs": ["numero", "titre", "texte", "zoom_texte", "marque"], "photos": ["capture", "zoom", "logo"]}])

APP_STORES = [*STORES, SITE_QR]

# 15. Application – promo avec scène et téléphone
m(id="appli_promo_scene", nom="Application – promo, scène et téléphone", categorie="service", domaine=APP,
  description="Annonce d'une offre dans une application (livraison gratuite, réduction) : titre mélangé (grand, petit, souligné), flèche en pointillés, photo de scène à gauche, téléphone tenu en main avec la capture, pied avec logo, e-mail, code QR et boutons de téléchargement.",
  largeur=1080, hauteur=1080, polices=["Poppins", "Montserrat"], couleurs={"principale": "#4D6BD3", "accent": "#111111"},
  champs=[ch("titre_1", "Grand mot 1", "SAMEDI,", 10, True), ch("petit_1", "Petit mot à droite", "c'est", 8, False),
          ch("petit_2", "Petit mot à gauche", "Réduction", 12, False), ch("titre_2", "Grand mot 2", "de 10% !", 12, True),
          ch("phrase", "Phrase avec la flèche", "Sur toutes vos commandes du jour !", 50, False),
          ch("marque", "Nom de l'application", "MonAppli", 18, False), EMAIL, *APP_STORES],
  photos=[ph("scene", "Photo de scène (livreur, boutique, client…)", True), CAPTURE, LOGO],
  etapes=[{"titre": "L'offre", "champs": ["titre_1", "petit_1", "petit_2", "titre_2", "phrase"], "photos": ["scene", "capture"]},
          {"titre": "Téléchargement", "champs": ["marque", "email", "magasins", "store_1", "store_2", "lien"], "photos": ["logo"]}])

# 16. Application – bannière paysage
m(id="appli_banniere", nom="Application – bannière paysage", categorie="service", domaine=APP,
  description="Bannière large (couverture Facebook, YouTube, site) pour une application : grand titre, pastille avec drapeau ou icône, boutons de téléchargement et téléphone incliné avec la capture d'écran.",
  largeur=1920, hauteur=1080, polices=["Poppins"], couleurs={"principale": "#3F63D8", "accent": "#7FA2FF"},
  champs=[ch("titre_1", "Titre, ligne 1 (mot en gras entre *astérisques*)", "La boutique *préférée*", 30, True),
          ch("titre_2", "Titre, ligne 2", "des Nigériens !", 26, False), ch("pastille", "Pastille (mot en gras entre *astérisques*)", "au *Niger*", 16, False),
          ch("drapeau", "Drapeau dans la pastille (oui ou non)", "oui", 3, False, "Écrivez « oui » pour afficher le drapeau du Niger."),
          *STORES],
  photos=[CAPTURE],
  etapes=[{"titre": "La bannière", "champs": ["titre_1", "titre_2", "pastille", "drapeau", "magasins", "store_1", "store_2"], "photos": ["capture"]}])

# 17. Recrutement – profils recherchés
m(id="recrutement_profils", nom="Recrutement – profils recherchés", categorie="service", domaine="Services",
  description="Offre d'emploi ou de stage : titre géant sur 2 lignes, sous-titre, encadré « Profils recherchés » avec liste, texte avec mots en gras, chevrons, objet ou photo à droite et pied avec boutons de téléchargement ou contact.",
  largeur=1080, hauteur=1080, polices=["Poppins"], couleurs={"principale": "#2D4BA8", "accent": "#3A7BFF"},
  listes=[{"prefixe": "profil_", "suffixes": [""], "base": 3, "max": 5}],
  champs=[ch("titre_1", "Titre, ligne 1", "Nous", 10, True), ch("titre_2", "Titre, ligne 2", "recrutons", 10, False),
          ch("petit", "Petit mot", "Postes", 8, False), ch("sous_titre", "Sous-titre", "à pourvoir rapidement", 26, False),
          ch("titre_liste", "Titre de la liste", "Profils recherchés", 22, False),
          *liste("profil_", "Profil", ["Vendeur ou vendeuse", "Livreur à moto", "Comptable débutant"], 28),
          ch("texte", "Texte (mots en gras entre *astérisques*)", "Nous cherchons des personnes *sérieuses, souriantes et motivées* pour rejoindre une équipe qui grandit.", 150, False),
          *STORES, ch("contact", "Contact (si pas de boutons)", "", 40, False, "Ex. : envoyez votre CV au +227 90 00 00 00.")],
  photos=[ph("objet", "Objet ou photo à droite (détouré)"), LOGO],
  etapes=[{"titre": "L'offre", "champs": ["titre_1", "titre_2", "petit", "sous_titre", "titre_liste", "profil_1", "profil_2", "profil_3", "texte"], "photos": ["objet"]},
          {"titre": "Pied", "champs": ["magasins", "store_1", "store_2", "contact"], "photos": ["logo"]}])

# 18. Application – téléphone, personne et notification
m(id="appli_notification", nom="Application – téléphone et notification", categorie="service", domaine=APP,
  description="Montrer un avantage de votre application : titre en haut, sous-titre, grand téléphone avec la capture, personne détourée, carte de notification et pied avec boutons de téléchargement, logo et code QR.",
  largeur=1080, hauteur=1080, polices=["Anton", "Montserrat", "Poppins"], couleurs={"principale": "#2F6BE0", "accent": "#F4C430"},
  champs=[ch("titre", "Titre", "Avec MonAppli, suivez chaque commande en direct !", 60, True),
          ch("sous_titre", "Sous-titre", "Vous savez toujours où se trouve votre colis, du magasin jusqu'à chez vous.", 100, False),
          ch("notif_app", "Notification : nom de l'appli", "MonAppli", 16, False), ch("notif_heure", "Notification : heure", "10:42", 6, False),
          ch("notif_titre", "Notification : titre", "Votre colis arrive", 30, True),
          ch("notif_texte", "Notification : texte", "Le livreur est à cinq minutes de chez vous. Préparez la monnaie si vous payez en espèces.", 110, False),
          *APP_STORES],
  photos=[CAPTURE, pers("personne", "Personne détourée (assise, avec son téléphone)"), LOGO],
  etapes=[{"titre": "Le message", "champs": ["titre", "sous_titre"], "photos": ["capture", "personne"]},
          {"titre": "La notification", "champs": ["notif_app", "notif_heure", "notif_titre", "notif_texte"], "photos": ["logo"]},
          {"titre": "Téléchargement", "champs": ["magasins", "store_1", "store_2", "lien"], "photos": []}])

# 19. Application – rayon / catégorie
m(id="appli_categorie", nom="Application – rayon et photo d'ambiance", categorie="boutique", domaine=APP,
  description="Mettre en avant un rayon de votre boutique ou application : photo d'ambiance, titre en relief sur 2 lignes avec trait ondulé, texte dans un cadre, vague de couleur, téléphone avec la capture du rayon et boutons de téléchargement.",
  largeur=1080, hauteur=1080, polices=["Montserrat", "Poppins"], couleurs={"principale": "#2D5BD0", "accent": "#5C8BFF"},
  champs=[ch("titre_1", "Titre, ligne 1", "RENTRÉE", 10, True), ch("titre_2", "Titre, ligne 2", "SCOLAIRE", 10, False),
          ch("texte", "Texte (mots en gras entre *astérisques*)", "Cahiers, sacs, uniformes : trouvez tout pour vos enfants *sans faire la queue au marché*.", 150, False),
          *STORES, ch("badge", "Petit badge (ex. Fait au Niger)", "Fait au Niger", 16, False)],
  photos=[ph("fond", "Photo d'ambiance (en haut)", False), CAPTURE],
  etapes=[{"titre": "Le rayon", "champs": ["titre_1", "titre_2", "texte"], "photos": ["fond", "capture"]},
          {"titre": "Téléchargement", "champs": ["magasins", "store_1", "store_2", "badge"], "photos": []}])

if __name__ == "__main__":
    for x in M:
        ecrire(x)
        print("écrit", x["id"])
