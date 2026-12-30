# Proposition : afficher le taux de réussite des tests

## Objectif

Fournir un indicateur simple depuis les résultats de Test Generation, sans SLM ni outil de couverture supplémentaire.

## Calcul proposé

`taux de réussite = réussis / (réussis + échoués) * 100`

Afficher `N/A` si aucun test n'a été comptabilisé, plutôt que `0 %`.

## Présentation

Nommer l'indicateur **Taux de réussite** ou **Tests réussis**, et non
**Coverage** : ce calcul ne mesure pas les lignes de code exécutées.

Garder un champ distinct, par exemple `pass_rate_percent`; réserver
`coverage_percent` à une éventuelle mesure réelle de couverture du code.

## À examiner

Les compteurs proviennent de la sortie de `pytest`; vérifier que le rapport
indique clairement quels tests ont été exécutés. Proposition seulement :
aucun changement de code n'est demandé.
