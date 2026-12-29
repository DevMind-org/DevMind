# SLM partout vs outils déterministes + SLM ciblé — analyse et recommandation

> Date : 2026-12-19 · Statut : **document de discussion** (aucune migration
> implémentée). Rédigé après les runs réels des Phases 6–9 et l'intégration
> du frontend mock. À lire avec `docs/architecture.md` et
> `FULLY-FUNCTIONAL.md` (racine).

---

## 1. Mon avis en résumé

**Tu as raison, et c'est vérifié par nos propres runs.** Aujourd'hui, le SLM
local fait presque tout : détecter les problèmes, générer les tests, revoir,
documenter. Résultat mesuré chez nous :

- un run complet prend **8 à 15 minutes** ;
- le modèle sort souvent un JSON approximatif qu'il faut normaliser,
  parfois 2 fois (`parse_result`, clés alternatives, sévérités hors schéma) ;
- la génération de tests a déjà produit **0 fichier exploitable** du premier
  coup (fallback smoke-test ajouté ensuite) ;
- un appel documentation a **timeout** sur un run réel ;
- la « détection » du SLM n'est ni reproductible, ni mesurable : deux runs
  sur le même code ne donnent pas les mêmes findings.

Un petit modèle local est excellent pour **expliquer, résumer, suggérer** —
c'est-à-dire produire du langage à partir de faits. Il est mauvais pour
**mesurer et détecter**, parce que ce sont des tâches fermées, déterministes,
que des outils spécialisés font en quelques secondes, pareil à chaque fois.

**Ma recommandation : inverser les rôles.**

- **Les outils font la preuve** : ils détectent, mesurent, exécutent
  (Semgrep, SonarQube, pytest, coverage, ruff, analyse de complexité…).
- **Le backend valide et normalise** : parsing, déduplication, classification
  par règles (sévérité, catégorie, nouveauté), fingerprint stable par finding.
- **Le SLM explique** : uniquement sur les findings retenus — explication
  simple pour l'utilisateur, cause probable, suggestion de correctif,
  résumé pour la review, génération de tests ciblée sur le code non couvert.
- **L'humain tranche** : ce qui devient un ticket GitHub passe par les
  approbations existantes — jamais d'action automatique silencieuse.

Le SLM reste présent partout où le langage apporte de la valeur, mais il ne
devient plus le maillon lent et fragile de la chaîne.

---

## 2. Le problème de fond : « détecter » n'est pas « expliquer »

| Travail | Nature | SLM local | Outil dédié |
|---|---|---|---|
| Trouver une injection SQL, un secret en dur, un `eval()` | Reconnaissance de motifs connue | Lent, hasardeux, faux négatifs | Semgrep/Bandit/Gitleaks : secondes, reproductible |
| Mesurer complexité, duplication, couverture | Calcul exact sur l'AST/les métriques | Incapable d'être exact | SonarQube, radon, coverage : exact par construction |
| Exécuter les tests et dire ce qui passe | Exécution réelle de code | Ne « sait » pas sans exécuter | pytest dans la sandbox : vérité terrain |
| Expliquer un finding en langage simple | Génération de texte contextualisé | **Excellent usage** | Disent rien sans le SLM |
| Suggérer un correctif ciblé | Raisonnement sur le code + le finding | **Bon usage** (à valider en sandbox) | À la main, sauf autofix limités |
| Rédiger la documentation / résumé de review | Génération de texte | **Excellent usage** | Templates squelettiques seulement |

Autrement dit : **les outils produisent des faits, le SLM produit du sens.**
Mélanger les deux (demander au SLM de faire les deux) donne le pire des deux
mondes : lent *et* approximatif, parce que chaque étape d'exécution dépend
d'une génération de texte réussie au premier coup.

C'est exactement ce qui nous est arrivé : tout le pipeline attendait que le
modèle produise le bon JSON, le bon test, la bonne explication, dans les
délais. Quand un maillon texte cassait (parse, timeout), tout le run
devenait `partial`.

---

## 3. Architecture cible

```mermaid
flowchart LR
    subgraph Outils["Outils déterministes (rapides, reproductibles)"]
        SG[Semgrep<br/>sécurité + motifs]
        SQ[SonarQube<br/>qualité + quality gate]
        TC[pytest + coverage<br/>dans la sandbox]
        ST[ruff / complexité<br/>métriques AST]
    end

    subgraph Backend["Backend : validation + normalisation"]
        N[Parsing + déduplication<br/>fingerprint fichier+ligne+règle]
        C[Classification par règles<br/>sévérité, catégorie, nouveauté]
        P[Priorisation<br/>top N findings pour le SLM]
    end

    subgraph SLM["SLM local (borné, optionnel par finding)"]
        E[Explique<br/>cause + en langage simple]
        F[Suggère un correctif<br/>vérifié en sandbox]
        G[Génère des tests<br/>sur le code non couvert]
        R[Résumé review / docs]
    end

    UI[Frontend<br/>issues classées, tickets, résultats]
    TK[Tickets GitHub<br/>via approbation]

    Outils --> N --> C --> P --> UI
    P --> SLM --> UI
    UI --> TK
    TC --> F
    TC --> G
```

Points clés :

1. **Un finding = un objet normalisé unique**, quelle que soit la source
   (Semgrep, SonarQube, pytest, ruff) :

   ```text
   {source, rule_id, file, line, severity, category, message,
    fingerprint = hash(source|rule|file|ligne-normalisée)}
   ```

   C'est ce *fingerprint* qui permet de dédupliquer entre outils et entre
   runs, et de suivre « nouveau / déjà vu / corrigé » comme le ferait un
   vrai gestionnaire d'issues.
2. **Le SLM ne reçoit que les findings priorisés** (ex. top 10–20, ou ceux
   en sévérité `high+`), avec un prompt borné. 20 explications courtes
   coûtent infiniment moins cher qu'une analyse complète du repo en texte —
   et si le SLM timeout, le finding déterministe reste affiché, juste sans
   explication.
3. **Les tickets sont créés depuis les findings normalisés**, pas depuis du
   texte libre : un bouton « Créer un ticket » par finding (ou par groupe),
   qui passe par l'approbation existante puis crée une issue GitHub
   structurée (titre = règle + fichier, corps = preuve outil + explication
   SLM si disponible).

---

## 4. Mapping agent actuel → outil + rôle SLM résiduel

| Agent actuel | Aujourd'hui (SLM fait tout) | Cible hybride | Rôle SLM conservé |
|---|---|---|---|
| **Code Analysis** | Le modèle « trouve » les problèmes en lisant le code | **Semgrep + ruff + complexité** détectent ; SonarQube si le projet est scanné/connecté | Explique les findings retenus, priorise, rédige le résumé |
| **Review** | Le modèle relit tout le code | Revue **sur le diff + les findings des outils** (pas de relecture libre) | Verdict, commentaires ciblés, notes de maintenabilité |
| **Test Generation** | Le modèle invente des tests pour des cibles choisies | **pytest + coverage existants d'abord** : exécuter ce qui existe, mesurer la couverture réelle | Génère des tests **uniquement pour le code non couvert**, validés en sandbox (seuls les tests qui passent sont conservés) |
| **Debug** | Le modèle diagnostique à partir du résumé d'échec | Parsing déterministe des échecs pytest (test, fichier, message, stack) | Propose le correctif ; re-vérification sandbox (déjà notre pattern) |
| **Quality assessment** | Déjà SonarQube réel (measures/issues) | Inchangé — c'est le modèle à généraliser | Aucun (ou résumé du gate) |
| **DevOps** | Le modèle « observe » le repo | Détections déterministes : présence/absence de Dockerfile, workflows, pins de versions, secrets versionnés | Rédige les recommandations et le commentaire PR (approbation existante) |
| **Documentation** | Le modèle génère tout | Squelette déterministe (arborescence, endpoints, commandes) | Rédige les sections à partir du squelette |
| **Tickets (nouveau rôle)** | N'existant pas | Construction déterministe depuis les findings normalisés | Titre/corps reformulés en langage clair si l'utilisateur le demande |

Ce qui ne change pas : l'orchestration, la sandbox, les approbations,
l'audit, le rapport, le frontend hybride déjà livré. On remplace
**l'intérieur** de deux agents (analyse, partie détection de la review) et
on spécialise les autres — pas de réécriture du système.

---

## 5. Testing : « on lance les commandes prêtes, on voit les résultats »

C'est déjà le morceau le plus sain de l'architecture actuelle, il suffit de
le rendre principal au lieu d'accessoire :

1. **Exister d'abord** : si le projet a des tests, on les lance tels quels
   dans la sandbox (`pytest -q` — commande détectée/heuristique par projet :
   présence de `pytest.ini` / `pyproject.toml` / `setup.cfg`, sinon défaut
   `pytest`), on parse la sortie (nb passés/échoués, noms en échec, résumé)
   et la couverture (`coverage.xml`).
2. **Compléter ensuite** : le SLM ne génère des tests que pour les fonctions
   **non couvertes** que pytest/coverage viennent de mesurer, un fichier à
   la fois, exécutés immédiatement ; seuls les tests qui passent sont gardés.
3. **Résultat affiché** : compteurs réels, liste des échecs (nom, fichier,
   message extraits de la sortie — pas inventés), couverture avant/après si
   de nouveaux tests sont ajoutés.

Conséquence : « lancer les tests » devient une opération de quelques
secondes, reproductible, dont le résultat ne dépend plus de l'humeur du
modèle.

---

## 6. Plan de migration (compatible avec l'existant)

1. **Format de finding commun** — définir le schéma normalisé ci-dessus et
   l'écrire dans le rapport à côté des findings SLM actuels (rétrocompatible :
   `source="ai"` pour l'existant). Aucun changement frontend requis au début :
   les pages Analysis/Issues affichent déjà ce format.
2. **Semgrep en lecture seule** — l'installer dans l'image sandbox
   (aujourd'hui : `pytest` + `coverage` seulement ; Semgrep est rapide à
   ajouter, ~image plus lourde mais acceptable) et/ou l'appeler depuis le
   backend hôte. Règles par défaut bornées (ex. `p/security-audit` +
   `p/python` selon ta décision), sortie `--json`, timeout court.
   **Validation** : temps par repo, nb de findings vs analyse SLM actuelle
   sur le fixture et sur `efficient-slm-se-assistant`.
3. **Normalisation + déduplication** — parser les sorties Semgrep/Sonar/pytest
   vers le format commun, fingerprint, tri par sévérité. C'est du code
   déterministe classique, testable unitairement sans aucun SLM.
4. **SLM en explication bornée** — pour chaque finding du top-N, un appel
   court (prompt fermé : *explique en 2-3 phrases + risque + première piste
   de correctif*), résultat **mis en cache par fingerprint** (même finding =
   jamais réexpliqué). Échec du SLM → finding affiché sans explication,
   pas de run en `partial` pour ça.
5. **Tickets depuis les findings** — bouton par finding/groupe dans Issues ;
   création d'issue GitHub via le mécanisme d'approbation existant
   (`github.add_issue_comment` → élargir au bon outil MCP d'issues, voir le
   point ouvert `add_issue_comment` non découvert dans le run réel du
   2026-12-19).
6. **Tests d'abord** — inverser Test Generation : exécution de la suite
   existante + coverage en tête de pipeline ; génération SLM seulement sur
   le non-couvert, toujours validée sandbox.
7. **Mesure avant/après** — comparer sur les mêmes repos (fixture +
   `efficient-slm-se-assistant`) : durée totale, nb d'appels SLM, nb de
   findings vérifiables à la main, taux de faux positifs par source.
   Critère de succès proposé : run d'analyse **< 2 minutes** hors génération
   de tests, findings 100 % traçables à une règle d'outil.

Chaque étape est indépendante et livrable seule ; l'étape 5 (tickets)
réutilise l'approbation déjà en production.

---

## 7. Limites et risques (en toute honnêteté)

- **Les outils ont aussi des faux positifs.** Semgrep sans règles ajustées
  peut bruiter. Parade : règles par défaut sobres + la classification
  humaine reste possible (statuts open/ignored déjà dans les types front).
- **SonarQube n'est pas instantané** : un scan complet peut prendre des
  minutes et exige un serveur + un projet déjà configuré. C'est le prix de
  mesures fiables (complexité, duplication, coverage) — d'où Semgrep/ruff
  comme « premier passage » rapide, Sonar en couche qualité séparée.
- **Le SLM en curation coûte quand même cher** si on lui demande d'expliquer
  200 findings : le top-N + le cache par fingerprint sont obligatoires,
  pas optionnels.
- **Plusieurs sources de findings = déduplication à soigner**, sinon
  l'utilisateur voit le même problème trois fois (Semgrep + Sonar + SLM).
  Le fingerprint + la source prioritaire règlent l'essentiel.
- **L'explication du SLM reste un texte** : elle peut se tromper sur la
  cause. Elle doit être présentée comme une *piste*, avec la preuve outil
  (règle, ligne, message d'origine) toujours visible à côté.

---

## 8. Conclusion

Le projet actuel prouve que le workflow complet fonctionne (agents,
sandbox, approbations, rapport, UI), mais il paie le prix fort pour faire
porter au SLM des tâches pour lesquelles il est le mauvais outil :
lent, non reproductible, et fragile sur la forme. Passer à
**outils pour détecter/mesurer/exécuter + SLM pour expliquer/suggérer/
rédiger** rend le même produit **plus rapide, plus fiable et plus crédible**
— les findings affichés seront vrais par construction, et le SLM ne sera
plus qu'un accélérateur de compréhension, jamais un point de panne.

Décisions qui débloquent la migration (cf. `FULLY-FUNCTIONAL.md` §3) :
règles Semgrep retenues, top-N d'explications par run, tickets automatiques
vers quels repos/labels, et si les scans SonarQube doivent être déclenchés
par le projet ou rester en lecture d'analyses existantes.
