# Codex Roadmap — Rendre le projet 100 % réel (database → backend → frontend)

> **Pour qui :** le développeur qui reprend le projet après lecture de
> `docs/bader-codex.md` (état actuel) et `FULLY-FUNCTIONAL.md` (besoins).
> **Principe directeur :** on ne branche **rien** dans le frontend avant que
> la donnée vienne d'une API réelle, et aucune API ne sert des données qui
> ne sont pas en base (ou chez un outil réel : SonarQube, GitHub, Ollama).
> Ordre imposé : **1) Database & schémas → 2) Backend API → 3) Intégration frontend.**
> **Hors périmètre confirmé** : les paramètres et l'évaluation des SLM
> (`frontend/src/data/mock/models.ts`, `mockEvaluations`, champs `model` de
> `agents.ts`, section AI de Settings) — domaine de l'auteur, à ne pas
> modifier sans sa consigne explicite.
> À la fin de chaque phase : tests verts (`pytest`, `ruff`, `tsc`, `build`)
> + un run réel de bout en bout avant de passer à la suivante.

---

## Vue d'ensemble

```
Phase A ─ Database & schémas PostgreSQL
   │        (modèles SQLAlchemy, migrations simples, seeds déterministes)
   ▼
Phase B ─ Backend API
   │        (endpoints scopés propriétaire, alignés sur les types frontend)
   ▼
Phase C ─ Intégration frontend
            (page par page : mock → API réelle, badges Demo supprimés au fur et à mesure)
```

Règle transversale : **jamais de secret en dur, jamais de donnée affichée
comme réelle si elle vient encore du mock** (badge « Demo data » tant que
la page n'est pas branchée).

---

## Phase A — Database & schémas

État actuel (vérifié) : tables `users`, `projects`, `analysis_runs`,
`agent_steps`, `audit_logs`, `approvals` existent déjà. Tout le reste
(issues, pipelines, PRs, modèles, évaluations, notifications, settings)
n'existe qu'en mock frontend. On ajoute seulement ce que les pages
consomment réellement — pas de schéma spéculatif.

### A1. Schéma commun de « finding »

- [ ] Définir le modèle `Finding` (ou JSON structuré persisté) :
  `source` (semgrep|sonarqube|ruff|pytest|ai), `rule_id`, `file`, `line`,
  `severity`, `category`, `message`, `fingerprint` (hash stable
  `source|rule|file|ligne`, pour dédup + suivi nouveau/corrigé),
  `status` (open|in_progress|resolved|ignored), `run_id`, `project_id`.
- [ ] Migration : table `findings` + index `(project_id, fingerprint)`.
- [ ] Intégration : écrire les findings détectés pendant le run
  (aujourd'hui ils vivent uniquement dans le JSON du rapport).

### A2. Tables pour les pages encore mockées

- [ ] `pipelines` (+ `pipeline_stages`) : seulement si on décide de
  persister l'historique CI au lieu de le lire en direct depuis GitHub
  Actions (recommandé : **lecture directe**, pas de table — voir B4).
- [ ] `pull_requests` : idem, lecture directe GitHub recommandée.
- [ ] `notifications` : `id, user_id, type, title, message, project_id,
  severity, read, created_at` — dérivables des runs/approvals, persistance
  seulement si l'utilisateur le valide (décision §3 de `FULLY-FUNCTIONAL.md`).
- [ ] `app_settings` : modèle par défaut, timeouts sandbox — uniquement les
  valeurs non secrètes ; les secrets restent dans `.env`.

### A3. Données issues des outils (pas de nouvelle table)

- [ ] **Métriques de projet** (quality, coverage…) : ne pas inventer de
  colonnes — les calculer depuis SonarQube (`sqale_rating`, `coverage`) et
  les exposer via l'API (B3). « — » quand Sonar est absent.
- [ ] **LLMOps** : agréger depuis `agent_steps` + `audit_logs` existants
  (tokens/latence par run déjà persistés) — aucun nouveau schéma requis.

### A4. Migrations & seeds

- [ ] Choisir un mécanisme simple et reproductible (SQLAlchemy
  `create_all` actuel → documenter le passage Alembic seulement si le
  schéma grandit ; ne pas bloquer le projet dessus).
- [ ] Seeds déterministes pour le dev uniquement (compte de test, projet
  fixture) — jamais en production, jamais de secrets dans le repo.

**Critère de sortie A :** `pytest` vert avec les nouveaux modèles testés
(création, unicité du fingerprint, scoping propriétaire), `alembic`/script
de migration rejouable sur une base vide, aucune régression sur les
91 tests existants.

---

## Phase B — Backend API (alignée sur les besoins frontend)

Principe : chaque endpoint est **scopé au propriétaire** (même pattern que
les routes actuelles), testé, et documenté dans le schéma OpenAPI
(qui régénère les types frontend via `npm run gen:api`).

### B1. Endpoints déjà existants à conserver tels quels

Auth (`/auth/*`), projets (`/projects`), runs (`/runs`, `/{id}`,
`/report`, `/report.md`, `/trace`, `/cancel`, WS), approvals, audit.
Ne rien casser : le frontend hybride actuel s'appuie dessus.

### B2. Findings (nouveau, cœur de la partie « réelle »)

- [ ] `GET /projects/{id}/findings` — liste dédupliquée par fingerprint,
  filtrable (`severity`, `category`, `status`), triée par sévérité.
- [ ] `POST /findings/{id}/status` — changer le statut (open/in_progress/
  resolved/ignored), scopé propriétaire.
- [ ] `POST /findings/{id}/ticket` — créer un ticket GitHub depuis un
  finding : passe par la file d'approbation existante (action
  `github.create_issue` une fois le nom d'outil MCP corrigé — bug ouvert
  `add_issue_comment`, voir `bader-codex.md` §6).
- [ ] Alimentation : `POST` interne pendant les runs (Semgrep/Sonar/ruff/
  pytest → normalisation `source|rule|file|line` → table `findings`),
  voir `docs/slm-vs-outils-analyse.md` §6 étapes 1–4. Le SLM n'explique
  que le top-N priorisé, avec cache par fingerprint.

### B3. Métriques projet & qualité

- [ ] `GET /projects/{id}/quality` — quality gate SonarQube, measures
  (`sqale_rating`, `coverage`, `bugs`, `violations`…), `available=false`
  propre quand Sonar n'est pas configuré.
- [ ] Réutiliser le client MCP SonarQube existant (`get_analysis_data`) —
  ne pas réinventer.

### B4. Endpoints proxy MCP (lecture seule, scopés propriétaire)

- [ ] `GET /projects/{id}/repository` — arbre de fichiers réel
  (`get_repository_tree`, déjà allow-listé).
- [ ] `GET /projects/{id}/pulls` — PRs réelles (`list_pull_requests`,
  `pull_request_read`).
- [ ] `GET /projects/{id}/pipelines` — workflows/runs GitHub Actions
  (`list_workflows`, `actions_list`, `list_workflow_runs`).
  ⚠️ Ces 3 endpoints dépendent du **token GitHub** (`.env`, voir
  `bader-codex.md` §7.3) et du correctif du nom d'outil MCP.

### B5. Divers (petits, déterministes)

- [ ] `GET /models` — lecture seule depuis Ollama (`/api/tags`) :
  noms/tags réellement servis. **Ne pas** y brancher les métriques
  d'évaluation du mock (domaine utilisateur).
- [ ] `GET /llmops/stats` — agrégats tokens/latence depuis
  `agent_steps`/`audit_logs` (remplace les séries `Math.random()` du mock).
- [ ] `GET /notifications` — dérivées runs/approvals (si A2 validé).
- [ ] `GET/PUT /settings` — uniquement les clés validées en A2/A3.

### B6. Ingestion « projet local » réel (décision préalable requise)

- [ ] Selon la décision prise (`FULLY-FUNCTIONAL.md` §3) :
  upload `.zip` (recommandé) → décompression bornée dans un dossier de
  travail par projet → ingestion comme la fixture actuelle ;
  **ou** rester fixture/GitHub uniquement. Ne pas exposer de chemin
  arbitraire du disque serveur sans allow-list explicite.

**Critère de sortie B :** chaque nouvel endpoint a son test
(scoping inclus, cas 401/404), `ruff` vert, OpenAPI régénéré commité,
et un appel `curl` réel par endpoint contre GitHub/SonarQube/Ollama
renvoie des données vraies (pas de mock côté backend).

---

## Phase C — Intégration frontend (page par page)

Ordre = valeur métier décroissante. Pour chaque page : brancher,
supprimer le badge « Demo data », vérifier en réel, committer.

### C1. Pages déjà réelles — ne pas régresser

Login/Register réels ✅, Projects + Connect (local + URL GitHub) ✅,
Agents → AgentRun (WS live, trace, approbations, cancel) ✅,
Dashboard (projets réels) 🟡.

- [ ] Dashboard : brancher les compteurs/métriques sur B3 + findings B2
      (remplacer les valeurs en dur), activité récente dérivée des runs.

### C2. Pages alimentées par les findings (après B2)

- [ ] **Analysis** : findings réels du projet (B2) au lieu du dernier
      rapport seul ; graphiques de complexité depuis les outils.
- [ ] **Issues** : liste B2 filtrable par catégorie/sévérité/statut ;
      changement de statut persisté (B2) ; explication SLM affichée
      comme « piste », preuve outil toujours visible.
- [ ] **Security** : findings `category=security` + quality gate (B3) ;
      secrets/dépendances selon sources réellement configurées.
- [ ] **Repository** : arbre réel (B4) ; visionneuse de fichier en
      lecture seule si l'API le permet proprement.

### C3. Pages proxy GitHub (après B4)

- [ ] **PullRequests** : PRs réelles + statuts CI/tests associés quand
      disponibles ; boutons d'action écriture seulement via approbation.
- [ ] **CI/CD** : workflows et derniers runs Actions réels ; aucune
      persistance locale nécessaire.

### C4. Pages globales

- [ ] **LLMOps** : lignes réelles issues de B5 (step_usage + agrégats) ;
      graphes calculés, plus de `Math.random()`.
- [ ] **Notifications / Topbar / GlobalSearch** : branchées sur B5 ou
      explicitement laissées en démo étiquetée (choix selon A2).
- [ ] **Models** : liste des tags Ollama réels (B5) — **sans toucher**
      aux métriques/params du mock (domaine utilisateur) ; l'écran reste
      « démo » pour les métriques tant qu'aucune évaluation réelle n'existe.

### C5. Pages qui restent mock (assumé, étiqueté)

- [ ] **Evaluation, Infrastructure, Settings (partie AI)** : restent en
      mock jusqu'à décision explicite de l'auteur. Seules les clés
      validées en B5 sont branchées dans Settings.

**Critère de sortie C :** plus aucun écran n'affiche de donnée mock sans
badge ; scénario complet rejoué dans l'UI sur un vrai repo
(création → run → approbation → Analysis/Issues/Tests/Live data) ;
`npm run typecheck && npm run build` verts ; image Docker rebuildée.

---

## Hors périmètre (confirmé, ne pas faire sans consigne)

- Paramètres/évaluation des modèles : `data/mock/models.ts`,
  `mockEvaluations`, `model:` dans `agents.ts`, Settings → AI Configuration.
- Fine-tuning / quantization / choix des modèles par défaut par agent.
- Déclenchement de scans SonarQube (lecture seule sauf décision contraire) ;
  tokens globaux d'analyse (inutiles au scope actuel).
- Phase 10 (CI du repo, workflow PR automatique, webhook signé) et
  Phase 12 (hardening/production) : après la présente roadmap.

## Règles de travail

1. Une phase à la fois, dans l'ordre A → B → C ; ne jamais brancher le
   frontend sur une API qui n'existe pas encore.
2. Chaque endpoint livré avec ses tests (dont scoping propriétaire/404).
3. Régénérer les types après tout changement d'API : `npm run gen:api`.
4. Valider en réel (vrai repo, vrai SonarQube, vrai SLM) avant de marquer
   une page « branchée » — un mock déguisé en réel est pire qu'un mock assumé.
5. Mettre à jour ce fichier (cocher les cases) et `docs/bader-codex.md`
   (§9) à chaque jalon.
