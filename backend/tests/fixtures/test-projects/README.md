# Petits projets de test

Ces trois projets sont des fixtures isolées pour les essais de l'application.
Ils contiennent volontairement quelques défauts et tests qui échouent :

- `python/` : erreur de calcul, `eval()` et requête SQL formatée.
- `java/` : erreur de calcul dans `multiply`.
- `javascript/` : erreur de calcul et `eval()`.

Les fichiers Docker, Compose, CI, Kubernetes et Terraform sont des exemples de
configuration, pas des déploiements à appliquer. Aucun vrai secret n'est inclus.
Ne pas utiliser ces projets en production.

Le backend ne sélectionne pas encore ces dossiers automatiquement : son mode
fixture actuel charge `backend/tests/fixtures/sample-project`.
