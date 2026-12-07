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

## En local
    pip install -r requirements.txt
    playwright install chromium
    python3 app.py
