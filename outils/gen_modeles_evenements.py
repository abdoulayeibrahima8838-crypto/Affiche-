"""Fiches (modele.json) des modèles « formations, événements et annonces » (mises en page seules, textes d'exemple originaux).
Lancer : python3 outils/gen_modeles_evenements.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from gen_modeles_marque import ch, ph, ecrire  # noqa: E402

FORM = "Formations et événements pro"
FETE = "Fêtes et vœux"
SERV = "Services"
PHOTO = "Photo, vidéo et événements"

BLEU = {"principale": "#1F4FB4", "accent": "#EE6A2C"}
LOGO = ph("logo", "Logo (PNG)", False, "Votre logo, en PNG si possible.")
TEL = ch("telephone", "Téléphone / WhatsApp", "+227 90 00 00 00", 30, True, "Numéro joignable, avec l'indicatif +227 de préférence.")
ADR = ch("adresse", "Adresse", "Niamey, *Plateau*", 44, True, "Quartier et ville, ou un repère connu. Les *mots entre astérisques* sont en gras.")


def liste(prefixe, label, exemples, mx=40, aide="Une ligne courte."):
    return [ch(f"{prefixe}{i}", f"{label} {i}", e, mx, i == 1, aide) for i, e in enumerate(exemples, 1)]


def pers(cle="personne", label="Personne (détourée automatiquement)"):
    return ph(cle, label, True, "Photo de la personne, du buste à la taille, sur un fond simple si possible. "
                                "Pour une personne mineure, l'accord des parents est nécessaire.")


M = []

# 1. Formation – bloc programme arrondi, personne qui déborde
M.append({
    "id": "formation_bloc", "nom": "Formation – programme et personne", "categorie": "evenement", "domaine": FORM,
    "description": "Annoncer une formation : titre dans un ruban + grand titre condensé, programme en liste dans un grand bloc arrondi, prix, dates, places limitées, personne qui déborde du bloc et barre de contact.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Anton", "Montserrat", "Poppins"], "couleurs": dict(BLEU),
    "listes": [{"prefixe": "prog_", "suffixes": [""], "base": 6, "max": 8}],
    "champs": [
        ch("ruban", "Ruban au-dessus du titre", "Formation en", 22, True),
        ch("titre", "Grand titre", "MARKETING DIGITAL", 24, True, "Le sujet, en peu de mots."),
        ch("sous_titre", "Sous-titre", "Apprenez à vendre plus grâce aux réseaux sociaux", 70, False),
        ch("etiquette_programme", "Titre du programme", "Programme", 16, False),
        *liste("prog_", "Point du programme", ["Bâtir sa stratégie en ligne", "Animer une page professionnelle", "Créer des visuels avec le téléphone",
                                               "Écrire des textes qui font agir", "Lancer une publicité payante", "Lire ses statistiques"], 42),
        *liste("bonus_", "Avantage", ["Une attestation de fin de formation", "Deux semaines de suivi", "Supports de cours offerts"], 44),
        ch("prix_label", "Mot avant le prix", "Participation", 16, False),
        ch("prix", "Prix", "30.000F", 12, True),
        ch("dates", "Dates", "12-24 Janv.", 18, True),
        ch("heure", "Heure", "17h00 - 19h00", 18, False),
        ch("places", "Places", "Places limitées : 15", 30, False),
        ch("inscription", "Texte devant le numéro", "Inscription au", 18, False), TEL, ADR,
    ],
    "photos": [LOGO, pers()],
    "etapes": [
        {"titre": "Le titre", "champs": ["ruban", "titre", "sous_titre"], "photos": ["logo", "personne"]},
        {"titre": "Le programme", "champs": ["etiquette_programme", "prog_1", "prog_2", "prog_3", "prog_4", "prog_5", "prog_6", "bonus_1", "bonus_2", "bonus_3"], "photos": []},
        {"titre": "Prix et dates", "champs": ["prix_label", "prix", "dates", "heure", "places"], "photos": []},
        {"titre": "Contact", "champs": ["inscription", "telephone", "adresse"], "photos": []},
    ],
})

# 2. Site web – téléphone et code QR
M.append({
    "id": "site_qr", "nom": "Site web – téléphone et code QR", "categorie": "service", "domaine": SERV,
    "description": "Faire visiter votre site, votre boutique en ligne ou votre page : capture d'écran dans un téléphone, titre, adresse du site et code QR créé automatiquement.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Montserrat", "Poppins"], "couleurs": dict(BLEU),
    "champs": [
        ch("titre_1", "Titre, ligne fine", "Visitez-nous", 22, True),
        ch("titre_2", "Titre, ligne grasse 1", "sur notre site", 20, True),
        ch("titre_3", "Titre, ligne grasse 2", "officiel", 20, False),
        ch("site", "Adresse du site ou de la page", "www.monentreprise.com", 40, True, "Le code QR mène à cette adresse."),
        ch("scan", "Texte au-dessus du code QR", "Scannez-moi", 18, False),
    ],
    "photos": [ph("capture", "Capture d'écran de votre site (photo de l'écran du téléphone)", False,
                  "Faites une capture d'écran de votre site sur votre téléphone : elle est placée dans le téléphone de l'affiche."), LOGO],
    "etapes": [{"titre": "Votre site", "champs": ["titre_1", "titre_2", "titre_3", "site", "scan"], "photos": ["capture", "logo"]}],
})

# 3. Prestataire – portrait sur deux couleurs
M.append({
    "id": "prestataire_portrait", "nom": "Prestataire – portrait et liste", "categorie": "service", "domaine": PHOTO,
    "description": "Se présenter comme prestataire (animateur, DJ, photographe, traiteur, MC…) : grand portrait sur fond doré, nom en majuscules, liste de prestations dans une carte, phrase signature manuscrite et contacts.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Montserrat", "Poppins", "Great Vibes"], "couleurs": {"principale": "#C8102E", "accent": "#F6B41A"},
    "listes": [{"prefixe": "presta_", "suffixes": [""], "base": 8, "max": 10}],
    "champs": [
        ch("nom", "Nom ou nom de scène", "KADER", 18, True),
        ch("surnom", "Surnom ou slogan court", "LA VOIX DES FÊTES", 30, False),
        ch("metier", "Métier", "Animateur et maître de cérémonie", 60, True),
        ch("titre_liste", "Titre de la liste", "POUR VOS ÉVÉNEMENTS :", 26, False),
        *liste("presta_", "Prestation", ["Mariage", "Baptême", "Conférence", "Inauguration", "Soirée d'entreprise", "Anniversaire", "Lancement de produit", "Émission radio ou télé"], 30),
        ch("signature", "Phrase signature (écriture manuscrite)", "La voix qui donne vie à vos fêtes", 70, False),
        ch("cri", "Cri ou mot fétiche (manuscrit)", "Allez allez !", 18, False),
        ch("bouton", "Bouton", "CONTACT", 14, False), TEL,
        ch("page", "Page Facebook ou compte", "Kader Animation", 30, False),
    ],
    "photos": [pers("personne", "Votre portrait (détouré automatiquement)")],
    "etapes": [
        {"titre": "Vous", "champs": ["nom", "surnom", "metier"], "photos": ["personne"]},
        {"titre": "Vos prestations", "champs": ["titre_liste", *[f"presta_{i}" for i in range(1, 9)]], "photos": []},
        {"titre": "Signature et contact", "champs": ["signature", "cri", "bouton", "telephone", "page"], "photos": []},
    ],
})

# 4. Formation – duo en haut, programme en bas
M.append({
    "id": "formation_duo", "nom": "Formation – duo et programme", "categorie": "evenement", "domaine": FORM,
    "description": "Formation ou atelier avec deux formateurs ou deux participants souriants en haut, programme en liste, encadré dates et prix, places limitées, avantages et pied de contact sur trois colonnes.",
    "largeur": 1080, "hauteur": 1200, "polices": ["Poppins", "Montserrat"], "couleurs": dict(BLEU),
    "listes": [{"prefixe": "prog_", "suffixes": [""], "base": 6, "max": 7}],
    "champs": [
        ch("ruban", "Ruban", "Atelier", 16, True),
        ch("titre_1", "Titre, ligne 1", "Vente", 16, True),
        ch("titre_2", "Titre, ligne 2", "en ligne", 16, False),
        ch("texte", "Texte de présentation", "Trois semaines pour apprendre à trouver des clients sur internet et à les fidéliser.", 120, False),
        ch("etiquette_programme", "Titre du programme", "Au programme", 16, False),
        *liste("prog_", "Point du programme", ["Ouvrir une boutique en ligne", "Photographier ses produits", "Rédiger des annonces claires",
                                               "Fixer ses prix et livrer", "Répondre aux clients", "Suivre ses ventes"], 40),
        ch("dates", "Dates", "*Du 6 au 24* Mars", 26, True, "Les *mots entre astérisques* sont en gras."),
        ch("heure", "Heure", "17h00 - 19h00", 18, False),
        ch("jours", "Jours", "Lun - Mer - Ven", 22, False),
        ch("prix_1", "Prix 1 (libellé : montant)", "Inscription : *5.000f*", 30, False),
        ch("prix_2", "Prix 2 (libellé : montant)", "Formation : *25.000f*", 30, False),
        ch("places", "Places", "Places limitées à 12 participants !", 50, False),
        ch("etiquette_avantages", "Titre des avantages", "Avantages", 14, False),
        ch("avantages", "Avantages", "Attestation, supports de cours et un mois de suivi personnalisé", 100, False),
        ch("inscription", "Texte devant le numéro", "Inscription via", 18, False), TEL,
        ch("reseaux", "Réseaux sociaux", "Mon Entreprise", 28, False),
        ch("site", "Site web", "monentreprise.com", 32, False), ADR,
    ],
    "photos": [LOGO, pers("personne_1", "Personne 1 (à gauche)"), pers("personne_2", "Personne 2 (à droite)"),
               ph("fond", "Photo de fond floutée (facultatif)", False)],
    "etapes": [
        {"titre": "Le titre", "champs": ["ruban", "titre_1", "titre_2", "texte"], "photos": ["logo", "personne_1", "personne_2", "fond"]},
        {"titre": "Le programme", "champs": ["etiquette_programme", *[f"prog_{i}" for i in range(1, 7)]], "photos": []},
        {"titre": "Dates et prix", "champs": ["dates", "heure", "jours", "prix_1", "prix_2", "places", "etiquette_avantages", "avantages"], "photos": []},
        {"titre": "Contact", "champs": ["inscription", "telephone", "reseaux", "site", "adresse"], "photos": []},
    ],
})

# 5. Teaser – photo coupée par un voile de couleur
M.append({
    "id": "teaser_voile", "nom": "Bientôt – photo et voile de couleur", "categorie": "evenement", "domaine": FORM,
    "description": "Teaser « bientôt » pour une masterclass, une nouvelle édition ou un lancement : grande photo, la moitié droite voilée de votre couleur, titre en grand, mots surlignés et code QR.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Montserrat", "Poppins"], "couleurs": dict(BLEU),
    "champs": [
        ch("annonce", "Premier mot", "Bientôt", 14, True),
        ch("edition", "Étiquette", "La 3e édition", 22, False),
        ch("titre", "Grand titre", "Atelier photo", 26, True),
        ch("liaison", "Petit mot de liaison", "sur", 10, False),
        ch("sujet_1", "Sujet surligné, ligne 1", "LE PORTRAIT", 20, True),
        ch("sujet_2", "Sujet surligné, ligne 2", "AU TÉLÉPHONE", 20, False),
        ch("message", "Message", "Dans quelques jours, préparez-vous !", 50, False),
        ch("reseaux", "Réseaux sociaux", "Mon Entreprise", 28, False),
        ch("site", "Site ou lien (code QR)", "monentreprise.com", 40, False, "Le code QR mène à cette adresse."),
    ],
    "photos": [ph("photo", "Grande photo (personne, lieu…)", False), LOGO],
    "etapes": [
        {"titre": "L'annonce", "champs": ["annonce", "edition", "titre", "liaison", "sujet_1", "sujet_2", "message"], "photos": ["photo", "logo"]},
        {"titre": "Contact", "champs": ["reseaux", "site"], "photos": []},
    ],
})

# 6. Promo service – carte blanche, objet détouré, badge de réduction
M.append({
    "id": "promo_carte_objet", "nom": "Promo – carte d'offre et objet", "categorie": "boutique", "domaine": PHOTO,
    "description": "Promotion sur un service ou un matériel : titre en trois lignes sur fond sombre flouté, carte blanche avec la liste de l'offre, badge de réduction, grand objet détouré et bouton de commande.",
    "largeur": 1080, "hauteur": 1200, "polices": ["Poppins", "Montserrat"], "couleurs": {"principale": "#1E40A8", "accent": "#EE4A1C"},
    "listes": [{"prefixe": "offre_", "suffixes": [""], "base": 5, "max": 6}],
    "champs": [
        ch("titre_1", "Titre, ligne fine", "Promo", 14, True),
        ch("titre_2", "Titre, ligne grasse 1", "Pack mariage", 18, True),
        ch("titre_3", "Titre, ligne grasse 2", "photo et vidéo", 20, False),
        ch("sous_titre", "Sous-titre", "Gardez le meilleur de votre grand jour.", 60, False),
        ch("slogan", "Slogan sous le logo", "Vos souvenirs en grand", 30, False),
        ch("titre_offre", "Titre de l'offre", "L'offre comprend :", 22, False),
        *liste("offre_", "Élément de l'offre", ["Reportage photo complet", "Film de la cérémonie", "Album imprimé", "Clip souvenir d'une minute", "Et plus selon vos envies"], 36),
        ch("reduction", "Badge de réduction", "-20%", 8, True),
        ch("commande", "Texte du bouton", "Réservez ici", 16, False), TEL,
        ch("validite", "Durée de l'offre", "Offre valable jusqu'au 31 mars", 44, False),
        ch("site", "Site web", "www.monentreprise.com", 34, False),
    ],
    "photos": [LOGO, ph("objet", "Objet principal (détouré)"), ph("objet_2", "Petit objet en bas à gauche (facultatif)"),
               ph("fond", "Photo de fond floutée (facultatif)", False)],
    "etapes": [
        {"titre": "Le titre", "champs": ["titre_1", "titre_2", "titre_3", "sous_titre", "slogan"], "photos": ["logo", "objet", "objet_2", "fond"]},
        {"titre": "L'offre", "champs": ["titre_offre", *[f"offre_{i}" for i in range(1, 6)], "reduction"], "photos": []},
        {"titre": "Commander", "champs": ["commande", "telephone", "validite", "site"], "photos": []},
    ],
})

# 7. Concours – foule, livre ou produit, cagnotte et conditions
M.append({
    "id": "concours_produit", "nom": "Concours – produit, prix et conditions", "categorie": "evenement", "domaine": FORM,
    "description": "Lancer un concours ou un jeu (lecture, talent, quiz) : photo de foule, titre manuscrit + grandes lettres, produit détouré, encadré de la cagnotte, conditions cochées et contacts.",
    "largeur": 1080, "hauteur": 1300, "polices": ["Anton", "Montserrat", "Poppins", "Great Vibes"], "couleurs": {"principale": "#2A1A8C", "accent": "#FF2E93"},
    "listes": [{"prefixe": "condition_", "suffixes": [""], "base": 3, "max": 4}],
    "champs": [
        ch("mot_manuscrit", "Mot manuscrit", "Grand", 12, False),
        ch("titre_1", "Titre, ligne 1 (couleur)", "CONCOURS", 14, True),
        ch("titre_2", "Titre, ligne 2 (jaune)", "DE LECTURE", 16, True),
        ch("ville", "Ville et année", "NIAMEY 2027", 18, False),
        ch("etiquette", "Étiquette", "AUTOUR DU LIVRE", 24, False),
        ch("sujet", "Titre du livre ou du produit", "Le chemin des étoiles", 40, True),
        ch("prix_label", "Étiquette du prix", "À GAGNER", 18, False),
        ch("prix", "Prix à gagner", "500.000 FCFA", 20, True),
        ch("prix_detail", "Détail des lots", "Plus un trophée et de nombreux lots à gagner.", 80, False),
        ch("titre_conditions", "Titre des conditions", "CONDITIONS DE PARTICIPATION :", 32, False),
        *liste("condition_", "Condition", ["Avoir entre 15 et 30 ans", "Remplir la fiche d'inscription (2000F)", "Lire le livre avant le 30 mai"], 60),
        ch("produit_prix_label", "Étiquette du prix du produit", "PRIX DU LIVRE", 18, False),
        ch("produit_prix", "Prix du produit", "7.500F CFA", 16, False),
        TEL, ch("telephone_2", "Deuxième numéro", "+227 80 00 00 00", 30, False),
        ch("whatsapp_label", "Étiquette WhatsApp", "INFOLINE", 14, False),
        ch("whatsapp", "Numéro WhatsApp", "+227 96 00 00 00", 30, False),
    ],
    "photos": [ph("fond", "Photo de fond (foule, public, salle)", False), ph("produit", "Le livre ou le produit (détouré)")],
    "etapes": [
        {"titre": "Le titre", "champs": ["mot_manuscrit", "titre_1", "titre_2", "ville", "etiquette", "sujet"], "photos": ["fond", "produit"]},
        {"titre": "Prix et conditions", "champs": ["prix_label", "prix", "prix_detail", "titre_conditions", "condition_1", "condition_2", "condition_3", "produit_prix_label", "produit_prix"], "photos": []},
        {"titre": "Contact", "champs": ["telephone", "telephone_2", "whatsapp_label", "whatsapp"], "photos": []},
    ],
})

PASSES = [ch("pass_1_nom", "Pass 1", "Pass *Simple*", 18, True, "Les *mots entre astérisques* sont en gras."), ch("pass_1_prix", "Prix du pass 1", "10.000f", 12, True),
          ch("pass_2_nom", "Pass 2", "Pass *Duo*", 18, False), ch("pass_2_prix", "Prix du pass 2", "18.000f", 12, False),
          ch("pass_3_nom", "Pass 3", "Pass *VIP*", 18, False), ch("pass_3_prix", "Prix du pass 3", "40.000f", 12, False)]
VERT = {"principale": "#0F3B2A", "accent": "#F7E11B", "accent2": "#E1141E"}

# 8. Événement – portrait dans un cercle, programme et pass
M.append({
    "id": "evenement_cercle", "nom": "Événement – « J'y serai » et pass", "categorie": "evenement", "domaine": FETE,
    "description": "Inviter à une soirée, un gala ou une journée : grand titre jaune, portrait de l'invité dans un cercle avec « J'y serai » manuscrit, programme, dates, trois pass avec prix et contacts.",
    "largeur": 1080, "hauteur": 1120, "polices": ["Anton", "Poppins", "Great Vibes"], "couleurs": dict(VERT),
    "listes": [{"prefixe": "prog_", "suffixes": [""], "base": 6, "max": 7}],
    "champs": [
        ch("titre_1", "Titre, ligne 1", "NUIT DES", 12, True),
        ch("titre_2", "Titre, ligne 2", "TALENTS !", 12, False),
        ch("sous_titre", "Sous-titre", "Soirée de rencontres entre jeunes entrepreneurs et artistes", 90, False),
        ch("manuscrit", "Phrase manuscrite sous le portrait", "J'y serai", 18, False),
        ch("titre_programme", "Titre du programme", "Au programme :", 18, False),
        *liste("prog_", "Point du programme", ["Accueil et jeux", "Tournoi de pétanque", "Tapis rouge et dîner", "Témoignages inspirants", "Remise de prix", "Concert et piste de danse"], 50),
        ch("dates", "Dates", "14 Fév. 2027", 30, True),
        *PASSES,
        ch("slogan", "Slogan", "Une soirée pour se rencontrer", 40, False),
        ch("note", "Remarque", "*Réservation* au plus tard le 10 février", 70, False), TEL,
    ],
    "photos": [ph("fond", "Photo d'ambiance en haut (salle, public)", False), pers("portrait", "Portrait de l'invité (dans le cercle)"), LOGO],
    "etapes": [
        {"titre": "Le titre", "champs": ["titre_1", "titre_2", "sous_titre", "manuscrit"], "photos": ["fond", "portrait", "logo"]},
        {"titre": "Programme et date", "champs": ["titre_programme", *[f"prog_{i}" for i in range(1, 7)], "dates"], "photos": []},
        {"titre": "Pass et contact", "champs": [c["cle"] for c in PASSES] + ["slogan", "note", "telephone"], "photos": []},
    ],
})

# 9. Soirée – couple ou invités, titre manuscrit, infos en trois cases
M.append({
    "id": "soiree_tapis", "nom": "Soirée – invités et infos en 3 cases", "categorie": "evenement", "domaine": FETE,
    "description": "Soirée de gala, dîner, mariage ou concert : personnes détourées à gauche, titre jaune + mot manuscrit, programme, case date / heure / lieu, trois pass et contacts.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Anton", "Poppins", "Great Vibes"], "couleurs": dict(VERT),
    "listes": [{"prefixe": "prog_", "suffixes": [""], "base": 4, "max": 5}],
    "champs": [
        ch("titre_1", "Titre, ligne 1", "NUIT DES", 12, True),
        ch("titre_2", "Titre, ligne 2", "TALENTS !", 12, False),
        ch("manuscrit", "Mot manuscrit", "Soirée Gala", 16, True),
        ch("titre_programme", "Titre du programme", "Au programme :", 18, False),
        *liste("prog_", "Point du programme", ["Tapis rouge et dîner", "Témoignages inspirants", "Remise de prix", "Concert et piste de danse"], 48),
        ch("date", "Date", "*14* Fév. 2027", 16, True, "Le *chiffre entre astérisques* est en grand."),
        ch("heure", "Heure", "20H-00", 10, True),
        ch("lieu", "Lieu", "Salle des fêtes (Plateau)", 34, True),
        *PASSES,
        ch("note", "Remarque", "*Réservation* au plus tard le 10 février", 70, False), TEL,
    ],
    "photos": [ph("fond", "Photo d'ambiance en haut (scène, lumières)", False), pers("personnes", "Personnes à gauche (détourées)"), LOGO],
    "etapes": [
        {"titre": "Le titre", "champs": ["titre_1", "titre_2", "manuscrit"], "photos": ["fond", "personnes", "logo"]},
        {"titre": "Programme", "champs": ["titre_programme", *[f"prog_{i}" for i in range(1, 5)], "date", "heure", "lieu"], "photos": []},
        {"titre": "Pass et contact", "champs": [c["cle"] for c in PASSES] + ["note", "telephone"], "photos": []},
    ],
})

# 10. Formation – grand titre, programme à chevrons, avantages en icônes
M.append({
    "id": "formation_avantages", "nom": "Formation – titre géant et avantages", "categorie": "evenement", "domaine": FORM,
    "description": "Formation courte ou atelier : titre géant sur 3 lignes (dernier mot en couleur), sous-titre dans un cadre, programme à chevrons, fiche format / date / heure, personne qui présente, trois avantages en icônes et contacts.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Montserrat", "Poppins"], "couleurs": dict(BLEU),
    "listes": [{"prefixe": "prog_", "suffixes": [""], "base": 5, "max": 6}],
    "champs": [
        ch("titre_1", "Titre, ligne 1", "COUTURE", 14, True),
        ch("titre_2", "Titre, ligne 2", "ET MODE", 14, False),
        ch("titre_3", "Titre, ligne 3 (en couleur)", "AFRICAINE", 14, False),
        ch("sous_titre", "Sous-titre", "Apprenez à couper, coudre et vendre vos propres modèles", 90, False),
        ch("etiquette_programme", "Titre du programme", "Au programme", 16, False),
        *liste("prog_", "Point du programme", ["Prise de mesures et patrons", "Coupe du pagne et du bazin", "Finitions et broderie", "Photographier ses créations", "Fixer ses prix"], 40),
        ch("format", "Format", "Présentiel", 14, False),
        ch("date", "Date", "8, 9 & 10 MARS", 18, True),
        ch("heure", "Heure", "9h à 12h", 14, False),
        ch("etiquette_contact", "Titre du contact", "INFOS & INSCRIPTIONS", 22, False), TEL,
        ch("etiquette_avantages", "Titre des avantages", "Avantages", 14, False),
        ch("avantage_1", "Avantage 1", "Attestation", 14, False), ch("avantage_2", "Avantage 2", "Ressources", 14, False),
        ch("avantage_3", "Avantage 3", "Suivi", 14, False),
        ch("lieu", "Lieu", "Niamey, Plateau", 28, False),
    ],
    "photos": [LOGO, pers("personne", "Personne qui présente (détourée)")],
    "etapes": [
        {"titre": "Le titre", "champs": ["titre_1", "titre_2", "titre_3", "sous_titre"], "photos": ["logo", "personne"]},
        {"titre": "Programme", "champs": ["etiquette_programme", *[f"prog_{i}" for i in range(1, 6)]], "photos": []},
        {"titre": "Infos pratiques", "champs": ["format", "date", "heure", "etiquette_avantages", "avantage_1", "avantage_2", "avantage_3"], "photos": []},
        {"titre": "Contact", "champs": ["etiquette_contact", "telephone", "lieu"], "photos": []},
    ],
})

# 11. Conférence – titre serif, thèmes, tarifs en trois pass, badge compte à rebours
M.append({
    "id": "conference_pass", "nom": "Conférence – thèmes et tarifs", "categorie": "evenement", "domaine": FORM,
    "description": "Conférence, forum ou journée payante : grand titre à empattements, slogan, trois thèmes avec leurs intervenants, date et lieu, portrait de l'organisatrice ou de l'invité, trois pass détaillés et logos des partenaires. Badge « J-2 » ou « Urgent » en option.",
    "largeur": 1080, "hauteur": 1350, "polices": ["Playfair Display", "Montserrat", "Poppins"], "couleurs": {"principale": "#1E8A2E", "accent": "#7ED321"},
    "champs": [
        ch("badge", "Badge compte à rebours (facultatif)", "", 16, False, "Ex. : J-2, J-1, DERNIÈRE CHANCE. Laissez vide pour ne pas l'afficher."),
        ch("titre_1", "Titre, ligne 1", "BIEN", 8, True),
        ch("titre_2", "Titre, ligne 2", "VIVRE", 8, False),
        ch("slogan", "Slogan", "Votre santé, votre plus grande richesse.", 60, False),
        ch("organisateur", "Organisé par", "ASSOCIATION SANTÉ PLUS", 30, False),
        *[x for i, (q, f, s) in enumerate([("Dr Moussa", "Médecin généraliste", "Bien manger chaque jour"),
                                           ("Mme Hadiza", "Coach sportive", "Bouger sans se blesser"),
                                           ("M. Issa", "Psychologue", "Mieux gérer son stress")], 1)
          for x in (ch(f"theme_{i}_par", f"Thème {i} : intervenant", f"THÈME N°{i} par {q}", 40, i == 1),
                    ch(f"theme_{i}_fonction", f"Thème {i} : fonction", f, 50, False),
                    ch(f"theme_{i}", f"Thème {i} : titre", s, 40, i == 1))],
        ch("date", "Date et heure", "SAM 13 MARS 2027 À PARTIR DE 09H00", 50, True),
        ch("lieu", "Lieu", "PALAIS DES CONGRÈS", 40, True),
        ch("nom", "Nom de la personne en photo", "Mariama Issoufou", 30, False),
        ch("fonction", "Fonction", "PRÉSIDENTE SANTÉ PLUS", 30, False),
        ch("titre_tarifs", "Titre des tarifs", "FRAIS DE PARTICIPATION", 30, False),
        *[x for i, (n, pr, d) in enumerate([("PASS SIMPLE", "10.000F", "Accès à la conférence ; Livret de recettes"),
                                            ("PASS VIP", "35.000F", "Accès à la conférence ; Bilan de santé offert ; Un mois de coaching"),
                                            ("PASS ENTREPRISE", "150.000F", "5 places réservées ; Stand d'exposition ; Prise de parole de 5 mn")], 1)
          for x in (ch(f"pass_{i}_nom", f"Pass {i}", n, 20, i == 1), ch(f"pass_{i}_prix", f"Prix du pass {i}", pr, 12, i == 1),
                    ch(f"pass_{i}_detail", f"Pass {i} : ce qui est inclus", d, 140, False, "Séparez les éléments par un point-virgule ;"))],
        ch("partenaires_label", "Titre des partenaires", "Partenaires", 22, False),
    ],
    "photos": [pers("personne", "Portrait de l'organisatrice ou de l'invité (détouré)"),
               *[ph(f"partenaire_{i}", f"Logo partenaire {i} (si autorisé)", False) for i in range(1, 5)]],
    "etapes": [
        {"titre": "Le titre", "champs": ["badge", "titre_1", "titre_2", "slogan", "organisateur"], "photos": ["personne"]},
        {"titre": "Les thèmes", "champs": [f"theme_{i}{s}" for i in range(1, 4) for s in ("_par", "_fonction", "")], "photos": []},
        {"titre": "Date, lieu et personne", "champs": ["date", "lieu", "nom", "fonction"], "photos": []},
        {"titre": "Tarifs et partenaires", "champs": ["titre_tarifs"] + [f"pass_{i}{s}" for i in range(1, 4) for s in ("_nom", "_prix", "_detail")] + ["partenaires_label"],
         "photos": [f"partenaire_{i}" for i in range(1, 5)]},
    ],
})

# 12. Forum – trois jours en cartes colorées
M.append({
    "id": "forum_jours", "nom": "Forum – trois journées en cartes", "categorie": "evenement", "domaine": FORM,
    "description": "Forum, salon ou festival sur plusieurs jours : onglets de thèmes colorés, édition et année en grand, titre à empattements, trois cartes « Jour 1 / 2 / 3 », raisons de s'inscrire, organisateur, code QR et contacts.",
    "largeur": 1080, "hauteur": 1350, "polices": ["Playfair Display", "Poppins", "Montserrat"],
    "couleurs": {"principale": "#25305A", "accent": "#E0663E"},
    "champs": [
        ch("nom_1", "Nom de l'événement, ligne 1", "Salon des Jeunes", 26, True),
        ch("nom_2", "Nom, ligne 2", "Entrepreneurs", 26, False),
        *[ch(f"onglet_{i}", f"Onglet {i}", e, 14, False) for i, e in enumerate(["Agriculture", "Commerce", "Artisanat", "Numérique"], 1)],
        ch("edition", "Étiquette", "ÉDITION", 12, False),
        ch("annee", "Année ou numéro", "2027", 6, True),
        ch("titre", "Titre", "Votre projet mérite de grandir.", 60, True),
        ch("dates", "Dates", "12, 13 et 14 mai 2027", 30, True),
        ch("lieu", "Lieu", "Niamey", 30, True),
        ch("theme", "Thème (en italique)", "« Créer, financer, réussir : l'entreprise au service du Niger »", 100, False),
        ch("texte", "Texte", "Porteurs de projets et jeunes patrons : trois jours pour apprendre, rencontrer et se lancer.", 120, False),
        ch("bouton", "Bouton", "CE QUI VOUS ATTEND", 26, False),
        *[x for i, (t, d) in enumerate([("Idées et projets :", "Trouver la bonne idée et rédiger son plan d'affaires."),
                                         ("Financement :", "Banques, microfinance et subventions pour démarrer."),
                                         ("Rencontres :", "Visites d'entreprises et échanges avec des chefs d'entreprise.")], 1)
          for x in (ch(f"jour_{i}", f"Jour {i} : étiquette", f"JOUR {i}", 10, False), ch(f"jour_{i}_titre", f"Jour {i} : titre", t, 30, i == 1),
                    ch(f"jour_{i}_texte", f"Jour {i} : texte", d, 90, False))],
        ch("pourquoi", "Titre des raisons", "POURQUOI VENIR ?", 26, False),
        *liste("raison_", "Raison", ["Rencontrer des investisseurs", "Échanger avec des experts", "Trouver des partenaires", "Participer aux ateliers"], 50),
        ch("organise", "Texte « organisé par »", "ORGANISÉ PAR LE CLUB DES JEUNES", 40, False),
        ch("devise", "Devise (manuscrite)", "Oser pour réussir !", 30, False),
        ch("site", "Lien du code QR", "monevenement.com", 40, False, "Le code QR mène à cette adresse."),
        TEL, ch("email", "E-mail", "contact@monevenement.com", 40, False),
    ],
    "photos": [LOGO, pers("personne", "Personne à droite (détourée)"), ph("logo_organisateur", "Logo de l'organisateur (facultatif)", False)],
    "etapes": [
        {"titre": "L'événement", "champs": ["nom_1", "nom_2", "onglet_1", "onglet_2", "onglet_3", "onglet_4", "edition", "annee"], "photos": ["logo", "personne"]},
        {"titre": "Le message", "champs": ["titre", "dates", "lieu", "theme", "texte", "bouton"], "photos": []},
        {"titre": "Les trois jours", "champs": [f"jour_{i}{s}" for i in range(1, 4) for s in ("", "_titre", "_texte")], "photos": []},
        {"titre": "Inscription", "champs": ["pourquoi", "raison_1", "raison_2", "raison_3", "raison_4", "organise", "devise", "site", "telephone", "email"], "photos": ["logo_organisateur"]},
    ],
})

if __name__ == "__main__":
    for m in M:
        ecrire(m)
        print("écrit", m["id"])
