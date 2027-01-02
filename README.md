# Affiche+

Affiches publicitaires générées à partir de modèles.
L'utilisateur choisit un modèle, remplit ses infos et ajoute ses photos.
Trois façons de donner ses infos : pas à pas (avec aperçu en direct), en un message, ou à partir d'une ancienne affiche.
Claude intervient seulement AVANT la création : il lit le message ou l'affiche, puis vérifie tout
(orthographe, longueurs, formats, dates, adéquation du modèle). Le client accepte ou refuse chaque proposition.
La création de l'image n'appelle pas Claude : les retouches après création sont gratuites.

## Ajouter un modèle
1. Créer `posters/<id>/modele.json` (champs, photos, étapes, domaine, polices, couleurs, format) et `posters/<id>/gabarit.html`.
2. Mettre la classe `fit` sur chaque zone de texte : la taille baisse toute seule si le texte est trop long.
3. Lancer `python3 app.py --apercus` pour créer la miniature dans `static/modeles/`.

## Déploiement sur Render (Docker)
- Type de service : Web Service, environnement **Docker** (le Dockerfile installe Chromium).
- Variable : `ANTHROPIC_API_KEY` (clé de la Console Claude liée au crédit Max).
- Facultatif : `CLAUDE_MODEL` ; `DETOURAGE=1` (et décommenter rembg dans requirements.txt).

## Sécurité (variables Render)
- `AGENT_CONTENU` : absente = agent contenu fermé ; `1` = réservé à `ADMIN_TELEPHONES` et à `AGENT_TELEPHONES` (numéros invités, séparés par des virgules) ; `tous` = ouvert à tous les clients connectés.
- `ADMIN_TELEPHONES` : numéro(s) complet(s) de l'administrateur (8 chiffres = Niger). `ADMIN_CLE` : longue clé secrète demandée en plus sur `/admin` ; sans elle, l'administration est fermée.
- `SECRET_KEY` : signature des connexions (sinon tout le monde est déconnecté à chaque redémarrage).
- `IA_SANS_COMPTE=1` : rouvre l'IA aux visiteurs quand il n'y a pas de base de comptes (fermée par défaut). `IA_TOTAL_PAR_JOUR` (300) : plafond d'appels payants des visiteurs ; le connecteur garde le sien (`MCP_IA_PAR_JOUR`).
- Facultatif : `LIMITE_GENERATE` (60 par 10 min et par adresse), `LIMITE_VIDEOS` (20 par heure), `LIMITE_MODELES` (200 par 10 min), `RENDUS_MAX` (20), `VIDEOS_FILE_MAX` (5), `IMAGE_MAX_PIXELS`, `RENDU_MAX_S` (120), `VIDEO_MAX_S` (2700), `ADRESSE_SURE=0` (ancienne lecture de l'adresse).
- `/sante` : réponse légère publique. Diagnostic complet : `/sante?complet=1` avec l'en-tête `X-Admin-Cle` (et la connexion administrateur si les comptes sont actifs).
- Essais : `python3 -m pytest tests -q` (aucun appel extérieur ; Chromium nécessaire).

## Phase pilote
- **Fermée par défaut** : seuls les comptes validés par l'administrateur utilisent le site ; les comptes déjà inscrits gardent leur accès. `PILOTE=0` rouvre le site à tous.
- Il faut `DATABASE_URL` (sans base de comptes, personne n'entre), `ADMIN_TELEPHONES`, `ADMIN_CLE` et `SECRET_KEY`. Créer le compte administrateur **avant** d'annoncer le site (le numéro n'est pas vérifié par SMS).
- Images IA : `IA_IMAGES_PAR_COMPTE` (10 par compte et par mois ; administrateur non limité). S'ajoute à `IA_IMAGES_PAR_JOUR` et `IA_IMAGES_TOTAL_JOUR`.
- Montage vidéo et motion design (pages, routes, outils du connecteur) : administrateur seul. `VIDEO_OUVERTE=1` les rouvre.

## Vérification du contact et copie de nuit
- Méthode de Fisca AI (`verification.py`), éteinte sans réglages. WhatsApp : `VERIF_CLE` (même valeur que `VERIF_CLE_AFFICHE` dans Fisca AI) ; la personne envoie le code au numéro de Fisca AI. E-mail : `BREVO_API_KEY` + `EMAIL_EXPEDITEUR`, ou `GMAIL_ADRESSE` + `GMAIL_MOT_DE_PASSE_APP`.
- Copie chiffrée (`copie.py`) : `COPIE_CLE` (clé publique, celle de Lissafi+ convient) et `COPIE_DEPOT` (`abdoulayeibrahima8838-crypto/affiche-`). Le fichier `.github/workflows/copie.yml` doit aussi être sur `main`.

## En local
    pip install -r requirements.txt
    playwright install chromium
    python3 app.py

## Connecteur Claude (MCP)

Affiche+ peut être ajouté à Claude comme **connecteur personnalisé** (serveur MCP distant, voir `connecteur.py`).

- **Adresse** : `https://affiche-plus.onrender.com/mcp`
- **Accès** : en-tête `Authorization: Bearer <MCP_JETON>`. `MCP_JETON` est une variable d'environnement Render (longue chaîne aléatoire, gardée secrète). Sans elle, `/mcp` répond 503 (connecteur désactivé).
- **Dans Claude** : Paramètres › Connecteurs › Ajouter un connecteur personnalisé › adresse ci-dessus › en-têtes de requête : `Authorization` = `Bearer <MCP_JETON>`.
- **Outils** : `lister_modeles`, `decrire_modele`, `proposer_textes`, `creer_affiche`, `etat_affiche`, `retoucher_affiche`, `traduire_affiche`, `lien_envoi_photo`, `lister_modeles_video`, `creer_video`, `etat_video`.
- **Photos** : adresse `https://` d'une image, ou lien d'envoi (`lien_envoi_photo`, valable 1 h) : les connecteurs personnalisés ne transmettent pas les fichiers du chat.
- **Résultats** : aperçu de l'affiche, lien PNG pleine résolution et lien d'ouverture dans l'éditeur (`/?mcp=…`), valables 24 h.
- **Points** : gratuits tant que les comptes sont coupés (pas de `DATABASE_URL`) ; sinon débités sur le compte administrateur (`ADMIN_TELEPHONES`), aux tarifs du site.
- **Protocole** : MCP 2026-07-28 (sans session) et versions 2025-11-25 à 2024-11-05 (`initialize`), réponses JSON, pas de flux SSE.
- **Limites** : retouches par l'IA limitées aux textes et aux couleurs (placement et tailles : dans l'éditeur) ; fichiers temporaires effacés au redémarrage du serveur ; vidéo de 1 à 10 minutes, suivie avec `etat_video`.
