"""Lot 4 « studio » : vitrines de boutique, vœux, grande vente et carrousel de conseil (mises en page seules, textes originaux).
Écrit les fiches et les gabarits. Lancer : python3 outils/gen_modeles_lot4.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from gen_modeles_marque import ch, ph, ecrire, RACINE  # noqa: E402
import lot4_gabarits as G  # noqa: E402
from formats_lot4 import FORMATS  # noqa: E402

MODE, BEAUTE, FETE, ECOLE, CONSEIL = ("Commerce et mode", "Beauté et cosmétiques", "Fêtes et vœux", "Écoles",
                                      "Conseil et marketing digital")
LOGO = ph("logo", "Logo (PNG)", False, "Votre logo, en PNG si possible.")
TEL = ch("telephone", "Téléphone / WhatsApp", "+227 90 00 00 00", 24, True, "Numéro avec l'indicatif.")
TEL2 = ch("telephone_2", "Deuxième numéro", "+227 96 00 00 00", 24)
ADR = ch("adresse", "Adresse", "Grand marché, Niamey", 34)
RES = ch("reseau", "Nom sur les réseaux", "@votreboutique", 26)


def lst(prefixe, label, exemples, mx):
    return [ch(f"{prefixe}{i}", f"{label} {i}", e, mx, i == 1) for i, e in enumerate(exemples, 1)]


def pc(cle, label):
    return ph(cle, label, True, "Photo nette sur un fond simple : le fond est retiré automatiquement.")


def pr(cle, label):
    return ph(cle, label, False)


M = []


def m(id, nom, cat, dom, desc, coul, polices, champs, photos, etapes):
    M.append(dict(id=id, nom=nom, categorie=cat, domaine=dom, description=desc, nouveau=True, largeur=1080, hauteur=1350,
                  polices=polices, couleurs={"principale": coul[0], "accent": coul[1]}, champs=champs, photos=photos,
                  etapes=[{"titre": t, "champs": c, "photos": p} for t, c, p in etapes]))


def cles(lstes):
    return [c["cle"] for c in lstes]


# 1
art = lst("art_", "Article", ["Foulards", "Bonnets en satin", "Turbans", "Attachés de tête", "Gele"], 20)
m("vitrine_vignettes", "Vitrine – modèle et 4 vignettes", "boutique", BEAUTE,
  "Boutique de foulards, coiffes, mèches, bijoux : grande photo d'une personne, accroche sur 3 lignes, liste d'articles dans un encadré et 4 vignettes de produits.",
  ("#4A0D78", "#A21FD6"), ["Playfair Display", "Poppins"],
  [ch("nom", "Nom de la boutique", "Chez Amina", 16, True), ch("genre", "Spécialité (sous le nom)", "Foulards & coiffes", 22),
   ch("titre_1", "Accroche, ligne 1", "Portez votre", 16, True), ch("titre_2", "Accroche, ligne 2", "culture avec", 16, True),
   ch("titre_3", "Accroche, ligne 3", "élégance.", 16), ch("sous_titre", "Phrase sous l'accroche", "Des coiffes pour femmes, dans toutes les couleurs.", 70),
   *art, TEL, ADR],
  [LOGO, pc("modele_photo", "Personne portant votre produit"), *[pr(f"photo_{i}", f"Vignette {i}") for i in range(1, 5)]],
  [("La boutique", ["nom", "genre", "titre_1", "titre_2", "titre_3", "sous_titre"], ["logo", "modele_photo"]),
   ("Vos articles", cles(art), [f"photo_{i}" for i in range(1, 5)]), ("Contact", ["telephone", "adresse"], [])])

# 2
off = lst("offre_", "Point de l'offre", ["Cuir véritable", "Semelle confortable", "Pointures 39 à 46", "Vente en gros et détail"], 30)
m("colonne_chaussures", "Vitrine – colonne de 3 photos", "boutique", MODE,
  "Chaussures, sacs, accessoires : grand nom sur 2 lignes, encadré de l'offre, colonne de 3 photos à droite et gros plan d'un produit.",
  ("#8F3A0C", "#EE8528"), ["Montserrat", "Poppins"],
  [ch("nom_1", "Grand nom, ligne 1", "MARCHE", 8, True), ch("nom_2", "Grand nom, ligne 2", "CHIC", 8, True),
   ch("slogan", "Slogan (2 lignes)", "Avancez avec classe, marchez à l'aise", 60), ch("titre_offre", "Titre de l'encadré", "Notre offre", 20),
   *off, TEL, TEL2, RES],
  [pr("photo_1", "Photo 1 (colonne)"), pr("photo_2", "Photo 2"), pr("photo_3", "Photo 3"), pc("produit", "Produit vedette (gros plan)")],
  [("Le nom", ["nom_1", "nom_2", "slogan"], []), ("L'offre", ["titre_offre", *cles(off)], ["produit"]),
   ("Les photos", [], ["photo_1", "photo_2", "photo_3"]), ("Contact", ["telephone", "telephone_2", "reseau"], [])])

# 3
art = lst("art_", "Article", ["Abayas", "Voiles", "Ensembles"], 18)
m("rayon_mode", "Rayon mode – bande diagonale", "boutique", MODE,
  "Boutique de vêtements : nom élégant à étoiles, carte « Nous vendons », grande photo des tenues et bande de contact en diagonale avec bouton de commande.",
  ("#C3075C", "#6E0233"), ["Playfair Display", "Great Vibes", "Poppins"],
  [ch("nom", "Nom", "Zeinab", 12, True), ch("mot", "Mot manuscrit", "Collections", 14),
   ch("tagline", "Étiquette en haut à droite", "Mode femme · Gros et détail", 40), ch("titre_liste", "Titre de la carte", "Nous vendons", 16),
   *art, TEL, RES, ch("bouton", "Bouton", "Commandez", 14)],
  [pc("tenues", "Vos tenues (portant, mannequins, personne)")],
  [("La boutique", ["nom", "mot", "tagline"], []), ("Vos articles", ["titre_liste", *cles(art)], ["tenues"]), ("Contact", ["telephone", "reseau", "bouton"], [])])

# 4
art = lst("art_", "Article", ["Abayas", "Voiles", "Soins du visage", "Savons", "Pagnes"], 18)
m("eventail_boutique", "Boutique – photos en éventail", "boutique", MODE,
  "Boutique à plusieurs rayons : nom centré, liste d'articles, photos en éventail sur les côtés, personnes au centre et 4 vignettes en bas.",
  ("#5B33D6", "#B9A2FF"), ["Playfair Display", "Poppins"],
  [ch("nom", "Nom", "Nana", 10, True), ch("genre", "Sous le nom", "ESPACE BEAUTÉ", 20), ch("slogan", "Slogan", "beauté et style au même endroit", 45),
   ch("titre_liste", "Titre de la liste", "Nous vendons", 16), *art, TEL, TEL2, RES],
  [pc("personnes", "Une ou deux personnes avec vos produits"), *[pr(f"cote_{i}", f"Photo de côté {i}") for i in range(1, 7)],
   *[pr(f"photo_{i}", f"Vignette {i}") for i in range(1, 5)]],
  [("La boutique", ["nom", "genre", "slogan"], ["personnes"]), ("Vos articles", ["titre_liste", *cles(art)], [f"photo_{i}" for i in range(1, 5)]),
   ("Photos de côté", [], [f"cote_{i}" for i in range(1, 7)]), ("Contact", ["telephone", "telephone_2", "reseau"], [])])

# 5
art = lst("art_", "Article", ["Abayas", "Robes", "Voiles", "Pagnes", "Ensembles"], 20)
m("centre_macaron", "Boutique – scène centrale et macaron", "boutique", MODE,
  "Friperie ou prêt-à-porter : logo centré, articles cochés, grande photo au centre et macaron « Commandez ».",
  ("#C92E6C", "#FFC21F"), ["Montserrat", "Playfair Display", "Poppins"],
  [ch("nom", "Nom", "BELLE TENUE", 16, True), ch("devise", "Devise", "Belle allure, petit prix", 36), ch("titre_liste", "Titre de la liste", "Nous vendons", 16),
   *art, ch("macaron", "Macaron", "Commandez vite", 18), ch("phrase", "Petite phrase", "La seconde main qui vous va bien", 40), TEL, RES],
  [LOGO, pc("scene", "Photo centrale (vous avec vos articles)")],
  [("La boutique", ["nom", "devise", "phrase"], ["logo", "scene"]), ("Vos articles", ["titre_liste", *cles(art), "macaron"], []), ("Contact", ["telephone", "reseau"], [])])

# 6
art = lst("art_", "Modèle vendu", ["Derbies", "Mocassins", "Sandales", "Bottines", "Richelieu"], 18)
m("vedette_grille", "Produit vedette et grille sombre", "boutique", MODE,
  "Fond sombre premium : nom, liste des modèles, produit vedette en grand et panneau coloré avec 1 grande et 6 petites photos.",
  ("#15110A", "#FFD23F"), ["Playfair Display", "Caveat", "Poppins"],
  [ch("nom_1", "Nom, ligne 1", "Cuir", 10, True), ch("nom_2", "Nom, ligne 2", "Royal", 10, True), ch("slogan", "Slogan manuscrit", "Chaque pas compte", 28),
   ch("titre_liste", "Titre de la liste", "La collection", 18), *art, ADR, TEL, RES],
  [pc("vedette", "Produit vedette"), pr("grande", "Grande photo du panneau"), *[pr(f"photo_{i}", f"Petite photo {i}") for i in range(1, 7)]],
  [("Le nom", ["nom_1", "nom_2", "slogan"], ["vedette"]), ("La collection", ["titre_liste", *cles(art)], ["grande", *[f"photo_{i}" for i in range(1, 7)]]),
   ("Contact", ["adresse", "telephone", "reseau"], [])])

# 7
m("voeux_examens", "Vœux de réussite – portrait géant", "ecole", ECOLE,
  "Bonne chance aux examens, vœux d'un candidat ou d'une association : titre géant sur 3 lignes, portrait à droite, plaque avec le nom et la fonction.",
  ("#5C0A10", "#C62F33"), ["Montserrat", "Poppins"],
  [ch("organisation", "Organisation", "AMICALE DES ÉTUDIANTS", 28), ch("organisation_2", "Établissement", "Université de Niamey", 40),
   ch("titre_1", "Mot géant 1", "BONNE", 7, True), ch("titre_2", "Mot géant 2", "CHANCE", 7, True), ch("titre_3", "Mot géant 3", "À TOUS", 7),
   ch("occasion", "Pour quelle occasion", "POUR VOS EXAMENS", 30, True), ch("prenom", "Prénom", "RAKIA", 9, True), ch("nom", "Nom", "MAHAMANE SANI", 22),
   ch("fonction", "Fonction (3 lignes courtes)", "Candidate au secrétariat général", 36), ch("badge", "Petit badge", "Ensemble on réussit", 26)],
  [LOGO, pc("portrait", "Portrait (buste, de face)")],
  [("L'organisation", ["organisation", "organisation_2"], ["logo"]), ("Le message", ["titre_1", "titre_2", "titre_3", "occasion", "badge"], []),
   ("La personne", ["prenom", "nom", "fonction"], ["portrait"])])

# 8
pk = lst("lot_", "Élément du lot", ["Une abaya brodée", "Un voile assorti", "Un coffret de soins"], 26)
m("grande_vente", "Grande vente de fin d'année", "boutique", FETE,
  "Vente spéciale de fin d'année : dates, titre festif avec cloche, contenu du lot, prix dans un médaillon, personne et numéros.",
  ("#8C2A2C", "#F0CF86"), ["Lilita One", "Montserrat", "Poppins"],
  [ch("nom", "Nom de la boutique", "Maison Sahel", 18, True), ch("du", "Mot avant les dates", "DU LUNDI", 14), ch("dates", "Dates (2 lignes avec /)", "21 au 31 / déc. 2026", 24, True),
   ch("petit", "Petit mot du titre", "la", 6), ch("titre_1", "Grand mot", "BIG", 7, True), ch("titre_2", "Titre, ligne 2", "vente de", 14),
   ch("titre_3", "Titre, ligne 3", "décembre", 12, True), ch("titre_lot", "Titre de la carte", "Le lot", 14), *pk,
   ch("prix", "Prix", "25 000", 8, True), ch("devise_prix", "Monnaie", "FCFA", 6), TEL, TEL2, ch("conditions", "Mention en bas", "Offre dans la limite des stocks", 44)],
  [LOGO, pc("personne", "Personne portant votre article"), pc("produit", "Un produit du lot")],
  [("La boutique", ["nom", "du", "dates"], ["logo", "personne"]), ("Le titre", ["petit", "titre_1", "titre_2", "titre_3"], []),
   ("Le lot", ["titre_lot", *cles(pk), "prix", "devise_prix"], ["produit"]), ("Contact", ["telephone", "telephone_2", "conditions"], [])])

# 9-12 : carrousel de conseil
MARQUE = ch("marque", "Nom de votre cabinet", "Cabinet Kandé", 24, True)
PIED = [RES, TEL]
pts = lst("point_", "Point", ["Nous examinons votre situation", "Nous repérons la cause du blocage", "Nous vous guidons pas à pas", "Nous suivons jusqu'au résultat"], 44)
m("conseil_alerte", "Conseil – question choc et liste", "service", CONSEIL,
  "Publication de conseil ou d'agence : grande question, explication, encadrés « pas de panique », liste de ce que vous faites et personne surprise à droite.",
  ("#B51A0E", "#F2791F"), ["Playfair Display", "Montserrat", "Poppins"],
  [MARQUE, ch("surtitre", "Mot au-dessus", "VOTRE", 14), ch("titre_1", "Grand mot 1", "Compte", 10, True), ch("titre_2", "Grand mot 2", "bloqué ?", 10, True),
   ch("texte", "Explication", "Votre activité dépend de la *publicité.* Quand le compte est restreint, vos annonces s'arrêtent et les clients se font rares.", 150),
   ch("bulle", "Bulle", "PAS DE PANIQUE !", 20), ch("encadre", "Encadré coloré", "Comprenez d'abord la cause, pour éviter un second blocage.", 90),
   ch("aide", "Encadré sombre", "NOUS POUVONS VOUS AIDER", 30), *pts, *PIED],
  [pc("personne", "Personne (expression marquée, téléphone en main)")],
  [("La question", ["marque", "surtitre", "titre_1", "titre_2", "texte"], ["personne"]), ("La réponse", ["bulle", "encadre", "aide", *cles(pts)], []), ("Contact", ["reseau", "telephone"], [])])

m("conseil_nuit", "Conseil – problème en or sur fond nuit", "service", CONSEIL,
  "Publication sombre et premium : question en grand or, deux encadrés d'explication, étiquettes d'appel et visuel à droite.",
  ("#B3121B", "#F6CE6E"), ["Montserrat", "Poppins"],
  [MARQUE, ch("surtitre", "Début de la question", "Votre dossier", 22, True), ch("titre_1", "Grand titre, ligne 1", "est rejeté", 14, True),
   ch("titre_2", "Grand titre, ligne 2", "encore ?", 14), ch("sous_titre", "Suite", "et vous ne savez plus *quoi fournir.*", 56),
   ch("texte", "Encadré 1", "Vos *pièces* doivent correspondre aux informations demandées. Une différence suffit à bloquer la demande.", 140),
   ch("texte_2", "Encadré 2", "*Chez nous,* on relit votre dossier et on le prépare avant le dépôt.", 110),
   ch("etiquette", "Étiquette 1", "ENVOYEZ « DOSSIER »", 24), ch("etiquette_2", "Étiquette 2", "BLOQUÉ À L'ENVOI ?", 24), *PIED],
  [pc("visuel", "Visuel à droite (personne ou objet)")],
  [("La question", ["marque", "surtitre", "titre_1", "titre_2", "sous_titre"], ["visuel"]), ("L'explication", ["texte", "texte_2", "etiquette", "etiquette_2"], []), ("Contact", ["reseau", "telephone"], [])])

m("conseil_definition", "Conseil – « Qu'est-ce que… ? »", "service", CONSEIL,
  "Explique une notion : grande question en italique doré, carte de définition lumineuse et personne pensive à droite.",
  ("#8E0A0E", "#FFD36B"), ["Playfair Display", "Montserrat", "Poppins"],
  [MARQUE, ch("surtitre", "Début de la question", "Qu'est-ce que", 18, True), ch("titre", "Notion", "l'e-facture ?", 16, True),
   ch("texte", "Définition", "La *facture certifiée* est validée par un système agréé *avant d'être remise au client.* Elle protège le vendeur et l'acheteur.", 170, True),
   ch("appel", "Appel", "Une question ? Écrivez-nous.", 40), *PIED],
  [pc("personne", "Personne avec un téléphone")],
  [("La notion", ["marque", "surtitre", "titre", "texte", "appel"], ["personne"]), ("Contact", ["reseau", "telephone"], [])])

pts = lst("point_", "Raison", ["Pièces manquantes", "Informations contradictoires", "Dépôt hors délai", "Frais non réglés", "Mauvais formulaire"], 34)
m("conseil_raisons", "Conseil – les raisons et notes collées", "service", CONSEIL,
  "Liste de causes ou d'erreurs : titre en trois temps, liste fléchée et personne à droite avec de petites notes collées.",
  ("#B00F12", "#FFD04D"), ["Playfair Display", "Montserrat", "Poppins"],
  [MARQUE, ch("titre_1", "Titre, ligne 1", "Pourquoi votre", 18, True), ch("titre_2", "Mot en or", "Dossier", 10, True), ch("titre_3", "Titre, ligne 3", "est refusé", 16),
   ch("intro", "Phrase avant la liste", "Il peut être *refusé* à cause de :", 48), *pts,
   ch("note_1", "Note collée 1", "Refusé !", 16), ch("note_2", "Note collée 2", "Que faire ?", 16), ch("note_3", "Note collée 3", "Pourquoi ?", 16), *PIED],
  [pc("personne", "Personne pensive")],
  [("Le titre", ["marque", "titre_1", "titre_2", "titre_3", "intro"], ["personne"]), ("La liste", [*cles(pts), "note_1", "note_2", "note_3"], []), ("Contact", ["reseau", "telephone"], [])])

for f in M:
    f["formats"] = FORMATS[f["id"]]
    ecrire(f)
    with open(os.path.join(RACINE, f["id"], "gabarit.html"), "w", encoding="utf-8") as h:
        h.write(G.gabarit(f["id"]))
print(len(M), "modèles écrits")
