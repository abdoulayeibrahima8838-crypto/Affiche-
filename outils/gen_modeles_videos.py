"""Écrit les fiches (modele.json) des vidéos modèles 2 à 5.
Usage : python outils/gen_modeles_videos.py"""
import json
import os

RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "videos")

ICONES = [
    ("sac", "Sac d’achat"), ("recu", "Reçu, facture"), ("main", "Main tendue"), ("telephone", "Téléphone"),
    ("goutte", "Goutte d’eau"), ("maison", "Maison"), ("coeur", "Cœur"), ("etoile", "Étoile"), ("bouclier", "Bouclier"),
    ("ampoule", "Ampoule, idée"), ("megaphone", "Mégaphone"), ("camion", "Camion, livraison"), ("argent", "Billet, argent"),
    ("horloge", "Horloge"), ("groupe", "Groupe de personnes"), ("ecole", "École"), ("sante", "Santé"), ("feuille", "Feuille, nature"),
    ("cadenas", "Cadenas, sécurité"), ("carte", "Carte, lieu"), ("coche", "Coche"),
]


def ch(cle, label, exemple, mx, aide="", requis=False):
    d = {"cle": cle, "label": label, "exemple": exemple, "max": mx, "aide": aide or f"Exemple : « {exemple} »."}
    if requis:
        d["requis"] = True
    return d


def ph(cle, label, aide, detourer=False):
    return {"cle": cle, "label": label, "detourer": detourer, "aide": aide}


def picto(cle, label, defaut):
    return {"cle": cle, "label": label, "defaut": defaut, "choix": [{"valeur": v, "label": l} for v, l in ICONES]}


MOT = "Mettez le mot à colorer entre *astérisques*."
LOGO = ph("logo", "Logo (facultatif)", "PNG de préférence ; il apparaît au début et à la fin.")

M2 = {
    "id": "message_scenes", "ordre": 2, "nom": "Message de sensibilisation en scènes", "categorie": "video", "domaine": "Vidéos",
    "description": "Vidéo verticale de 30 s pour une campagne ou un message important : une phrase forte par scène (4 à 6), "
                   "scènes claires et scènes en couleur pleine avec pictogramme, carte de 3 objectifs cochés, logo et slogan final.",
    "largeur": 1080, "hauteur": 1920, "duree": 30, "fps": 25, "polices": ["Montserrat", "Poppins"],
    "couleurs": {"principale": "#1E9A47", "accent": "#EE7F1A"},
    "musique": "/static/videos/musique_message.m4a", "apercu_video": "/static/videos/message_scenes.mp4",
    "champs": [
        ch("surtitre", "Petit titre en haut", "Campagne citoyenne", 26),
        ch("phrase_1", "Phrase 1", "Chaque goutte *compte.*", 46, "Une phrase courte et forte. " + MOT, True),
        ch("etiquette_1", "Étiquette de la phrase 1 (facultatif)", "", 16, "Public visé en 1 ou 2 mots (ex. « Parents »). Laissez vide si inutile."),
        ch("phrase_2", "Phrase 2", "Un robinet qui fuit, *ce sont des litres perdus.*", 56, MOT, True),
        ch("etiquette_2", "Étiquette de la phrase 2 (facultatif)", "", 16),
        ch("phrase_3", "Phrase 3", "Montrez *le bon geste* à vos enfants.", 50, MOT, True),
        ch("etiquette_3", "Étiquette de la phrase 3 (facultatif)", "Parent", 16),
        ch("phrase_4", "Phrase 4", "Réparez *vos fuites* sans attendre.", 50, MOT, True),
        ch("etiquette_4", "Étiquette de la phrase 4 (facultatif)", "Commerçant", 16),
        ch("phrase_5", "Phrase 5 (facultatif)", "", 50, MOT),
        ch("etiquette_5", "Étiquette de la phrase 5 (facultatif)", "", 16),
        ch("phrase_6", "Phrase 6 (facultatif)", "", 50, MOT),
        ch("etiquette_6", "Étiquette de la phrase 6 (facultatif)", "", 16),
        ch("avant_etiquette", "Texte avant les étiquettes", "Vous êtes…", 18),
        ch("objectifs_titre", "Titre des objectifs", "Nos objectifs", 26),
        ch("objectif_1", "Objectif 1", "Moins de gaspillage", 24, requis=True),
        ch("objectif_1_detail", "Détail de l'objectif 1", "dans chaque foyer", 34),
        ch("objectif_2", "Objectif 2", "Des factures allégées", 24),
        ch("objectif_2_detail", "Détail de l'objectif 2", "chaque mois", 34),
        ch("objectif_3", "Objectif 3", "Un quartier plus propre", 24),
        ch("objectif_3_detail", "Détail de l'objectif 3", "pour tous", 34),
        ch("slogan", "Slogan final", "« L'eau, *c'est la vie !* »", 50, MOT, True),
        ch("signature", "Signature", "Votre association", 34),
        ch("contact", "Site ou numéro (facultatif)", "", 34),
    ],
    "options": [picto(f"picto_{i}", f"Pictogramme de la phrase {i}", d)
                for i, d in enumerate(["goutte", "maison", "groupe", "main", "etoile", "coeur"], 1)],
    "photos": [LOGO],
    "etapes": [
        {"titre": "Le message", "champs": ["surtitre", "phrase_1", "phrase_2", "phrase_3", "phrase_4", "phrase_5", "phrase_6"], "photos": ["logo"]},
        {"titre": "Publics et pictogrammes", "champs": ["avant_etiquette", "etiquette_1", "etiquette_2", "etiquette_3", "etiquette_4", "etiquette_5", "etiquette_6"],
         "options": ["picto_1", "picto_2", "picto_3", "picto_4", "picto_5", "picto_6"], "photos": []},
        {"titre": "Objectifs", "champs": ["objectifs_titre", "objectif_1", "objectif_1_detail", "objectif_2", "objectif_2_detail", "objectif_3", "objectif_3_detail"], "photos": []},
        {"titre": "La fin", "champs": ["slogan", "signature", "contact"], "photos": []},
    ],
    "consignes_ia": "Vidéo de sensibilisation en scènes (30 s). À partir de la phrase du client, écris 4 phrases fortes (5 ou 6 seulement si le "
                    "message l'exige), chacune de 3 à 8 mots, du constat à l'action ; mets entre *astérisques* les 1 à 3 mots clés de chaque phrase. "
                    "Étiquettes : le public concerné en 1-2 mots, seulement pour les phrases qui s'adressent à un public précis (sinon vide). "
                    "3 objectifs courts (2-4 mots) avec un détail court. Un slogan final entre « » avec un mot clé entre *astérisques*. "
                    "Signature : le nom de l'organisation seulement si le client le donne.",
}

M3 = {
    "id": "guide_etapes", "ordre": 3, "nom": "Guide en étapes", "categorie": "video", "domaine": "Vidéos",
    "description": "Vidéo de 40 s qui explique un chemin ou une démarche étape par étape : titre, 3 à 5 étapes numérotées avec "
                   "une capture ou un plan dans une fenêtre, pastille, légende en bas, et fin avec logo, phrase et site. Format vertical ou horizontal.",
    "largeur": 1080, "hauteur": 1920, "format": "vertical", "formats": {"vertical": [1080, 1920], "horizontal": [1920, 1080]},
    "duree": 40, "fps": 25, "polices": ["Montserrat", "Poppins"],
    "couleurs": {"principale": "#2E7D32", "accent": "#F08A1C"},
    "musique": "/static/videos/musique_guide.m4a", "apercu_video": "/static/videos/guide_etapes.mp4",
    "champs": [
        ch("lieu", "Petit titre (lieu ou thème)", "Votre quartier", 24),
        ch("titre_1", "Titre, ligne 1", "Comment venir", 22, requis=True),
        ch("titre_2", "Titre, ligne 2 (en couleur)", "à notre boutique ?", 24),
        ch("intro", "Légende de l'introduction", "Suivez ces étapes simples, depuis le grand marché.", 90),
    ] + [x for i, (tt, pa, lg) in enumerate([
        ("Le grand marché", "Point de départ", "Partez de l'entrée principale du grand marché."),
        ("La pharmacie", "Tournez à droite", "Au carrefour de la pharmacie, prenez à droite."),
        ("Le terrain de sport", "Continuez tout droit", "Longez le terrain de sport sur 200 mètres."),
        ("La boutique", "Arrivée", "La boutique est en face, porte bleue."),
        ("", "", ""),
    ], 1) for x in [
        ch(f"etape_{i}", f"Étape {i} : titre" + ("" if i <= 3 else " (facultatif)"), tt, 24, requis=i <= 3),
        ch(f"etape_{i}_pastille", f"Étape {i} : pastille", pa, 22),
        ch(f"etape_{i}_legende", f"Étape {i} : légende", lg, 90),
    ]] + [
        ch("fin_petit", "Petit titre de fin", "En cas de doute", 24),
        ch("fin_phrase", "Phrase de fin", "Appelez-nous, on vous guide !", 40, requis=True),
        ch("fin_bouton", "Site ou numéro (bouton)", "+227 90 00 00 00", 28),
    ],
    "photos": [LOGO] + [ph(f"etape_{i}_image", f"Étape {i} : capture ou plan", "Capture d'écran d'une carte ou d'une page, ou photo du lieu. Sans image, un petit plan est dessiné.")
                        for i in range(1, 6)],
    "etapes": [
        {"titre": "Le titre", "champs": ["lieu", "titre_1", "titre_2", "intro"], "photos": ["logo"]},
        {"titre": "Étapes 1 et 2", "champs": ["etape_1", "etape_1_pastille", "etape_1_legende", "etape_2", "etape_2_pastille", "etape_2_legende"], "photos": ["etape_1_image", "etape_2_image"]},
        {"titre": "Étapes 3 à 5", "champs": ["etape_3", "etape_3_pastille", "etape_3_legende", "etape_4", "etape_4_pastille", "etape_4_legende", "etape_5", "etape_5_pastille", "etape_5_legende"],
         "photos": ["etape_3_image", "etape_4_image", "etape_5_image"]},
        {"titre": "La fin", "champs": ["fin_petit", "fin_phrase", "fin_bouton"], "photos": []},
    ],
    "consignes_ia": "Guide en étapes (40 s). À partir de la demande, écris un titre en 2 lignes (la 2e est la partie importante), une légende "
                    "d'introduction (≤ 90 car.), puis 3 à 5 étapes dans l'ordre : titre court (lieu ou action, ≤ 24 car.), pastille (2-3 mots, "
                    "ex. « Tournez à droite », « Arrivée ») et une légende claire d'une phrase (≤ 90 car.). Ne reprends que les lieux et repères "
                    "que le client donne ; n'invente aucun nom de rue ni distance. Fin : petit titre, phrase d'appel, et le site ou numéro du client.",
}

M4 = {
    "id": "presentation_appli", "ordre": 4, "nom": "Présentation d'application", "categorie": "video", "domaine": "Vidéos",
    "description": "Vidéo verticale de 36 s pour présenter une application ou un site : fond nuit avec lueurs dorées, "
                   "téléphone qui montre 3 à 5 captures d'écran avec légende, écran du nom et du slogan, carte finale avec badge.",
    "largeur": 1080, "hauteur": 1920, "duree": 36, "fps": 25, "polices": ["Montserrat", "Poppins", "Playfair Display"],
    "couleurs": {"principale": "#0E2149", "accent": "#E2B04A"},
    "musique": "/static/videos/musique_appli.m4a", "apercu_video": "/static/videos/presentation_appli.mp4",
    "champs": [
        ch("nom_appli", "Nom de l'application ou du site", "MonMarché", 18, requis=True),
        ch("site", "Site ou lien", "monmarche.app", 30),
    ] + [x for i, (a, b) in enumerate([
        ("Créez votre compte", "en quelques instants"),
        ("Choisissez vos articles", "dans les rayons"),
        ("Payez par mobile", "en toute sécurité"),
        ("Suivez la livraison", "jusqu'à votre porte"),
        ("", ""),
    ], 1) for x in [
        ch(f"ecran_{i}", f"Écran {i} : légende" + ("" if i <= 3 else " (facultatif)"), a, 30, requis=i <= 3),
        ch(f"ecran_{i}_suite", f"Écran {i} : 2e ligne (en couleur)", b, 32),
    ]] + [
        ch("slogan_1", "Slogan, ligne 1", "Votre marché,", 30),
        ch("slogan_2", "Slogan, ligne 2 (italique)", "toujours dans la poche.", 34),
        ch("badge", "Badge de la carte finale", "Nouveau", 16),
        ch("fin_1", "Carte finale, ligne 1", "Disponible", 24),
        ch("fin_2", "Carte finale, ligne 2 (en couleur)", "dès aujourd'hui.", 26),
        ch("fin_phrase", "Phrase de la carte finale", "Téléchargez-la et faites vos courses sans bouger.", 80),
        ch("contact", "Numéro ou mention en bas (facultatif)", "", 34),
    ],
    "photos": [LOGO] + [ph(f"capture_{i}", f"Écran {i} : capture d'écran", "Capture verticale de votre application ou de votre site sur téléphone. Sans capture, un écran simple est dessiné.")
                        for i in range(1, 6)],
    "etapes": [
        {"titre": "L'application", "champs": ["nom_appli", "site"], "photos": ["logo"]},
        {"titre": "Écrans 1 à 3", "champs": ["ecran_1", "ecran_1_suite", "ecran_2", "ecran_2_suite", "ecran_3", "ecran_3_suite"], "photos": ["capture_1", "capture_2", "capture_3"]},
        {"titre": "Écrans 4 et 5", "champs": ["ecran_4", "ecran_4_suite", "ecran_5", "ecran_5_suite"], "photos": ["capture_4", "capture_5"]},
        {"titre": "La fin", "champs": ["slogan_1", "slogan_2", "badge", "fin_1", "fin_2", "fin_phrase", "contact"], "photos": []},
    ],
    "consignes_ia": "Présentation d'application (36 s). À partir de la demande, écris pour 3 à 5 écrans une légende en 2 lignes : la 1re est "
                    "l'action (verbe à l'impératif, ≤ 30 car.), la 2e le bénéfice (≤ 32 car.), dans l'ordre d'utilisation de l'appli. "
                    "Slogan en 2 lignes (la 2e plus poétique), badge (1-2 mots), carte finale en 2 lignes et une phrase d'appel (≤ 80 car.). "
                    "Le nom de l'appli et le site : seulement ceux donnés par le client.",
}

M5 = {
    "id": "explication_texte", "ordre": 5, "nom": "Explication en texte animé", "categorie": "video", "domaine": "Vidéos",
    "description": "Vidéo horizontale de 36 s qui explique une règle ou une offre en texte animé : phrases qui apparaissent avec flou, "
                   "mots clés entourés, cartes de chiffres qui comptent, fond bleu à courbes et logo final dans une carte blanche.",
    "largeur": 1920, "hauteur": 1080, "format": "horizontal", "formats": {"horizontal": [1920, 1080], "vertical": [1080, 1920]},
    "duree": 36, "fps": 25, "polices": ["Montserrat", "Poppins"],
    "couleurs": {"principale": "#1D3FBF", "accent": "#7FB2FF"},
    "musique": "/static/videos/musique_explication.m4a", "apercu_video": "/static/videos/explication_texte.mp4",
    "champs": [
        ch("question", "Question d'accroche", "Un retard de *paiement ?*", 44, MOT, True),
        ch("phrase_1", "Phrase 1", "Ce n'est pas une sanction, c'est *une règle.*", 56, MOT, True),
        ch("phrase_2", "Phrase 2", "Plus vous attendez, *plus la note grimpe.*", 56, MOT, True),
        ch("phrase_3", "Phrase 3", "Exemple : *50 000 F* d'abonnement.", 56, MOT),
        ch("phrase_4", "Phrase 4 (facultatif)", "Payez à temps et *gardez vos avantages.*", 56, MOT),
        ch("phrase_5", "Phrase 5 (facultatif)", "", 56, MOT),
        ch("cartes_titre", "Titre des cartes", "Les frais de retard", 30),
        ch("carte_1_libelle", "Carte 1 : libellé", "Après 1 semaine", 24, requis=True),
        ch("carte_1_valeur", "Carte 1 : valeur", "2 000 F", 14, "Un nombre (avec unité) : il est compté à l'écran.", True),
        ch("carte_2_libelle", "Carte 2 : libellé", "Après 2 semaines", 24),
        ch("carte_2_valeur", "Carte 2 : valeur", "5 000 F", 14),
        ch("carte_3_libelle", "Carte 3 : libellé", "Après 1 mois", 24),
        ch("carte_3_valeur", "Carte 3 : valeur", "10 000 F", 14),
        ch("conclusion", "Phrase finale", "Payez *à temps.*", 36, MOT, True),
        ch("devise", "Devise sous le logo", "Simple, clair, *utile.*", 44, MOT),
        ch("contact", "Numéro ou site (facultatif)", "+227 90 00 00 00", 30),
        ch("source", "Petite mention en bas (facultatif)", "", 40, "Ex. la source d'une règle. Laissez vide si inutile."),
    ],
    "photos": [LOGO],
    "etapes": [
        {"titre": "Le message", "champs": ["question", "phrase_1", "phrase_2", "phrase_3", "phrase_4", "phrase_5"], "photos": []},
        {"titre": "Les chiffres", "champs": ["cartes_titre", "carte_1_libelle", "carte_1_valeur", "carte_2_libelle", "carte_2_valeur", "carte_3_libelle", "carte_3_valeur"], "photos": []},
        {"titre": "La fin", "champs": ["conclusion", "devise", "contact", "source"], "photos": ["logo"]},
    ],
    "consignes_ia": "Explication en texte animé (36 s). À partir de la demande, écris une question d'accroche courte, puis 3 à 5 phrases de "
                    "6 à 10 mots qui expliquent pas à pas ; dans chaque phrase, entoure de *astérisques* 1 à 3 mots clés. Cartes : 2 ou 3 paliers "
                    "(libellé court + valeur chiffrée) UNIQUEMENT avec des chiffres donnés par le client, sinon garde les valeurs actuelles. "
                    "Phrase finale courte à l'impératif avec un mot clé, devise courte. Ne donne aucune source juridique inventée.",
}

for m in (M2, M3, M4, M5):
    d = os.path.join(RACINE, m["id"])
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "modele.json"), "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("écrit", m["id"], len(m["champs"]), "champs")
