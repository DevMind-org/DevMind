# 03 — Comment le projet fonctionne sous le capot

Ce document explique le trajet réel d'une requête, ce que fait chaque composant, et où regarder dans le code. Il reflète l'état du dépôt au 2026-12-14, pas seulement l'architecture cible.

---

## 1. Vue d'ensemble

```text
Développeur
    │
    ▼
React + TypeScript            ← PAS ENCORE CONSTRUIT
    │ REST / WebSocket
    ▼
FastAPI (backend/app/)        ← auth, projets, runs, /llm/test
    │
    ├── PostgreSQL            ← users, projects, analysis_runs, agent_steps
    ├── Redis                 ← statut de run + pub/sub d'événements
    │
    ▼
LangGraph (backend/agents/code_analysis/)
    │
    ├── call_llm()  ──► backend/security/ ──► models/serving/ ──► Ollama (hôte)
    └── call_tool() ──► backend/security/ ──┬► MCP GitHub (Docker stdio)
                                             ├► MCP SonarQube (Docker stdio)
                                             └► Sandbox Docker
```

Aujourd'hui, seul le chemin **Code Analysis** est branché sur l'API. Le chemin Test Generation existe mais s'exécute uniquement en standalone ou dans les tests.

---

## 2. Démarrage du backend

Fichier : `backend/app/main.py`

Le `lifespan` fait quatre choses :

1. Charge `Settings` depuis `.env` (`backend/app/config.py`).
2. Refuse de démarrer si `JWT_SECRET` fait moins de 32 caractères.
3. Crée les tables SQLAlchemy avec `create_all` (pas d'Alembic, décision D-003).
4. Crée le client Redis, vérifie `PING`, puis expose `app.state.redis` et `app.state.session_factory`.

Au shutdown : fermeture du manager MCP, du client Redis et de l'engine SQLAlchemy.

> Conséquence : un changement de schéma SQLAlchemy ne s'applique pas automatiquement à une base existante. Il faut `make reset-db` (qui exécute `backend/app/reset_db.py`).

---

## 3. Trajet d'un run, étape par étape

### 3.1 `POST /runs`

Fichier : `backend/app/routers/runs.py`

1. FastAPI valide le body (`AnalysisRunCreate`).
2. `get_current_user` vérifie le JWT et charge l'utilisateur.
3. `run_service.create_run()` vérifie que le projet appartient à l'utilisateur, puis crée une ligne `analysis_runs` avec `status="pending"`.
4. La route récupère le `repo_url` du projet.
5. Elle ajoute une **tâche de fond** : `run_service.execute_run(...)`.
6. Elle écrit `run:{id}:status = "pending"` dans Redis.
7. Elle répond `202` avec l'ID du run.

La requête HTTP ne fait donc pas le travail lourd : elle rend la main tout de suite.

### 3.2 `execute_run()`

Fichier : `backend/app/services/runs.py`

1. Passe le run à `status="running"` en base et dans Redis.
2. Construit l'état initial `RunState` :

```python
{
  "run_id": ...,
  "project_id": ...,
  "repo_url": ...,
  "errors": [],
  "event_callback": on_step_event,
}
```

3. Appelle `build_graph().ainvoke(initial_state)`.
4. En cas de succès : stocke `final_report` dans `analysis_runs.report`, passe à `completed`, écrit `run:{id}:status = "completed"`.
5. En cas d'exception : passe à `failed`, stocke un message d'erreur générique, écrit le statut dans Redis.

Chaque nœud appelle un callback `on_step_event(step, status)`. Ce callback :

- crée ou met à jour une ligne `agent_steps` (`agent = "code_analysis.<step>"`) ;
- publie un message JSON sur `run:{id}:events` dans Redis.

C'est ce qui permettra au futur frontend d'afficher la progression en direct.

### 3.3 `GET /runs/{id}`

Fichier : `backend/app/routers/runs.py` + `backend/app/services/runs.py`

La lecture est elle aussi **scopée au propriétaire** : la requête joint `analysis_runs` et `projects`, puis filtre sur `Project.owner_id = current_user.id`. Un autre utilisateur reçoit `404`, pas `403`, pour ne pas révéler l'existence du run.

---

## 4. Le graphe Code Analysis

Fichier : `backend/agents/code_analysis/graph.py`

```text
START
  │
  ▼
ingest_repo
  │
  ▼
analyze
  │
  ▼
parse_result
  │
  ▼
finish
  │
  ▼
END
```

### 4.1 `ingest_repo`

Fichier : `backend/agents/code_analysis/nodes.py`

Objectif : produire `files` (liste de `{path, content}`) et des métriques.

Deux chemins :

**A. GitHub MCP disponible** (`repo_url` GitHub valide + `GITHUB_TOKEN` configuré) :

1. `RuntimeMCPClient("github", agent="code_analysis", run_id=...)`.
2. `analyze_repository(owner, repo, config, client)` :
   - découvre les outils MCP ;
   - récupère les métadonnées du dépôt ;
   - récupère l'arborescence ;
   - sélectionne au plus 24 fichiers importants (README, lockfiles, Dockerfile, CI, sources) ;
   - lit leur contenu avec une limite de caractères ;
   - récupère branches, commits, issues, PR, diffs, workflows, alertes sécurité.
3. Si `SONARQUBE_TOKEN` est configuré : `get_analysis_data(project_key, ...)` lit le quality gate, les issues, hotspots, mesures et duplications.
4. Convertit les fichiers GitHub en `FileRef`.
5. Calcule les métriques : mesures Sonar si disponibles, sinon `file_count` / `line_count`.

**B. Fallback local** :

- Si l'URL est absente ou invalide, ou si GitHub n'est pas configuré :
- appelle `call_tool("load_fixture_files", agent="code_analysis")` ;
- le runtime charge `backend/tests/fixtures/sample-project/*.py` ;
- la raison du fallback est conservée dans `source_fallback_reason`.

C'est pour cela qu'un run sans repo GitHub fonctionne quand même.

### 4.2 `analyze`

Fichier : `backend/agents/code_analysis/nodes.py`

1. `build_analysis_prompt(files, file_metrics)`.
2. Chaque contenu de fichier est passé par `wrap_untrusted_content()` :

```text
<<<BEGIN UNTRUSTED FILE CONTENT>>>
...code...
<<<END UNTRUSTED FILE CONTENT>>>
```

3. `call_llm(prompt, system=SYSTEM_PROMPT, agent="code_analysis", run_id=...)`.
4. Si la réponse n'est pas un `CodeAnalysisResult` valide, un **retry unique** est fait avec un message correctif.
5. Le nœud stocke `raw_analysis`, `model`, tokens et latence.

### 4.3 `parse_result`

1. Essaie `CodeAnalysisResult.model_validate_json(raw)`.
2. Si ça échoue, cherche le premier `{` et utilise `JSONDecoder.raw_decode()` pour tolérer du texte ou un bloc Markdown autour du JSON.
3. Si ça échoue encore : résultat vide valide (`summary=""`, `findings=[]`) + une erreur non fatale dans `errors`.
4. Le graphe **ne plante pas**.

C'est la raison pour laquelle tu vois parfois `findings: []` avec une erreur `parse_result`.

### 4.4 `finish`

Construit le rapport final :

```json
{
  "analysis": {...},
  "file_metrics": {...},
  "source": "fixture",
  "source_fallback_reason": "...",
  "github": {...},
  "sonarqube": {...},
  "errors": [...],
  "model": "...",
  "prompt_tokens": 0,
  "completion_tokens": 0,
  "latency_ms": 0,
  "prompt_version": "code-analysis-v1"
}
```

Ce rapport est renvoyé par le graphe puis stocké dans `analysis_runs.report`.

---

## 5. Le graphe Test Generation

Fichier : `backend/agents/test_generation/graph.py`

```text
START
  │
  ▼
select_targets
  │
  ▼
generate_tests
  │
  ▼
write_tests
  │
  ▼
run_tests
  │
  ▼
collect_results
  │
  ▼
END
```

### 5.1 `select_targets`

Prend les 3 premiers fichiers `.py` dont le nom ne commence pas par `test` et ne contient pas `test_`. Résultat : `test_targets`.

### 5.2 `generate_tests`

1. Construit un prompt avec uniquement les fichiers ciblés, chacun délimité comme non fiable.
2. Demande un JSON :

```json
{
  "generated_tests": {
    "test_calculator.py": "...code pytest..."
  }
}
```

3. `_parse_generated_tests()` :
   - essaie `json.loads` ;
   - sinon cherche le premier `{` et fait `raw_decode` ;
   - vérifie que `generated_tests` est un dictionnaire ;
   - refuse les chemins contenant `..` ou ne finissant pas par `.py`.
4. Si le parsing échoue : un retry, puis dictionnaire vide.
5. Stocke `generated_test_files`, modèle, tokens, latence.

### 5.3 `write_tests`

Ne touche **pas** au disque hôte. Construit simplement un dictionnaire en mémoire :

```python
sandbox_files = { chemin_source: contenu_source }
sandbox_files.update(generated_test_files)
```

### 5.4 `run_tests`

Appelle uniquement :

```python
call_tool(
  "sandbox.run_tests",
  {"files": sandbox_files, "command": ["python", "-m", "pytest", "-q"], "timeout": 30},
  agent="test_generation",
)
```

Donc policy + audit s'appliquent.

### 5.5 `collect_results`

Analyse la sortie pytest avec des regex :

- `(\d+) failed` ;
- `(\d+) passed` ;
- `FAILED <nom>` pour les noms de tests échoués.

Produit un `TestRunResult` : fichiers générés, pass/fail, noms des échecs, stdout/stderr tronqués, couverture éventuelle.

**Limite actuelle :** le graphe n'est appelé par aucun router. Il faut le lancer manuellement (voir `02-comment-tester.md`) ou attendre l'orchestrateur de la Phase 8.

---

## 6. La couche de sécurité

Point d'entrée unique : `backend/agents/runtime.py`.

### 6.1 `call_llm()`

```text
1. PolicyEngine.ensure_allowed_model(agent, model)
2. redact_text(prompt) + redact_text(system)
3. sanitize_prompt() : wrapping si injection détectée
4. audit "preflight"
5. models.serving.client.generate(...)
6. redact_text(response.text)
7. validate_dangerous_output(...)
8. audit "completed" ou "failed"
```

### 6.2 `call_tool()`

```text
1. PolicyEngine.allow_tool(agent, name)
   └─ refus + audit "denied" si absent
2. PolicyEngine.require_approval(agent, name)
   └─ création d'une demande + audit + ApprovalRequiredError
3. redact_object(arguments)
4. audit "preflight"
5. dispatch :
   - load_fixture_files  → lecture fixture locale
   - sandbox.run_tests   → Docker sandbox
   - server.tool         → MCP manager
6. redact_object(result)
7. audit "completed" ou "failed"
```

### 6.3 Policy

Fichier : `backend/security/policies.yaml`.

Structure :

```yaml
agents:
  code_analysis:
    tools: [...]
    llm_models: [...]
    requires_approval: []
```

Le moteur fusionne ce YAML avec une policy par défaut codée en dur (`_DEFAULT_POLICIES`). Une liste YAML **ajoute** des outils ; elle ne remplace pas la liste par défaut. C'est important : la policy par défaut de `code_analysis` ne contient que `load_fixture_files`, et le YAML ajoute les outils MCP.

Règle : deny by default. Un outil absent de la liste est refusé.

### 6.4 Secrets

Fichier : `backend/security/secrets.py`.

Motifs détectés :

- `ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_`, `github_pat_` ;
- `sk-...`, `xox[baprs]-...` ;
- clés AWS `AKIA...` / `ASIA...` ;
- clés privées PEM ;
- lignes `MAJUSCULES=valeur` (style `.env`) ;
- `password: ...` / `password=...`.

La redaction est appliquée :

- au prompt et au system avant l'appel modèle ;
- aux arguments d'outil ;
- aux résultats d'outil ;
- aux logs d'audit.

### 6.5 Guardrails

Fichier : `backend/security/guardrails/__init__.py`.

Entrée :

- détecte des phrases d'injection (`ignore previous instructions`, `system prompt`, `you are now`, etc.) ;
- entoure le contenu de délimiteurs non fiables.

Sortie :

- bloque `rm -rf`, `curl | sh`, `chmod 777`, `sudo rm`, `base64 -d`, `wget | sh`, etc. ;
- lève `ValueError` si un motif est trouvé.

### 6.6 Audit

Fichier : `backend/security/audit/__init__.py`.

Écrit une ligne JSON par événement dans `backend/security/audit/audit.log` :

```json
{"timestamp":"...","run_id":"...","agent":"...","action":"tool_call","decision":"allowed","status":"completed","args":{...},"result":{...}}
```

Les valeurs sensibles sont redactées avant écriture.

**Limite :** le modèle `AuditLog` existe en base mais n'est pas utilisé. Le fichier est local au processus et grossit sans rotation.

---

## 7. La sandbox Docker

Fichier : `backend/security/sandbox/__init__.py`.

Déroulement de `run_in_sandbox(files, command, timeout)` :

1. Valide `files`, `command`, `timeout`.
2. Crée un répertoire temporaire sur l'hôte.
3. Écrit chaque fichier sous `temp/src/`, en vérifiant que le chemin résolu reste sous `src/` (protection contre `../`).
4. Démarre un conteneur Docker avec :
   - `network_disabled=True` ;
   - `read_only=True` ;
   - `user="10001:10001"` ;
   - `working_dir="/work"` ;
   - `mem_limit="512m"` ;
   - `nano_cpus=1_000_000_000` (1 CPU) ;
   - `pids_limit=128` ;
   - `tmpfs={"/work": ...}` ;
   - montage du source en lecture seule sur `/src` ;
   - `security_opt=["no-new-privileges"]` ;
   - `cap_drop=["ALL"]`.
5. Le conteneur copie `/src` vers `/work` (tmpfs inscriptible), puis exécute la commande avec `cwd=/work`.
6. `container.wait(timeout=timeout)`.
7. Récupère stdout/stderr, tronque à 20 000 caractères, redacte.
8. En cas de timeout : `exit_code=124`, `timed_out=True`.
9. Nettoie le conteneur et ferme le client Docker.

**Ce que la sandbox ne fait pas encore :**

- elle n'utilise pas les variables `SANDBOX_IMAGE`, `SANDBOX_TIMEOUT_S`, `SANDBOX_MEM_MB` ;
- l'image est codée en dur : `efficient-slm-sandbox:local` ;
- la mémoire est codée en dur à 512 Mo ;
- le timeout est passé par l'agent (30 s), pas lu depuis `.env`.

---

## 8. MCP

### 8.1 Manager

Fichier : `backend/mcp/client.py`.

`MCPClientManager` :

- garde un client par serveur (`github`, `sonarqube`) ;
- met en cache la liste des outils ;
- `list_tools(server)` connecte puis découvre ;
- `invoke(server, tool, args)` vérifie que l'outil a bien été découvert, puis appelle le client.

`RuntimeMCPClient` est un adaptateur : il renvoie chaque appel dans `call_tool("<server>.<tool>", ...)`, donc la policy et l'audit s'appliquent.

### 8.2 GitHub

Fichier : `backend/mcp/github/client.py`.

- Lance `docker run --rm -i` avec l'image `ghcr.io/github/github-mcp-server`.
- Passe `GITHUB_PERSONAL_ACCESS_TOKEN`, `GITHUB_TOOLSETS`, `GITHUB_READ_ONLY=1`.
- Communique via stdio avec le protocole MCP.
- `analyze_repository()` sélectionne les fichiers importants et borne les lectures.

### 8.3 SonarQube

Fichier : `backend/mcp/sonarqube/client.py`.

- Lance `docker run --init --rm -i --network host` avec l'image `sonarsource/sonarqube-mcp:latest`.
- Passe `SONARQUBE_URL` et `SONARQUBE_TOKEN`.
- `get_analysis_data()` lit le quality gate, les mesures, les issues paginées, les hotspots et les duplications.
- Aucun scan n'est lancé par un run d'analyse : il faut une analyse SonarQube existante.

---

## 9. Données et événements

### Tables réellement utilisées

| Table | Utilisation |
|---|---|
| `users` | auth |
| `projects` | projets par utilisateur |
| `analysis_runs` | statut + rapport JSON |
| `agent_steps` | une ligne par nœud, statut + timestamps |
| `audit_logs` | **créée mais jamais alimentée** |

### Tables prévues mais absentes

| Table | État |
|---|---|
| `approvals` | absente ; approbations en mémoire |

### Redis

| Clé / canal | Contenu |
|---|---|
| `run:{id}:status` | `pending`, `running`, `completed`, `failed` |
| `run:{id}:events` | messages `{run_id, step, status}` |

---

## 10. Pourquoi les résultats sont parfois vides

Ce n'est pas un bug de plomberie. C'est la combinaison de trois choix assumés :

1. **Le modèle est petit** (Qwen 7B, Phi 3.8B) et peut produire du JSON imparfait.
2. **Les prompts demandent du JSON** mais ne utilisent pas encore le mode structuré d'Ollama (`format` avec JSON Schema) pour ces agents.
3. **Le parsing est défensif** : en cas d'échec, le workflow renvoie un résultat vide valide au lieu de planter.

Exemple observé : Qwen renvoie un bloc Markdown ` ```json ... ``` `. Le parser sait extraire le JSON s'il est valide, mais si un champ ne respecte pas le schéma (par exemple `line: 0` alors que `line >= 1`), la validation Pydantic échoue et le résultat devient vide.

Pistes de correction (voir `05-prochaines-etapes.md`) :

- utiliser `generate_json()` / le paramètre `format` d'Ollama avec le JSON Schema Pydantic ;
- normaliser les champs avant validation (severity, line) ;
- logger la réponse brute complète (redactée) pour diagnostiquer ;
- ajouter un test avec une vraie réponse Qwen représentative.

---

## 11. Où mettre quoi si tu ajoutes un agent

Pattern imposé par `docs/architecture.md` et `.github/instructions/agents.instructions.md` :

```text
backend/agents/<nom>/
├── prompts.py     # PROMPT_VERSION + templates
├── schemas.py     # entrées/sorties Pydantic
├── nodes.py       # fonctions de nœuds
└── graph.py       # build_graph()
```

Règles :

- jamais d'import direct d'Ollama, Docker, MCP ou du système de fichiers ;
- uniquement `call_llm()` et `call_tool()` ;
- état partagé `RunState` ;
- sortie typée ;
- tests avec LLM simulé : happy path, JSON invalide, échec outil ;
- ajouter les outils dans `backend/security/policies.yaml`.

---

## 12. Résumé mental

Si tu ne retiens qu'une chose :

> **FastAPI crée un run, une tâche de fond exécute un graphe LangGraph, chaque nœud passe par le runtime sécurisé, le résultat typé est stocké en base, et Redis sert à suivre l'avancement.**

Tout le reste (MCP, sandbox, frontend, orchestrateur, CI) est un branchement autour de ce squelette.
