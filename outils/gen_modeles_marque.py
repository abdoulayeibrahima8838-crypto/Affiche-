"""Fiches (modele.json) des modèles « marque » : gamme, quiz, réseau, cartes… (mises en page seules).
Lancer : python3 outils/gen_modeles_marque.py"""
import json
import os

RACINE = os.path.join(os.path.dirname(__file__), "..", "posters")
DOMAINE = "Auto, moto et carburant"


def mots(n):
    return max(1, round(n / 6.5))


def ch(cle, label, exemple, mx, requis=False, aide=""):
    a = aide or ""
    if exemple:
        a += f" Exemple : « {exemple} »."
    a += f" Conseillé : {mots(mx)} mot{'s' if mots(mx) > 1 else ''} environ."
    d = {"cle": cle, "label": label, "exemple": exemple, "max": mx, "aide": a.strip()}
    if requis:
        d["requis"] = True
    return d


def ph(cle, label, detourer=True, aide=None):
    if aide is None:
        aide = ("Photo nette, bien éclairée, sur un fond simple si possible : le fond sera retiré automatiquement."
                if detourer else "Photo nette et bien éclairée. Elle sera recadrée pour remplir sa place ; vous pourrez la retoucher.")
    return {"cle": cle, "label": label, "detourer": detourer, "aide": aide}


LOGO = ph("logo", "Logo (PNG)", False, "Votre logo, en PNG si possible ; le fond est retiré automatiquement.")
PART_LOGO = ph("partenaire_logo", "Logo du partenaire (si vous êtes autorisé à l'utiliser)", False,
               "Le logo de la marque que vous distribuez, seulement si vous avez son accord. Laissez vide sinon.")
TEL = ch("telephone", "Téléphone / WhatsApp", "+227 90 00 00 00", 30, True, "Numéro joignable, avec l'indicatif +227 de préférence.")
ADR = ch("adresse", "Adresse", "Niamey, Quartier", 40, True, "Quartier et ville, ou un repère connu.")
PART = ch("partenaire_texte", "Badge partenaire", "Distributeur *officiel* de la marque", 60, False,
          "Une courte mention de partenariat. Les *mots entre astérisques* sont mis en couleur. Laissez vide pour ne pas afficher de badge.")
ETQ = ch("etiquette_contact", "Étiquette des contacts", "Informations de contacts", 28, False, "Le petit titre de la bande des contacts.")


def valeurs(ex=("Excellence", "Performance", "Protection", "Économie")):
    return [ch(f"valeur_{i}", f"Point fort {i}", e, 14, i == 1, "Un mot fort qui résume un avantage.") for i, e in enumerate(ex, 1)]


def ecrire(m):
    d = os.path.join(RACINE, m["id"])
    os.makedirs(d, exist_ok=True)
    m.setdefault("domaine", DOMAINE)
    with open(os.path.join(d, "modele.json"), "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2)


ROUGE = {"principale": "#E3141F", "accent": "#3BC6E8"}

MODELES = []

# 1. Gamme de produits : ruban incliné + véhicules + grille de produits
MODELES.append({
    "id": "gamme_ruban", "nom": "Gamme – ruban et produits", "categorie": "boutique",
    "description": "Présenter une gamme de produits (lubrifiants, pièces, boissons, cosmétiques…) : titre dans un ruban incliné, visuel principal à droite, jusqu'à 8 produits alignés, 4 points forts et contacts.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Poppins", "Montserrat"], "couleurs": dict(ROUGE),
    "champs": [
        ch("titre_1", "Titre, ligne 1 (fine)", "Lubrifiants", 20, True, "Le type de produits."),
        ch("titre_2", "Titre, ligne 2 (grasse)", "VÉHICULES LÉGERS", 24, True, "Pour qui ou pour quoi : la ligne la plus visible."),
        *valeurs(), ADR, TEL, PART,
    ],
    "photos": [LOGO, ph("visuel", "Visuel principal (véhicules, machine, client…)"),
               *[ph(f"produit_{i}", f"Produit {i}") for i in range(1, 9)], PART_LOGO],
    "etapes": [
        {"titre": "Le titre", "champs": ["titre_1", "titre_2"], "photos": ["logo", "visuel"]},
        {"titre": "Vos produits", "champs": [], "photos": [f"produit_{i}" for i in range(1, 9)]},
        {"titre": "Points forts", "champs": ["valeur_1", "valeur_2", "valeur_3", "valeur_4"], "photos": []},
        {"titre": "Contact", "champs": ["adresse", "telephone", "partenaire_texte"], "photos": ["partenaire_logo"]},
    ],
})

# 2. Question dans une bulle
MODELES.append({
    "id": "question_bulle", "nom": "Question – bulle et objet", "categorie": "service",
    "description": "Poser une question à vos clients (conseil, sécurité, astuce) : grande bulle avec la question, pictogramme, objet à droite et bouton de contact.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Poppins", "Montserrat"], "couleurs": dict(ROUGE),
    "champs": [
        ch("question", "La question", "Pourquoi on dit de ne pas *téléphoner* à la station ?", 80, True,
           "Une vraie question que se posent vos clients. Les *mots entre astérisques* sont mis en gras."),
        ADR, TEL, ch("bouton", "Bouton", "CONTACTEZ-NOUS", 16, False, "L'action à faire."),
    ],
    "photos": [LOGO, ph("objet", "Objet ou personne à droite"), ph("pictogramme", "Pictogramme sur la bulle (facultatif)")],
    "etapes": [
        {"titre": "La question", "champs": ["question"], "photos": ["logo", "objet", "pictogramme"]},
        {"titre": "Contact", "champs": ["adresse", "telephone", "bouton"], "photos": []},
    ],
})

# 3. Titre centré + produits
MODELES.append({
    "id": "titre_produits", "nom": "Annonce – titre centré et produits", "categorie": "boutique",
    "description": "Annoncer un statut ou une nouveauté (distributeur officiel, nouvelle gamme, ouverture) : grand titre centré sur 3 lignes, produits en groupe, 4 points forts et contacts encadrés.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Montserrat", "Poppins"], "couleurs": dict(ROUGE),
    "champs": [
        ch("titre_1", "Titre, ligne 1", "Distributeur officiel", 24, True, "Le début du titre."),
        ch("titre_2", "Titre, ligne 2", "des *produits phares*", 26, True, "Les *mots entre astérisques* sont en couleur."),
        ch("titre_3", "Titre, ligne 3", "au Niger.", 24, False, "La fin du titre."),
        *valeurs(), ADR, ch("slogan", "Slogan", "Comptez sur nous pour vous servir !", 44, False, "Votre phrase de marque."), TEL,
    ],
    "photos": [LOGO, ph("produits", "Vos produits (en groupe)"), ph("vedette", "Produit vedette à droite (facultatif)")],
    "etapes": [
        {"titre": "Le titre", "champs": ["titre_1", "titre_2", "titre_3"], "photos": ["logo"]},
        {"titre": "Vos produits", "champs": ["valeur_1", "valeur_2", "valeur_3", "valeur_4"], "photos": ["produits", "vedette"]},
        {"titre": "Contact", "champs": ["adresse", "slogan", "telephone"], "photos": []},
    ],
})

# 4. Quiz
MODELES.append({
    "id": "quiz", "nom": "Quiz – question aux abonnés", "categorie": "service",
    "description": "Faire participer vos abonnés : titre « QUIZ ? » en relief, question dans une carte blanche, image dans un cadre, invitation à répondre en commentaire.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Lilita One", "Poppins", "Montserrat"], "couleurs": dict(ROUGE),
    "champs": [
        ch("mot_titre", "Titre en relief", "QUIZ ?", 10, True, "QUIZ ?, DEVINETTE, LE SAVIEZ-VOUS ?…"),
        ch("question", "La question", "Quel est le *rôle du lubrifiant* dans le moteur ?", 90, True,
           "Une question simple. Les *mots entre astérisques* sont mis en couleur."),
        ch("appel", "Invitation", "Donnez vos réponses en commentaire !", 44, False, "Ce que les abonnés doivent faire."),
        ETQ, ADR, TEL,
    ],
    "photos": [LOGO, ph("image", "Image de la question (produit, moteur, objet…)")],
    "etapes": [
        {"titre": "La question", "champs": ["mot_titre", "question", "appel"], "photos": ["logo", "image"]},
        {"titre": "Contact", "champs": ["etiquette_contact", "adresse", "telephone"], "photos": []},
    ],
})

# 5. Jeu : résultat en équations d'images
MODELES.append({
    "id": "jeu_equations", "nom": "Jeu – énigme en images", "categorie": "service",
    "description": "Jeu ou résultat d'énigme avec vos produits : jusqu'à 3 objets en photo (A, B, C) et des lignes du type « A + A + A = 45 ».",
    "largeur": 1080, "hauteur": 1080, "polices": ["Archivo Black", "Poppins", "Montserrat"], "couleurs": dict(ROUGE),
    "champs": [
        ch("titre", "Titre de la bulle", "BONNE RÉPONSE", 18, True, "BONNE RÉPONSE, À VOUS DE JOUER…"),
        ch("sous_titre", "Sous-titre", "Découvrez les résultats du jeu", 60, False, "Une phrase courte."),
        *[ch(f"ligne_{i}", f"Ligne {i} du jeu", e, 30, i == 1,
             "Écrivez avec les lettres A, B, C (vos 3 photos), des + et un résultat. Exemple de forme : A + B + C = 26.")
          for i, e in enumerate(["A + A + A = 45", "B + B + A = 23", "B + C + C = 10", "C + B + B + A = 26"], 1)],
        ETQ, ADR, TEL,
    ],
    "photos": [LOGO, ph("objet_a", "Objet A"), ph("objet_b", "Objet B"), ph("objet_c", "Objet C")],
    "listes": [{"prefixe": "ligne_", "suffixes": [""], "base": 4, "max": 5}],
    "etapes": [
        {"titre": "Le jeu", "champs": ["titre", "sous_titre"], "photos": ["logo", "objet_a", "objet_b", "objet_c"]},
        {"titre": "Les lignes", "champs": ["ligne_1", "ligne_2", "ligne_3", "ligne_4"], "photos": []},
        {"titre": "Contact", "champs": ["etiquette_contact", "adresse", "telephone"], "photos": []},
    ],
})

# 6. Page officielle / abonnement
MODELES.append({
    "id": "page_reseau", "nom": "Réseaux – page officielle", "categorie": "service",
    "description": "Faire connaître votre page officielle (Facebook, TikTok, WhatsApp) : grand nom, badge « page certifiée », capture de la page dans un téléphone, appel à s'abonner.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Poppins", "Montserrat"], "couleurs": dict(ROUGE),
    "champs": [
        ch("intro", "Phrase d'introduction", "Reconnaissez plus facilement la page officielle de", 64, True, "Ce que vous annoncez."),
        ch("nom", "Nom de la page", "VOTRE MARQUE SERVICES", 40, True, "Le nom tel qu'il apparaît sur le réseau. Il s'affiche sur 1 à 3 lignes."),
        ch("badge", "Badge", "PAGE CERTIFIÉE", 18, False, "Page certifiée, compte officiel…"),
        ch("appel", "Appel à l'action", "Abonnez-vous dès aujourd'hui…", 40, False, "Ce que vous demandez."),
        ETQ, ADR, TEL,
    ],
    "photos": [LOGO, ph("capture", "Capture de votre page (sans infos personnelles)", False)],
    "etapes": [
        {"titre": "Votre page", "champs": ["intro", "nom", "badge", "appel"], "photos": ["logo", "capture"]},
        {"titre": "Contact", "champs": ["etiquette_contact", "adresse", "telephone"], "photos": []},
    ],
})

# 7. Réseau de points de vente : liste de villes
MODELES.append({
    "id": "reseau_villes", "nom": "Réseau – villes et offres", "categorie": "service",
    "description": "Montrer où vous êtes présent : titre, liste des villes en 2 colonnes, 4 offres avec pictogrammes, grand repère et photo d'un point de vente.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Poppins", "Montserrat"], "couleurs": dict(ROUGE),
    "champs": [
        ch("titre", "Titre", "Nous sommes partout où vous êtes", 44, True, "Il s'affiche sur 2 ou 3 lignes."),
        ch("sous_titre", "Sous-titre", "Un réseau de points de vente présent sur *tout le territoire*.", 90, False,
           "Une phrase. Les *mots entre astérisques* sont en gras."),
        *[ch(f"ville_{i}", f"Ville {i}", e, 14, i == 1, "Une ville ou un quartier.")
          for i, e in enumerate(["Niamey", "Agadez", "Arlit", "Dosso", "Diffa", "Maradi", "Tahoua", "Zinder",
                                 "Tillabéri", "Konni", "Madaoua", "Tessaoua", "Gaya", "Gouré", "Filingué", "Téra"], 1)],
        ch("offres_titre", "Titre des offres", "Nos offres", 16, False, ""),
        *[ch(f"offre_{i}", f"Offre {i}", e, 14, False, "Un mot : le pictogramme est choisi d'après ce mot (carburant, lavage, vidange, livraison, boutique, paiement…).")
          for i, e in enumerate(["Carburant", "Services", "Lavage", "Vidange"], 1)],
        ch("slogan", "Slogan", "Comptez sur nous pour vous servir !", 44, False, ""), TEL,
    ],
    "photos": [LOGO, ph("lieu", "Photo d'un point de vente", False), ph("fond", "Photo de fond : ville, paysage (facultatif)", False),
               ph("repere", "Image dans le repère : drapeau, logo… (facultatif)", False)],
    "listes": [{"prefixe": "ville_", "suffixes": [""], "base": 16, "max": 24}],
    "etapes": [
        {"titre": "Le titre", "champs": ["titre", "sous_titre"], "photos": ["logo", "fond"]},
        {"titre": "Vos villes", "champs": [f"ville_{i}" for i in range(1, 17)], "photos": []},
        {"titre": "Offres et contact", "champs": ["offres_titre", "offre_1", "offre_2", "offre_3", "offre_4", "slogan", "telephone"],
         "photos": ["lieu", "repere"]},
    ],
})

# 8. Offre avec avantages + objet et téléphone en main
MODELES.append({
    "id": "offre_avantages", "nom": "Offre – avantages et téléphone en main", "categorie": "service",
    "description": "Présenter une solution (bons d'achat, carte, application, abonnement) : titre géant, 3 avantages cochés, objet dans un cercle et téléphone tenu en main.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Poppins", "Montserrat"], "couleurs": dict(ROUGE),
    "champs": [
        ch("titre_1", "Titre, ligne 1", "BONS", 10, True, "Un mot géant."),
        ch("titre_2", "Titre, ligne 2", "VALEURS", 10, False, "Un mot géant."),
        ch("sous_titre", "Sous-titre", "La solution simple et rapide pour vos paiements.", 70, True, "À quoi ça sert."),
        *[ch(f"avantage_{i}", f"Avantage {i}", e, 40, i == 1, "Un avantage concret, sur 1 ou 2 lignes.")
          for i, e in enumerate(["Simple et pratique pour partager", "Paiement rapide en station", "Suivi de toutes les opérations"], 1)],
        ch("etiquette_1", "Étiquette de l'objet", "Version physique", 20, False, ""),
        ch("etiquette_2", "Étiquette du téléphone", "Version électronique", 22, False, ""),
        TEL, ADR, PART,
    ],
    "photos": [LOGO, ph("objet", "Objet (cartes, produit…)"), ph("main", "Main qui tient un téléphone ou l'objet"), PART_LOGO],
    "etapes": [
        {"titre": "L'offre", "champs": ["titre_1", "titre_2", "sous_titre"], "photos": ["logo", "objet", "main"]},
        {"titre": "Les avantages", "champs": ["avantage_1", "avantage_2", "avantage_3", "etiquette_1", "etiquette_2"], "photos": []},
        {"titre": "Contact", "champs": ["telephone", "adresse", "partenaire_texte"], "photos": ["partenaire_logo"]},
    ],
})

# 9. Main qui tient l'objet, fond clair flou
MODELES.append({
    "id": "main_objet", "nom": "Produit – main qui le présente", "categorie": "service",
    "description": "Mettre en avant un produit qu'on tient en main (carte, téléphone, flacon, ticket) : titre sur 3 lignes, 3 avantages encadrés, fond clair flouté et bande de contact arrondie.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Poppins", "Montserrat"], "couleurs": dict(ROUGE),
    "champs": [
        ch("titre_1", "Titre, ligne 1", "CARTE", 14, True, ""),
        ch("titre_2", "Titre, ligne 2", "CARBURANT", 14, False, ""),
        ch("titre_3", "Titre, ligne 3", "PRO", 14, False, ""),
        ch("sous_titre", "Sous-titre", "La solution simple pour gérer votre consommation en toute sécurité.", 80, True, ""),
        *[ch(f"avantage_{i}", f"Avantage {i}", e, 44, i == 1, "Un avantage. Une précision entre parenthèses s'écrit en petit.")
          for i, e in enumerate(["Paiement rapide", "Suivi clair des consommations", "Adaptée à tous (particuliers et entreprises)"], 1)],
        TEL, ADR, PART,
    ],
    "photos": [LOGO, ph("main", "Main qui tient le produit"), ph("fond", "Photo du lieu en fond (sera floutée)", False), PART_LOGO],
    "etapes": [
        {"titre": "Le produit", "champs": ["titre_1", "titre_2", "titre_3", "sous_titre"], "photos": ["logo", "main", "fond"]},
        {"titre": "Les avantages", "champs": ["avantage_1", "avantage_2", "avantage_3"], "photos": []},
        {"titre": "Contact", "champs": ["telephone", "adresse", "partenaire_texte"], "photos": ["partenaire_logo"]},
    ],
})

# 10. Service : photo de l'équipe + produits + véhicules
MODELES.append({
    "id": "service_atelier", "nom": "Service – atelier et produits", "categorie": "service",
    "description": "Présenter un service d'atelier (vidange, réparation, lavage, entretien) : titre géant, photo du technicien au travail, 4 points forts, produits utilisés et véhicules concernés.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Poppins", "Montserrat"], "couleurs": dict(ROUGE),
    "champs": [
        ch("titre_1", "Titre, ligne 1", "SERVICE", 12, True, ""),
        ch("titre_2", "Titre, ligne 2", "VIDANGE", 12, True, ""),
        ch("sous_titre", "Sous-titre", "Protégez votre moteur avec une vidange professionnelle et une huile de qualité.", 100, True, ""),
        *valeurs(), ADR, TEL, PART,
    ],
    "photos": [LOGO, ph("technicien", "Photo du technicien au travail", False), ph("produits", "Vos produits (en groupe)"),
               ph("vehicules", "Véhicules concernés (voiture, moto…)"), PART_LOGO],
    "etapes": [
        {"titre": "Le service", "champs": ["titre_1", "titre_2", "sous_titre"], "photos": ["logo", "technicien"]},
        {"titre": "Points forts et produits", "champs": ["valeur_1", "valeur_2", "valeur_3", "valeur_4"], "photos": ["produits", "vehicules"]},
        {"titre": "Contact", "champs": ["adresse", "telephone", "partenaire_texte"], "photos": ["partenaire_logo"]},
    ],
})

# 11. Question avec chiffre géant
MODELES.append({
    "id": "question_chiffre", "nom": "Question – chiffre géant", "categorie": "service",
    "description": "Interpeller avec un chiffre (« Combien de temps avec 2 000 F ? ») : question sur 3 lignes, chiffre géant en relief, deux mains de part et d'autre et véhicule ou produit au centre.",
    "largeur": 1080, "hauteur": 1080, "polices": ["Archivo Black", "Poppins", "Montserrat"], "couleurs": {"principale": "#E3141F", "accent": "#1BA0C4"},
    "champs": [
        ch("ligne_1", "Question, ligne 1", "Combien de temps", 30, True, ""),
        ch("ligne_2", "Question, ligne 2", "pouvez-vous tenir avec", 30, False, ""),
        ch("chiffre", "Chiffre géant", "2000F", 8, True, "Un montant, une durée, un nombre."),
        ch("ligne_3", "Question, ligne 3", "de carburant ?", 30, False, ""),
        ETQ, ADR, TEL,
    ],
    "photos": [LOGO, ph("gauche", "Image à gauche (main, outil…)"), ph("droite", "Image à droite (main avec billet…)"),
               ph("centre", "Véhicule ou produit au centre")],
    "etapes": [
        {"titre": "La question", "champs": ["ligne_1", "ligne_2", "chiffre", "ligne_3"], "photos": ["logo", "gauche", "droite", "centre"]},
        {"titre": "Contact", "champs": ["etiquette_contact", "adresse", "telephone"], "photos": []},
    ],
})

# 12. Citation format paysage (bannière)
MODELES.append({
    "id": "citation_paysage", "nom": "Bannière – citation et photo", "categorie": "service",
    "description": "Bannière large (couverture Facebook, écran) : phrase de marque à gauche, grande photo de votre lieu ou équipe qui se fond à droite, guillemets et 3 services.",
    "largeur": 1920, "hauteur": 1080, "polices": ["Poppins", "Montserrat"], "couleurs": dict(ROUGE),
    "champs": [
        ch("citation", "Phrase de marque", "Plus que des stations, un réseau de confiance et de qualité.", 80, True, "Votre promesse, en une phrase."),
        *[ch(f"service_{i}", f"Service {i}", e, 16, False, "Un mot : le pictogramme est choisi d'après ce mot.")
          for i, e in enumerate(["Carburant", "Lubrifiants", "Services"], 1)],
    ],
    "photos": [LOGO, ph("photo", "Photo de votre lieu, équipe ou clients", False)],
    "etapes": [
        {"titre": "La bannière", "champs": ["citation", "service_1", "service_2", "service_3"], "photos": ["logo", "photo"]},
    ],
})

if __name__ == "__main__":
    for m in MODELES:
        ecrire(m)
        print("écrit", m["id"])
