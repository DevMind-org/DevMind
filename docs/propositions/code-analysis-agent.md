# Proposition : détecter les technologies du projet

> Proposition additive ; l'analyse actuelle des problèmes reste inchangée.

## Objectif

Ajouter au rapport la liste des technologies détectées dans le dépôt.

## Fonctionnement proposé

- Parcourir les extensions et fichiers de configuration disponibles.
- Croiser les indices (ex. `.py` / `pyproject.toml`, `package.json`, `pom.xml`, `go.mod`) pour limiter les erreurs.
- Détecter la liste de manière déterministe, sans appel SLM.
- Joindre les fichiers qui justifient chaque technologie détectée.
- Ne pas affirmer une technologie sans preuve dans les fichiers analysés.

## Intérêt et limites

Donne un aperçu rapide de la stack. Les fichiers ne révèlent pas toujours les versions ou dépendances réellement utilisées ; présenter les résultats comme des détections, pas comme un inventaire exhaustif.

## À décider

- Technologies et fichiers indicateurs pris en charge au départ.
- Format de la liste dans le rapport d'analyse.
