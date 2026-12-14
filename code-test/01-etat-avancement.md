# 01 — État d'avancement réel, phase par phase

Légende : ✅ fait et vérifié · 🟡 partiel / à valider · ❌ non commencé

Référence officielle : `docs/roadmap.md` (qui déclare Phases 0 à 5 terminées et Phase 6 en cours).
Le présent document corrige cet état à partir du code et des exécutions réelles.

---

## Vue d'ensemble

| Phase | Roadmap | État réel | Commentaire court |
|---|---|---|---|
| 0 — Fondations du dépôt | ✅ | ✅ | Docs, Makefile, pyproject, `.env.example`, instructions Copilot. |
| 1 — Backend, DB, Redis, Docker | ✅ | ✅ | API, auth, projets, runs, PostgreSQL, Redis. Redis non exposé à l'hôte. |
| 2 — Client Ollama / SLM | ✅ | ✅ | Qwen et Phi déclarés, client typé, tokens et latence, endpoint dev. |
| 3 — Premier agent Code Analysis | ✅ | ✅ | Graphe complet, exécuté via l'API et en standalone. |
| 4 — Couche sécurité | ✅ | 🟡 | Policy, secrets, guardrails, audit, approval existent ; API d'approbation et audit en base manquent. |
| 5 — Intégration MCP | ✅ (sauf 1 case) | 🟡 | Code et tests avec faux clients ; **aucune validation live** GitHub/SonarQube. |
| 6 — Sandbox + Test Generation | ✅ | 🟡 | Sandbox réelle validée ; l'agent réel a généré **0 test**. Pas branché sur l'API. |
| 7 — Debug / Review / DevOps | ❌ | ❌ | Dossiers vides seulement. |
| 7b — Documentation | ❌ | ❌ | Dossier vide. |
| 8 — Orchestrateur + rapport final | ❌ | ❌ | Absent. `/runs` ne lance que Code Analysis. |
| 9 — Frontend React | ❌ | ❌ | `frontend/README.md` seulement. |
| 10 — CI/CD | ❌ | ❌ | Aucun `.github/workflows/`. |
| 11 — LLMOps | ❌ | 🟡 (socle) | `agent_steps` existe mais ne stocke pas encore modèle/tokens/latence par étape. |
| 12 — Hardening sécurité | ❌ | ❌ | Tests unitaires partiels, pas de `docs/security.md`. |
| 13 — Livraison | ❌ | ❌ | Pas de tag, pas de README final. |
| 14 à 18 — Partie 2 | ❌ | ❌ | Normal : ne pas commencer. |

---

## Phase 0 — Fondations

**État : ✅**

Présent et conforme :

- `docs/project-spec.md`, `docs/architecture.md`, `docs/roadmap.md`, `docs/decisions.md`.
- `.github/copilot-instructions.md` + `.github/instructions/{backend,frontend,security,agents}.instructions.md`.
- `Makefile` (`up`, `down`, `test`, `lint`, `format`, `reset-db`, `sandbox-image`).
- `pyproject.toml` (Ruff, pytest, marqueur `integration`).
- `.gitignore`, `.env.example`.
- `requirements.txt` avec versions épinglées.

**Écarts mineurs :**

- `.github/instructions/agents.instructions.md` parle de `evaluation/benchmarks/sample-project/`, alors que le fixture réel est dans `backend/tests/fixtures/sample-project/`.
- Le dossier `evaluation/benchmarks/sample-project/` n'existe pas / n'est pas utilisé.

---

## Phase 1 — Backend, base de données, Redis, Docker

**État : ✅**

Implémenté :

- `backend/app/main.py` : application FastAPI, CORS, lifespan, routers.
- `backend/app/config.py` : `Settings` Pydantic.
- `backend/app/db.py` : engine async SQLAlchemy, `create_all` au démarrage.
- Modèles : `User`, `Project`, `AnalysisRun`, `AgentStep`, `AuditLog`.
- Routes : `GET /health`, `POST/GET /auth/register|login`, `POST/GET /projects`, `POST/GET /runs`.
- Auth JWT + bcrypt, scoping par propriétaire.
- Redis : statut de run (`run:{id}:status`) et publication d'événements (`run:{id}:events`).
- `docker-compose.yml` : `backend`, `postgres`, `redis`, healthchecks.
- Tests : `test_api.py`, `test_runs.py`.

Vérifié réellement :

```bash
docker compose up -d postgres redis
# backend lancé en local sur le port 8010
curl http://127.0.0.1:8010/health
# {"status":"ok"}
```

Puis : inscription → login → création projet → création run → `completed`.

**Limite importante :**

- Redis n'a **aucun port publié** dans `docker-compose.yml`. Le README conseille pourtant de lancer le backend sur l'hôte avec Compose pour PostgreSQL **et Redis**. En l'état, un backend hôte ne peut pas joindre `redis://redis:6379/0` ni `localhost:6379`. Voir `04-problemes-dettes-risques.md`.
- `.env` local utilise `OLLAMA_BASE_URL=http://localhost:11434`. C'est correct pour un backend hôte, mais faux pour le backend dans Docker (il faut `host.docker.internal`).

---

## Phase 2 — Client Ollama et serving SLM

**État : ✅**

Implémenté :

- `models/serving/client.py` : `generate()` async, timeout, retry unique, erreurs typées.
- `models/serving/schemas.py` : `LLMResponse` avec `text`, `model`, `prompt_tokens`, `completion_tokens`, `latency_ms`.
- `generate_json()` : demande un JSON conforme à un schéma Pydantic, retry une fois.
- `models/serving/model_config.py` : `qwen2.5-coder:7b`, `phi4-mini:latest`.
- Endpoint dev `POST /llm/test`, désactivé hors `APP_ENV=development`.
- Tests unitaires + test d'intégration Ollama marqué `integration`.

Vérifié réellement :

```bash
.venv/bin/python - <<'PY'
import asyncio
from models.serving.client import generate
print(asyncio.run(generate("Reply with exactly: OK")))
PY
```

Résultat observé : modèle `qwen2.5-coder:7b`, 34 tokens de prompt, 2 tokens de sortie, ~26,7 s de latence, texte `OK`.

**Limite :**

- La latence observée est élevée (chargement du modèle + génération). Ce n'est pas bloquant pour le workflow, mais ce sera à mesurer en Partie 2.
- Le client est le **seul** point d'accès à Ollama, ce qui est conforme à la décision D-002.

---

## Phase 3 — Premier agent de bout en bout : Code Analysis

**État : ✅**

Implémenté :

- `backend/agents/state.py` : `RunState` partagé.
- `backend/agents/code_analysis/` : `prompts.py`, `schemas.py`, `nodes.py`, `graph.py`, `main.py`.
- Nœuds : `ingest_repo` → `analyze` → `parse_result` → `finish`.
- `ingest_repo` : GitHub MCP si URL + token, sinon fixture locale via `load_fixture_files`.
- `analyze` : prompt avec contenu délimité comme non fiable, un retry si JSON invalide.
- `parse_result` : validation Pydantic, résultat vide sûr si échec.
- `finish` : rapport JSON avec analyse, métriques, source, tokens, latence, version de prompt.
- Route `POST /runs` : crée le run, lance le graphe en tâche de fond.
- Persistance `AnalysisRun` + `AgentStep` + statut Redis.
- Tests : happy path, JSON invalide, retry, échec outil, ingestion GitHub simulée, validation d'URL.

Vérifié réellement :

- En standalone :

```bash
.venv/bin/python -m backend.agents.code_analysis.main
```

- Via l'API : run `completed`, rapport JSON stocké, 4 `agent_steps` visibles en base.

**Limite de qualité (acceptable à ce stade) :**

Sur le fixture local, Qwen a renvoyé du JSON entouré d'un bloc Markdown. L'analyse a fini avec `findings: []` et une erreur non fatale :

```json
{
  "errors": [
    {
      "step": "parse_result",
      "message": "Model output could not be parsed as a code-analysis result."
    }
  ]
}
```

Le workflow est robuste (il ne plante pas), mais le résultat n'est pas démontrable. Voir piste de correction dans `05-prochaines-etapes.md`.

---

## Phase 4 — Couche sécurité

**État : 🟡 partiel**

Implémenté :

- `backend/security/policy.py` + `policies.yaml` : allow-list par agent, deny by default, `requires_approval`.
- `backend/security/secrets.py` : détection et redaction de clés GitHub, OpenAI, AWS, clés privées, motifs `.env`, mots de passe.
- `backend/security/guardrails/` : wrapping du contenu non fiable, détection de signaux d'injection, blocage de commandes dangereuses, validation JSON.
- `backend/security/audit/` : journal append-only en JSONL (`audit.log`).
- `backend/security/approval.py` : store en mémoire, `ApprovalRequiredError`.
- `backend/agents/runtime.py` : `call_llm()` et `call_tool()` appliquent policy → redaction → guardrail → exécution → output guard → audit.
- Tests : refus d'outil non autorisé, redaction avant Ollama, approbation requise pour outils d'écriture, audit, guardrails.

**Ce qui manque par rapport au roadmap :**

1. **Aucune API d'approbation** : le roadmap coche `GET /approvals`, `POST /approvals/{id}/approve|reject`, mais aucun router n'existe et `backend/app/main.py` ne les enregistre pas. Le store est en mémoire, donc perdu au redémarrage.
2. **Audit non persistant en base** : le modèle `AuditLog` existe dans `backend/app/models/audit_log.py`, mais la table n'est jamais alimentée. L'audit va dans un fichier JSONL.
3. **`audit.log` est suivi par Git** et contient des extraits de prompts et de réponses. Ce n'est pas un secret au sens strict (redaction appliquée), mais ce n'est pas propre.
4. **Bug d'attribution d'agent** : `_default_agent_name()` dans `runtime.py` renvoie `"default"` pour tout agent autre que `"load_fixture_files"`. Résultat : les appels LLM de Code Analysis sont audités avec `agent="default"` au lieu de `"code_analysis"`. La policy de modèle reste permissive, donc pas de blocage, mais l'audit et l'attribution sont faux.
5. Le roadmap dit « audit row exists for every call » : les tests simulent un `FakeAuditLogger`, ils ne vérifient pas une ligne réelle en base.

**Verdict :** la sécurité est réelle et utile, mais pas encore « démontrable » au niveau attendu par la Phase 4.

---

## Phase 5 — Intégration MCP GitHub + SonarQube

**État : 🟡 code fait, validation live absente**

Implémenté :

- `backend/mcp/client.py` : manager partagé, découverte des outils, `invoke()`, client runtime qui repasse par `call_tool()`.
- `backend/mcp/github/` : client stdio Docker, configuration, analyseur read-only.
- `backend/mcp/sonarqube/` : client stdio Docker, lecture des analyses existantes (quality gate, issues, hotspots, mesures, duplications), pagination.
- Toolsets GitHub limités à `context,repos,issues,pull_requests`, `GITHUB_READ_ONLY=1`.
- Allow-lists dans `policies.yaml`.
- Tests unitaires avec faux clients MCP et tests d'intégration marqués `integration`.

**Ce qui n'est pas validé :**

- Aucun `GITHUB_TOKEN` dans `.env` → impossible de tester GitHub en live.
- Aucun `SONARQUBE_TOKEN` / `SONARQUBE_PROJECT_KEY` → impossible de tester SonarQube.
- Les conteneurs SonarQube sont arrêtés (`docker ps -a` montre `sonarqube` et `sonarqube-db` en `Exited`).
- La première case du roadmap (« valider le conteneur SonarQube MCP ») est toujours décochée.
- Donc l'étape « Done when » de la Phase 5 n'est **pas** atteinte : aucun run réel avec un vrai dépôt GitHub + issues SonarQube.

---

## Phase 6 — Sandbox Docker + agent Test Generation

**État : 🟡 plomberie validée, génération réelle non démontrée**

Implémenté :

- `backend/security/sandbox/__init__.py` : copie temporaire, conteneur Docker, réseau désactivé, rootfs read-only, tmpfs `/work`, utilisateur non-root, limites CPU/mémoire/pids, timeout, nettoyage.
- `devops/sandbox/Dockerfile` : Python 3.11 + pytest + coverage, utilisateur 10001.
- `backend/agents/test_generation/` : `select_targets` → `generate_tests` → `write_tests` → `run_tests` → `collect_results`.
- `TestRunResult` typé.
- Exécution uniquement via `call_tool("sandbox.run_tests", ...)`.
- Tests unitaires avec LLM et sandbox simulés.

**Vérifié réellement :**

- Sandbox directe : un test pytest normal passe, un test qui tente une connexion réseau échoue avec `OSError: [Errno 101] Network is unreachable`. Isolation réseau confirmée.
- Graphe Test Generation réel avec Qwen + sandbox : le graphe termine, la sandbox exécute pytest (`no tests ran`), mais **aucun fichier de test n'a été généré**. Le modèle a probablement répondu dans un format non exploitable, même après le retry.
- Durée observée de l'appel LLM : ~237 s. C'est très lent pour un seul appel.

**Ce qui manque :**

- L'agent n'est **pas branché sur `/runs`**. Aujourd'hui, un run API n'exécute que Code Analysis.
- Pas de `main.py` standalone pour Test Generation (contrairement à Code Analysis).
- Le test d'isolation réseau n'est pas dans la suite pytest : `test_sandbox.py` utilise un faux client Docker. La preuve d'isolation est donc manuelle.
- Les variables `SANDBOX_IMAGE`, `SANDBOX_TIMEOUT_S`, `SANDBOX_MEM_MB` ne sont pas utilisées par le code : l'image est codée en dur (`efficient-slm-sandbox:local`) et les limites aussi.

---

## Phase 7 — Debug, Review, DevOps

**État : ❌ non commencé**

- Dossiers existants mais vides : `backend/agents/code_review/`, `backend/agents/debugging/`, `backend/agents/devops/`, `backend/agents/documentation/` (seulement `__init__.py`).
- Incohérence de nommage à corriger : le roadmap/architecture prévoient `review/` et `debug/`, pas `code_review/` et `debugging/`.
- Aucun schéma, prompt, graphe ni test.
- `policies.yaml` contient déjà une entrée `devops` avec outils GitHub en écriture marqués `requires_approval`, mais aucun agent ne l'utilise.

---

## Phase 7b — Agent Documentation

**État : ❌ non commencé**

- Dossier vide, aucune policy dédiée.

---

## Phase 8 — Orchestrateur et rapport final

**État : ❌ non commencé**

- Aucun `backend/agents/orchestrator/` ni `backend/agents/report/`.
- `POST /runs` exécute directement `code_analysis.build_graph()`.
- Pas de `GET /runs/{id}/report`, `GET /runs/{id}/trace`, `POST /runs/{id}/cancel`.
- Pas de reprise après approbation.
- Les événements Redis existent pour Code Analysis uniquement (`step_started`, etc. simplifiés en `running/completed/failed`).

---

## Phase 9 — Frontend React

**État : ❌ non commencé**

- `frontend/README.md` dit explicitement : « The frontend is not scaffolded yet. »
- Pas de Vite, pas de TypeScript, pas de client API, pas de WebSocket.

---

## Phase 10 — CI/CD

**État : ❌ non commencé**

- `.github/` ne contient que les instructions Copilot.
- Aucun workflow `ci.yml`, `ai-review.yml`, aucun webhook `/webhooks/github`.

---

## Phase 11 — LLMOps

**État : ❌ non commencé, mais socle présent**

- La table `agent_steps` existe avec les colonnes `model`, `prompt_version`, `prompt_tokens`, `completion_tokens`, `latency_ms`.
- Mais `_record_step_event()` ne remplit que `status`, `started_at`, `finished_at`. Les métriques sont dans le rapport final du run, pas dans les étapes.
- Pas de `GET /runs/{id}/trace`, pas de page de métriques.

---

## Phase 12 — Hardening sécurité

**État : ❌ non commencé**

- Quelques tests existent déjà (redaction, policy, guardrails), mais pas la batterie complète demandée : injection dans README/issue/PR, fuite de secrets dans le rapport, commandes dangereuses, permissions excessives, évasion sandbox, scan de dépendances.
- `docs/security.md` n'existe pas.

---

## Phase 13 — Livraison

**État : ❌ non commencé**

- Pas de tag `v0.1-workflow-complete`.
- Le README décrit l'installation et le workflow MCP, mais pas encore de walkthrough complet avec captures, limites, et démo reproductible.

---

## État Git

| Type | Nombre |
|---|---|
| Fichiers modifiés non commités | 31 |
| Fichiers non suivis | 9 |
| Dernier commit | `dde70ac feat: security policy added in backend` |

Fichiers non suivis importants (tout le travail Phase 5/6) :

```text
backend/agents/test_generation/graph.py
backend/agents/test_generation/nodes.py
backend/agents/test_generation/prompts.py
backend/agents/test_generation/schemas.py
backend/mcp/client.py
backend/mcp/test_client.py
backend/tests/test_sandbox.py
backend/tests/test_test_generation.py
devops/sandbox/
```

**Action immédiate recommandée :** commiter ce lot avant toute nouvelle modification.
