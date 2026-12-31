# Proposition : contrôles DevOps statiques

> Proposition à examiner ; aucun changement de code n'est demandé.

## Objectif

Réduire les appels SLM : l'agent vérifie de manière déterministe les fichiers et pratiques DevOps.

## Fonctionnement proposé

- Inventorier Dockerfiles, Compose, Terraform (`.tf`), manifests Kubernetes et workflows GitHub Actions.
- L'absence d'une famille de fichiers n'est pas automatiquement une erreur : cela dépend du projet.
- Vérifier sans SLM : non-root, secrets exposés, permissions, limites de ressources et multi-stage si pertinent.
- Rapporter règle, fichier/ligne, preuve masquée et recommandation ; indiquer les cas non applicables ou non vérifiables.
- Garder le SLM facultatif pour expliquer les résultats, jamais pour décider seul si une règle est respectée.

## Bénéfices et limites
note: le devops agent pas lappel de exceter qlq chose a distace dans le repose ou verfier gh cmd etc, on reste juste ne local  ce qui deveopler juste 
Résultats rapides, reproductibles et testables ; les règles demandent de la maintenance et peuvent produire des faux positifs. Un inventaire complet des chemins est nécessaire. L'agent inspecte et rapporte : aucune modification, aucun déploiement ni écriture GitHub automatique.

## À décider

Familles et règles initiales, sévérité et éventuel usage secondaire du SLM.
