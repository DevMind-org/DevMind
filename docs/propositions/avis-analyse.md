# Mon avis sur tes propositions (`docs/propositions/`) — et la meilleure approche applicable

> **Date :** 2026-12-30 · **Périmètre :** les 4 fichiers de `docs/propositions/`
> (`code-analysis-agent.md`, `dashboard-semgrep-metrics.md`, `devops-agent.md`,
> `test-generation-pass-rate.md`) + les fixtures `backend/tests/fixtures/test-projects/`
> (python/java/javascript créés hier).
> **Objectif visé (le tien) :** un dashboard **académique** qui *paraît plein
> de vraies données* — pas un produit commercial. Donc : **remplir avec du
> réel calculé**, jamais avec du réel inventé.
> Aucun code n'a été modifié pour produire cette analyse (sauf commit de
> ton état actuel : `5074c6f`).

---

## 1. Verdict global

**Tes 4 propositions sont bonnes et dans le bon sens** — elles vont toutes
dans la direction déjà validée par l'audit
(`docs/slm-vs-outils-analyse.md`) : déterministe d'abord, SLM ensuite.
Aucune ne demande de réécrire le système. Mon désaccord est seulement sur
**l'ordre d'implémentation** et un détail de vocabulaire (voir §5).

Classement par rapport **valeur académique / effort** :

| Rang | Proposition | Effort | Valeur démo/soutenance |
|---|---|---|---|
| **1** | Taux de réussite des tests (pass rate, ≠ coverage) | Très faible (1 champ + 1 carte) | Élevée : remplace un `Coverage 0%` trompeur par un vrai chiffre |
| **2** | Indicateurs Semgrep du Dashboard | Faible (cartes dérivées du rapport) | Élevée : le Dashboard cesse d'afficher des zéros permanents |
| **3** | Détection de technologies | Faible-moyen (heuristiques fichiers) | Moyenne-élevée : remplit Overview/Repository de façon crédible |
| **4** | Contrôles DevOps statiques | Moyen (règles + preuves) | Élevée : DevOps devient vérifiable, plus seulement une opinion SLM |

**Les 4 sont applicables. Je te propose de les faire dans cet ordre, en 2 commits.**

---

## 2. Proposition par proposition

### 2.1 Taux de réussite des tests — ✅ à faire en premier

Tu as raison sur le fond et sur le nom : `passed/(passed+failed)` n'est
**pas** une couverture. L'appeler « Coverage » est le genre de mensonge
involontaire qu'un jury repère.

- **Calcul :** déjà disponible dans `report.tests`
  (`passed`, `failed`, `failing_test_names`). Aucun nouvel outil.
- **Affichage :** carte Dashboard + tuile Tests :
  `Tests réussis — 100% (1/1)`, `N/A` si `passed+failed == 0`
  (jamais `0%` trompeur quand rien n'a tourné).
- **Champ :** `pass_rate_percent` ajouté à côté de `coverage_percent`
  (réservé à une vraie mesure `coverage.py` plus tard — ne pas le remplir
  avec autre chose).
- **Vérif :** sur la fixture sale actuelle tu as `1 passed / 0 failed` →
  `100%` ; sur un run sans tests exécutés → `N/A`, pas `0%`.

> C'est le correctif le plus rentable : il supprime le `Coverage 0%`
> permanent que tu as vu dans tes screenshots.

### 2.2 Indicateurs Semgrep du Dashboard — ✅ à faire ensuite

Bonne proposition, et encore plus simple que tu ne le penses : tout est
déjà dans `report.semgrep.findings[]`. Pas de nouveau calcul backend.

- **3 cartes honnêtes :**
  - `Semgrep findings` = `findings.length`
  - `High / Critical` = filtre sévérité
  - `Files affected` = `new Set(file).size`
- **Disponibilité :** `0` si Semgrep a tourné sans rien trouver ;
  `N/A` si `semgrep.available === false` ou pas de rapport.
  Ne jamais afficher `0` quand Semgrep n'a pas tourné.
- **Emplacement :** adapter dans `frontend/src/api/adapters.ts`
  (`reportToDashboardMetrics`) + cartes dans `Dashboard/index.tsx`.
  Tu peux garder les anciennes cartes Quality/Coverage/Security **uniquement**
  si elles lisent de vraies mesures SonarQube — sinon les remplacer.

> Résultat démo : après un run sur la fixture sale, le Dashboard affiche
> `5 findings · 3 high · 1 file` — plein, réel, traçable ligne par ligne.

### 2.3 Détection de technologies — ✅ bonne idée, avec une garde

Déterministe, sans SLM, avec **preuves fichiers** : c'est exactement le
pattern qu'il faut. Deux précisions pour que ce soit défendable :

- **Ne jamais affirmer sans preuve.** Chaque tech détectée doit lister
  ses fichiers justificatifs (`evidence: ["pom.xml"]`).
- **Conflits possibles :** un repo peut avoir `package.json` **et**
  `pom.xml` (monorepo). Afficher les deux avec leurs preuves plutôt que
  trancher — c'est plus honnête et ça remplit l'UI sans mentir.
- **Où l'afficher :** badges Overview (remplace les technologies mockées
  actuelles `Java/Spring Boot/Maven…` codées en dur dans l'adaptateur)
  + section du rapport d'analyse (`analysis.technologies_detected`).

Implémentation : fonction pure sur la liste de fichiers déjà ingérée
(extensions + fichiers marqueurs), testée unitairement. Aucun appel réseau.

### 2.4 Contrôles DevOps statiques — ✅ la plus riche, mais en dernier

C'est la proposition la plus proche d'un vrai produit, et ta note est
cruciale : **inspection locale seulement, aucune exécution distante,
aucune écriture GitHub automatique.**

Approche applicable (alignée sur Semgrep) :

- **Inventaire d'abord** : lister les fichiers présents
  (`Dockerfile*`, `docker-compose*`, `.github/workflows/*.yml`,
  `*.tf`, `k8s/*.yaml`) — présence/absence est un fait, pas une opinion.
- **Règles simples et prouvables** (pattern YAML/regex déterministe) :
  - `FROM image` sans tag ou `:latest`
  - pas d'utilisateur `USER` dans le Dockerfile
  - secret en clair dans un workflow/compose
  - pas de limites (`mem_limit`, `cpus`) dans le compose
  - workflow sans étape de test évidente
- **Sortie normalisée** comme les findings Semgrep :
  `{file, line, severity, rule_id, message, evidence}` — réutilise
  exactement le même format que Code Analysis.
- **SLM facultatif** : seulement pour expliquer (« pourquoi c'est un
  risque + comment corriger »), jamais pour décider si la règle passe.
- **« Non applicable » explicite** : pas de Dockerfile ≠ échec si le
  projet est une lib Python pure. La règle doit dire *« non vérifiable /
  non applicable »*, pas inventer un rouge.

> Tes fixtures `test-projects/` sont parfaites pour ça : python/java/js
> ont chacun un `Dockerfile`, un compose et un workflow — donc les règles
> ont de quoi se prouver dans les deux sens (conforme / non conforme).

---

## 3. Tes fixtures `test-projects/` — très bonne idée, 2 réserves

Les 3 mini-projets (python/java/javascript) avec bugs volontaires
(`eval()`, SQL formaté, `multiply` qui additionne…) + Docker/CI tantôt
conformes tantôt non : c'est exactement le terrain de jeu qu'il fallait.
Le README de fixtures le dit honnêtement : le backend ne les sélectionne
pas encore automatiquement (il charge toujours `sample-project`).

**Réserve 1 — les brancher sans casser l'existant.**
Le mode fixture actuel charge un dossier fixe codé en dur côté backend.
Pour tester sur `python/` ou `java/` depuis l'UI sans exposer le disque,
la voie propre est l'**upload zip** (déjà recommandée dans
`FULLY-FUNCTIONAL.md` §3) : l'utilisateur uploade le dossier du fixture,
le backend l'ingère comme n'importe quel projet local. En attendant,
ces fixtures restent des démos manuelles (copie dans `sample-project/`
ou via le champ URL GitHub sur un fork).

**Réserve 2 — Java/JS ne sont pas exécutés par la sandbox actuelle.**
La sandbox ne contient que Python (pytest). `CalculatorTest.java` et
`cart.test.js` ne tourneront pas — Semgrep, lui, les scannera (règles
`js-eval` incluses, règles Java limitées). À annoncer honnêtement dans
le README des fixtures : « analyse statique : oui ; exécution de tests :
Python seulement pour l'instant ».

---

## 4. Approche recommandée (ordre d'implémentation, 2 commits)

### Commit A — « Dashboard honnête » (rapide, forte valeur démo)

1. `pass_rate_percent` dans le rapport Tests + carte **Taux de réussite**
   (remplace le faux `Coverage 0%` quand aucune mesure coverage n'existe).
2. Cartes Dashboard branchées sur `report.semgrep.findings`
   (total / high-critical / fichiers affectés), `N/A` si indisponible.
3. Supprimer les zéros permanents de l'Overview quand la donnée n'existe pas.

**Vérif :** run ciblé sur fixture sale → Dashboard affiche de vrais
chiffres non nuls, traçables dans Analysis/Issues.

### Commit B — « Preuves statiques » (DevOps + technologies)

4. Détection de technologies déterministe (preuves fichiers) →
   badges Overview + champ rapport.
5. Règles DevOps statiques locales (inventaire + 5-6 règles prouvables,
   sortie au format finding, SLM en explication seulement).
6. Tests unitaires sur les 3 fixtures `test-projects/`
   (conforme vs non-conforme prouvés).

**Vérif :** les 3 fixtures donnent des résultats différents et
explicables ligne par ligne, sans aucun appel SLM pour la détection.

---

## 5. Ce que je changerais dans ta vision (en toute honnêteté)

1. **Ne pas remplir les pages mockées avec d'autres mocks « réalistes ».**
   Pour un projet académique, un `N/A` ou un état vide explicite vaut
   mieux qu'un chiffre plausible inventé. Le jury le sentira.
2. **Garder « Demo data » visible** sur Models/Evaluation/CI/CD tant
   qu'ils ne sont pas branchés — c'est ce qui rend le reste crédible.
3. **Ne pas promettre la couverture** tant que `coverage.py` n'est pas
   réellement branché (ta proposition pass-rate règle déjà le problème
   de nommage — bien vu).
4. **Un seul sens de circulation :** outil → preuve → (SLM explique) →
   affichage. Jamais l'inverse (SLM décide, outil illustre).

---

## 6. Décision demandée

Si tu valides cet ordre, je commence par le **Commit A**
(pass-rate + cartes Semgrep du Dashboard) — c'est le plus rapide à voir
dans l'UI et il supprime immédiatement les « 0 » permanents que tu as
signalés. Le Commit B (technologies + DevOps statique) suit dans la
foulée.

Sinon, dis-moi quel ordre tu préfères — les 4 propositions sont bonnes,
seul le séquençage change le ressenti en démo.
