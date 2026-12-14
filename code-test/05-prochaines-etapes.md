# 05 — Prochaines étapes, dans l'ordre

Ce plan respecte `docs/roadmap.md` et `docs/decisions.md` : une phase à la fois, petites modifications, commit avant chaque gros morceau, pas de Partie 2 avant la Phase 13.

---

## Étape 0 — Sécuriser le travail existant (à faire maintenant)

### 0.1 Retirer le token SonarQube du suivi Git

```bash
git rm --cached backend/mcp/sonarqube/.env
# révoquer et régénérer le token SonarQube
```

Vérifier :

```bash
git ls-files | grep -E 'sonarqube/\.env|audit\.log'
# ne doit plus rien afficher
```

### 0.2 Ignorer le journal d'audit

```bash
git rm --cached backend/security/audit/audit.log
printf '\n# Local audit trail\nbackend/security/audit/audit.log\n' >> .gitignore
```

### 0.3 Commiter les Phases 5 et 6

```bash
git add -A
git status
git commit -m "feat: mcp client, sandbox and test generation workflow"
```

> Avant de commiter, relire `git diff --cached` pour vérifier qu'aucun secret n'est inclus.

### 0.4 Mettre le roadmap en accord avec la réalité

Dans `docs/roadmap.md` :

- Phase 5 : laisser la validation live non cochée tant qu'elle n'est pas faite.
- Phase 6 : ajouter une note « validation réelle à refaire, génération vide avec Qwen ».
- Changelog : une ligne honnête du type `2026-12-14, audit, état réel documenté dans code-test/`.

**Fini quand :** `git status` est propre et `git ls-files` ne contient plus de secret ni de log.

---

## Étape 1 — Corriger les P0/P1 rapides

### 1.1 Bug d'attribution d'agent

**Fichier :** `backend/agents/runtime.py`

Remplacer :

```python
def _default_agent_name(name: str | None) -> str:
    if name == "load_fixture_files":
        return "code_analysis"
    return "default"
```

par :

```python
def _default_agent_name(name: str | None) -> str:
    return name or "default"
```

**Test :** ajouter dans `backend/tests/test_security.py` un test qui vérifie que `call_llm(..., agent="code_analysis")` produit un événement avec `agent="code_analysis"`.

**Fini quand :** `pytest backend/tests/test_security.py -q` passe et l'audit montre le bon agent.

### 1.2 Publier Redis pour le backend hôte

**Fichier :** `docker-compose.yml`

```yaml
redis:
  ports:
    - "127.0.0.1:6379:6379"
```

**Fichier :** `README.md`

Documenter deux modes :

- **API seule** : `docker compose up -d --build` avec `OLLAMA_BASE_URL=http://host.docker.internal:11434`.
- **MCP** : `docker compose up -d postgres redis`, backend sur l'hôte avec `DATABASE_URL=...localhost...` et `REDIS_URL=redis://localhost:6379/0`.

**Fini quand :**

```bash
docker compose up -d postgres redis
DATABASE_URL=postgresql+asyncpg://assistant:<password>@localhost:5432/assistant \
REDIS_URL=redis://localhost:6379/0 \
.venv/bin/uvicorn backend.app.main:app --port 8010
curl http://127.0.0.1:8010/health
```

fonctionne.

### 1.3 API d'approbation

**Fichiers à créer hors `code-test/` :**

| Fichier | Rôle |
|---|---|
| `backend/app/models/approval.py` | modèle SQLAlchemy `Approval` |
| `backend/app/services/approvals.py` | create/list/resolve |
| `backend/app/schemas/approvals.py` | réponses Pydantic |
| `backend/app/routers/approvals.py` | `GET /approvals`, `POST /approvals/{id}/approve`, `POST /approvals/{id}/reject` |
| `backend/tests/test_approvals.py` | succès, auth, mauvais propriétaire, ID inconnu |

**Fichiers à modifier :**

- `backend/app/models/__init__.py` : exporter `Approval`.
- `backend/app/main.py` : inclure `approvals.router`.
- `backend/security/approval.py` : soit brancher le store sur la base, soit garder le store mais l'alimenter depuis le service.
- `backend/security/policies.yaml` : vérifier les outils `requires_approval`.
- `docs/architecture.md` : statut de la couche sécurité.

**Décision à prendre :** LangGraph `interrupt` ou table `pending_approvals`. Le plus simple pour l'instant : table `approvals` + reprise manuelle en Phase 8.

**Fini quand :**

```bash
pytest backend/tests/test_approvals.py -q
```

passe, et un `call_tool("github.push", agent="devops")` crée une ligne visible via `GET /approvals`.

### 1.4 Audit en base

**Fichiers à modifier :**

- `backend/security/audit/__init__.py` : écrire dans `audit_logs` (session SQLAlchemy) en plus ou à la place du fichier.
- `backend/app/routers/audit.py` (à créer) : `GET /audit`.
- `backend/app/main.py` : inclure le router.
- `backend/app/models/audit_log.py` : déjà présent.
- `backend/tests/test_security.py` : vérifier une ligne réelle en base.

**Attention :** `call_llm()` et `call_tool()` sont synchrones côté signature mais exécutés dans un contexte async. Si l'écriture DB devient async, il faudra soit rendre les helpers async, soit utiliser une session/écriture dédiée. Le plus simple : garder le fichier JSONL pour le runtime et ajouter un service qui persiste les événements importants depuis `execute_run`, ou utiliser `asyncio.to_thread` avec une session sync.

**Fini quand :** `GET /audit` retourne les événements d'un run, avec `args_redacted`.

### 1.5 Config sandbox

**Fichiers à modifier :**

- `backend/security/sandbox/__init__.py` : lire `SANDBOX_IMAGE`, `SANDBOX_MEM_MB`, `SANDBOX_TIMEOUT_S` depuis `Settings` (ou paramètres).
- `.env.example` : aligner le nom de l'image avec `Makefile` (`efficient-slm-sandbox:local` ou changer le Makefile).
- `Makefile` : cible `sandbox-image` cohérente.
- `backend/tests/test_sandbox.py` : tester les valeurs lues.

**Fini quand :** changer `SANDBOX_IMAGE` dans `.env` change réellement l'image utilisée.

---

## Étape 2 — Valider la Phase 5 en live

### 2.1 Préparer SonarQube

```bash
docker start sonarqube-db sonarqube
# attendre que SonarQube soit healthy sur http://localhost:9000
```

Créer ou récupérer un token read-only, puis renseigner `.env` :

```text
GITHUB_TOKEN=...
GITHUB_OWNER=...
GITHUB_REPO=...
SONARQUBE_URL=http://localhost:9000
SONARQUBE_TOKEN=...
SONARQUBE_PROJECT_KEY=...
```

### 2.2 Lancer les tests live

```bash
RUN_MCP_INTEGRATION=1 .venv/bin/python -m pytest \
  backend/mcp/github/test_github.py \
  backend/mcp/sonarqube/test_sonarqube.py -m integration -q
```

### 2.3 Lancer un vrai run

Démarrer le backend sur l'hôte, créer un projet avec `repo_url=https://github.com/<owner>/<repo>`, lancer un run.

**Fini quand :**

- le rapport contient `source: "github"` ;
- `github` contient l'arborescence et les fichiers ;
- `sonarqube` contient le quality gate / les issues ;
- `audit.log` (ou `GET /audit`) contient les appels MCP ;
- le run est `completed`.

---

## Étape 3 — Fiabiliser la Phase 6

### 3.1 Utiliser le JSON structuré

**Fichiers :**

- `backend/agents/test_generation/prompts.py` : ajouter un exemple few-shot court.
- `backend/agents/test_generation/nodes.py` : utiliser `generate_json()` ou `format=schema_json`.
- `backend/agents/test_generation/schemas.py` : ajouter `TestGenerationPayload` avec `generated_tests: dict[str, str]`.
- `backend/agents/code_analysis/nodes.py` : même approche pour `CodeAnalysisResult`.

### 3.2 Normaliser avant validation

- retirer les fences Markdown ;
- accepter `line: 0` en le ramenant à 1 ;
- normaliser `severity` (`info` → `low`, `warning` → `medium`, `error` → `high`) ;
- accepter les clés alternatives (`tests`, `files`).

### 3.3 Fallback démontrable

Si le modèle ne produit toujours rien :

- générer un test trivial qui importe le module cible ;
- l'exécuter dans la sandbox ;
- renvoyer `passed=1` ou `failed=1`.

Cela prouve la chaîne « génération → exécution → résultat », même avec un petit modèle.

### 3.4 Ajouter un `main.py`

**Fichier à créer :** `backend/agents/test_generation/main.py`, sur le modèle de `backend/agents/code_analysis/main.py`.

**Fini quand :**

```bash
.venv/bin/python -m backend.agents.test_generation.main
```

affiche un `TestRunResult` avec au moins un fichier de test généré et un résultat pytest exploitable.

---

## Étape 4 — Phase 7 : Debug, Review, DevOps

### 4.1 Renommer les dossiers vides

```text
backend/agents/code_review/  → backend/agents/review/
backend/agents/debugging/    → backend/agents/debug/
```

### 4.2 Créer les trois agents

**Fichiers à créer :**

```text
backend/agents/review/{prompts,schemas,nodes,graph}.py
backend/agents/debug/{prompts,schemas,nodes,graph}.py
backend/agents/devops/{prompts,schemas,nodes,graph}.py
backend/tests/test_review.py
backend/tests/test_debug.py
backend/tests/test_devops.py
```

**Fichiers à modifier :**

- `backend/agents/state.py` : ajouter `review`, `fixes`, `devops`.
- `backend/security/policies.yaml` : allow-lists `review`, `debug`, `devops`.
- `docs/architecture.md` : statut des agents.

**Règles par agent :**

| Agent | Entrée | Sortie | Outils |
|---|---|---|---|
| Review | fichiers/diff + analyse + issues Sonar | `ReviewResult` | GitHub read, Sonar read |
| Debug | tests échoués + code | `list[FixSuggestion]` | sandbox |
| DevOps | repo + résultats | `DevOpsResult` | GitHub read ; écriture = approval |

**Fini quand :** chaque agent tourne seul sur le fixture, retourne son type, et le DevOps propose une action GitHub qui apparaît dans `GET /approvals` sans être exécutée.

---

## Étape 5 — Phase 7b : Documentation

**Fichiers à créer :**

```text
backend/agents/documentation/{prompts,schemas,nodes,graph}.py
backend/tests/test_documentation.py
```

**Fichiers à modifier :**

- `backend/agents/state.py` : `documentation`.
- `backend/security/policies.yaml` : `documentation`.
- `docs/architecture.md`.

**Fini quand :** l'agent tourne seul et retourne un `DocumentationResult` typé.

---

## Étape 6 — Phase 8 : orchestrateur et rapport final

**Fichiers à créer :**

```text
backend/agents/orchestrator/{graph,nodes}.py
backend/agents/report/{schemas,nodes,graph}.py
backend/app/routers/reports.py
backend/app/services/reports.py
backend/tests/test_orchestrator.py
```

**Fichiers à modifier :**

- `backend/app/services/runs.py` : remplacer `code_analysis.build_graph()` par l'orchestrateur.
- `backend/app/main.py` : router report.
- `backend/agents/state.py` : champs manquants.
- `backend/app/routers/runs.py` : `GET /runs/{id}/report`, `GET /runs/{id}/trace`, `POST /runs/{id}/cancel`.

**Pipeline cible :**

```text
ingest_repo → code_analysis → review → test_generation → run_tests
  → (si échecs) debug [max 2] → quality_assessment → devops
  → documentation → report → END
```

**Fini quand :** un seul `POST /runs` exécute tout le pipeline et `GET /runs/{id}/report` retourne un `FinalReport` complet, même si le contenu est faible.

---

## Étape 7 — Phase 9 : frontend React

**Fichiers à créer :**

```text
frontend/package.json
frontend/tsconfig.json
frontend/vite.config.ts
frontend/index.html
frontend/src/main.tsx
frontend/src/App.tsx
frontend/src/api/client.ts
frontend/src/pages/{Login,Projects,NewRun,RunDetail,Report,Approvals,Audit}.tsx
frontend/Dockerfile
```

**Fichiers à modifier :**

- `docker-compose.yml` : service `frontend`.
- `README.md` : instructions frontend.
- `docs/architecture.md` : statut frontend.

**Fini quand :** depuis le navigateur, tu peux te connecter, lancer un run, voir la progression, approuver une action et lire le rapport.

---

## Étape 8 — Phase 10 : CI/CD

**Fichiers à créer :**

```text
.github/workflows/ci.yml
.github/workflows/ai-review.yml
backend/app/routers/webhooks.py
backend/app/services/webhooks.py
backend/tests/test_webhooks.py
```

**Fichiers à modifier :**

- `backend/app/main.py` : router webhook.
- `README.md` : secrets et scopes minimum.
- `docs/decisions.md` : répondre à Q-005 (ce dépôt seul ou template).

**Fini quand :** une PR sur un dépôt de test déclenche un run et poste un résumé, avec signature HMAC vérifiée.

---

## Étape 9 — Phase 11 : LLMOps

**Fichiers à modifier :**

- `backend/app/services/runs.py` : remplir `AgentStep.model`, `prompt_version`, tokens, latence.
- `backend/app/routers/runs.py` : `GET /runs/{id}/trace`.
- `backend/app/routers/metrics.py` (à créer) : tokens/run, latence/agent, échecs/agent.
- `backend/tests/test_runs.py` : vérifier les métadonnées.

**Fini quand :** pour un run, tu vois le modèle, la version de prompt, les tokens et la latence de chaque étape.

---

## Étape 10 — Phase 12 : hardening sécurité

**Fichiers à créer :**

```text
backend/tests/security/test_prompt_injection.py
backend/tests/security/test_secret_leaks.py
backend/tests/security/test_dangerous_commands.py
backend/tests/security/test_excessive_permissions.py
backend/tests/security/test_sandbox_escape.py
docs/security.md
```

**Fichiers à modifier :**

- `backend/security/guardrails/` : réduire les faux positifs.
- `backend/security/secrets.py` : compléter les motifs.
- `.github/workflows/ci.yml` : `pip-audit`, `npm audit`.

**Fini quand :** `make test` inclut une suite sécurité qui passe, et `docs/security.md` couvre les 8 menaces du cahier des charges.

---

## Étape 11 — Phase 13 : livraison

- Finaliser `README.md` (architecture, setup, walkthrough, limites, sécurité).
- Vérifier `make up` sur un clone propre.
- Écrire un script de démo sur le fixture + un vrai dépôt.
- Nettoyer le code mort et les dépendances inutiles.
- Taguer `v0.1-workflow-complete`.

**Fini quand :** un tiers clone le dépôt, suit le README et reproduit un run complet sans aide.

---

## Récapitulatif des fichiers à créer hors `code-test/`

| Priorité | Fichier | Étape |
|---|---|---|
| P0 | `.gitignore` (modifier) | 0 |
| P0 | `docker-compose.yml` (modifier) | 1.2 |
| P1 | `backend/app/models/approval.py` | 1.3 |
| P1 | `backend/app/schemas/approvals.py` | 1.3 |
| P1 | `backend/app/services/approvals.py` | 1.3 |
| P1 | `backend/app/routers/approvals.py` | 1.3 |
| P1 | `backend/tests/test_approvals.py` | 1.3 |
| P1 | `backend/app/routers/audit.py` | 1.4 |
| P1 | `backend/agents/test_generation/main.py` | 3.4 |
| Phase 7 | `backend/agents/review/*` | 4.2 |
| Phase 7 | `backend/agents/debug/*` | 4.2 |
| Phase 7 | `backend/agents/devops/*` | 4.2 |
| Phase 7b | `backend/agents/documentation/*` | 5 |
| Phase 8 | `backend/agents/orchestrator/*` | 6 |
| Phase 8 | `backend/agents/report/*` | 6 |
| Phase 9 | `frontend/*` | 7 |
| Phase 10 | `.github/workflows/*.yml` | 8 |
| Phase 10 | `backend/app/routers/webhooks.py` | 8 |
| Phase 11 | `backend/app/routers/metrics.py` | 9 |
| Phase 12 | `backend/tests/security/*` + `docs/security.md` | 10 |

---

## Ce qu'il ne faut pas faire maintenant

- Ne pas toucher à `research/` ni `evaluation/` (Partie 2).
- Ne pas ajouter de fine-tuning, quantization, benchmarks ou métriques.
- Ne pas ajouter de bibliothèque sans entrée dans `docs/decisions.md`.
- Ne pas cocher une case du roadmap sans une commande qui prouve qu'elle est finie.

---

## Prochaine action proposée

La suite la plus rentable est l'**Étape 1** :

1. retirer le token SonarQube du suivi Git et le révoquer ;
2. corriger `_default_agent_name` ;
3. publier Redis et corriger le README ;
4. ajouter l'API d'approbation minimale ;
5. commiter.

Cela débloque la validation live de la Phase 5 et rend la Phase 4 réellement démontrable.
