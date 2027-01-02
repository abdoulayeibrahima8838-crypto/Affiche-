# PROJET — NON PUBLIÉ — Conditions d'utilisation et confidentialité d'Affiche+ (phase pilote)

> Document de travail. Il n'est relié à aucune page du site. Les passages entre [crochets] sont à compléter.
> À faire relire par un juriste avant toute publication.

## A. Conditions d'utilisation

1. **Éditeur.** Affiche+ est édité par [nom ou raison sociale, forme juridique, RCCM, NIF, adresse à Niamey]. Contact : WhatsApp +227 96 53 44 94.
2. **Objet.** Affiche+ permet de créer des affiches publicitaires à partir de modèles.
3. **Phase pilote.** Le service est en essai. L'accès se fait sur invitation. Des fonctions peuvent changer, être suspendues ou retirées. L'accès d'un compte peut être retiré en cas d'abus.
4. **Compte.** Un compte correspond à un numéro de téléphone et à un code secret. Le titulaire garde son code secret et répond de l'usage de son compte.
5. **Contenus du client.** Le client reste propriétaire de ses textes, photos et logos. Il garantit avoir le droit de les utiliser et l'accord des personnes reconnaissables (celui des parents pour un enfant). Il autorise Affiche+ à les traiter pour la seule fabrication de ses affiches.
6. **Contenus interdits.** Contenus illégaux, trompeurs, haineux, sexuels ou violents ; usurpation d'identité ou de marque ; faux documents officiels.
7. **Intelligence artificielle.** Les textes et images proposés par l'IA peuvent contenir des erreurs. Le client vérifie les prix, dates, numéros, noms et l'orthographe avant de publier ou d'imprimer. Une personne créée par l'IA est une illustration et ne doit pas être présentée comme une personne réelle.
8. **Points et paiements.** 1 point = 100 F CFA. Une affiche coûte 20 points. Le paiement se fait par Mobile Money ; les points sont crédités après vérification de la référence. Les points achetés sont valables 60 jours. Une création qui échoue est remboursée en points. Le nombre d'images IA est limité par compte et par mois.
   - [À décider : remboursement en argent (cas, délai) ; sort des points si le service pilote s'arrête.]
9. **Disponibilité et responsabilité.** Le service est fourni en l'état pendant le pilote, sans garantie de disponibilité. Le client conserve une copie de ses affiches. [Plafond de responsabilité à rédiger par le juriste.]
10. **Droit applicable.** Droit du Niger ; [juridiction compétente]. Recherche d'un règlement amiable en premier.

## B. Confidentialité

### Données traitées
- Compte : numéro de téléphone, nom d'activité (facultatif), code secret (gardé sous forme chiffrée irréversible), points, formule, historique des opérations, références de paiement.
- Contenus : textes, photos, logos envoyés ; affiches créées ; dictées audio.
- Technique : adresse de connexion (limites d'usage), identifiant d'appareil, journaux du serveur (peuvent contenir le début d'une demande écrite à l'IA).

### Que deviennent les photos envoyées
| Cas | Ce qui se passe | Durée |
|---|---|---|
| Création d'une affiche | La photo est envoyée au serveur pour fabriquer l'image | En mémoire, le temps de la fabrication |
| Affiche fabriquée (photo comprise) | Fichier sur le serveur, accessible à qui possède son adresse longue et aléatoire | Jusqu'au prochain redémarrage ou à la prochaine mise à jour du serveur (aucun effacement programmé) |
| « Mes affiches » et « Mes infos » (compte connecté) | Affiche, photos et logo gardés dans la base pour les retrouver | 20 affiches les plus récentes ; jusqu'à suppression |
| Brouillon | Gardé sur le téléphone du client | Jusqu'à effacement par le client |
| Lecture d'une ancienne affiche ou d'une affiche modèle | Image envoyée à Anthropic (Claude) | Selon les conditions du prestataire |
| Image créée ou retouchée par l'IA | Photo et consigne envoyées à OpenRouter ou Google (Gemini) | Selon les conditions du prestataire |
| Dictée et sous-titres | Son envoyé à Google (Gemini) | Selon les conditions du prestataire |
| Partage depuis WhatsApp | Image gardée en mémoire du serveur | 30 minutes au plus en principe (effacée au partage suivant ou au redémarrage) |
| Connecteur Claude (propriétaire) | Fichiers temporaires | 24 heures |

### Prestataires hors du Niger
Render (hébergement et base), Anthropic, Google, OpenRouter. Les données peuvent donc quitter le Niger. [À vérifier : formalités exigées par la loi nigérienne sur la protection des données personnelles auprès de l'autorité compétente (HAPDP) — déclaration, autorisation de transfert.]

### Ce que nous ne faisons pas
Nous ne vendons pas les données et ne publions pas les affiches d'un client sans son accord. [Aucun outil de publicité ou de suivi : à reconfirmer avant publication.]

### Droits
Le client peut demander l'accès, la correction ou la suppression de ses données par WhatsApp au +227 96 53 44 94. La suppression efface le compte, les affiches gardées en ligne, « Mes infos » et l'historique ; les références de paiement sont conservées pour la comptabilité, sans lien avec la personne. [Durée de conservation comptable à préciser.]

## C. À régler avant publication (note interne, à retirer)
1. Programmer l'effacement des affiches fabriquées (dossier `static/generated`) et annoncer la durée.
2. Afficher le bouton de suppression de compte (la route existe, le bouton est masqué faute de textes validés).
3. Vérifier les conditions de conservation et d'entraînement de chaque prestataire d'IA.
4. Recueillir l'acceptation à l'inscription (case à cocher, date gardée) : non développé.
