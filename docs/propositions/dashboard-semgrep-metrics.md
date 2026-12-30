# Proposition : indicateurs Semgrep du dashboard

## Objectif

Remplacer `Quality`, `Coverage` et `Security findings`, actuellement à zéro, par des valeurs calculées depuis Semgrep.

## Indicateurs proposés

- **Semgrep findings** : nombre total de constats.
- **High / Critical** : nombre de constats de sévérité haute ou critique.
- **Files affected** : nombre de fichiers distincts avec au moins un constat.

Les trois valeurs proviennent de `report.semgrep.findings`, sans SonarQube ni appel SLM. Semgrep ne mesure ni la couverture des tests ni un Quality Gate.

## Disponibilité

Afficher `0` si Semgrep a terminé sans constat ; afficher `N/A` s'il est indisponible ou n'a pas pu analyser le projet.

## Intégration à examiner

La page est `frontend/src/pages/Dashboard/index.tsx` ; l'adaptation des données projet se fait dans `frontend/src/api/adapters.ts`. Proposition seulement : aucun code n'est modifié.
