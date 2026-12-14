# 02 — Comment tester toi-même chaque partie qui marche

Chaque section suit le même format :

- **Ce que ça prouve** : la valeur ajoutée concrète.
- **Pré-requis**.
- **Commandes**.
- **Résultat attendu**.
- **Où regarder** pour comprendre.

Toutes les commandes partent de la racine du dépôt :

```bash
cd /home/imk/web/efficient-slm-se-assistant
source .venv/bin/activate
```

> Rappel : les tests unitaires ne nécessitent ni Docker, ni Ollama, ni base de données.
> Les tests d'intégration sont exclus par défaut avec `-m "not integration"`.

---

## 0. Setup minimal

### Vérifier le venv et les dépendances

```bash
python --version
pip list | head
```

Si le venv n'existe pas :

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Si `.env` n'existe pas :

```bash
cp .env.example .env
# renseigner JWT_SECRET (>= 32 caractères), POSTGRES_PASSWORD, etc.
```

### Vérifier Ollama

```bash
curl -s http://localhost:11434/api/tags
```

Tu dois voir `qwen2.5-coder:7b` et `phi4-mini:latest`.

---

## 1. Suite de tests backend

**Ce que ça prouve :** le socle est stable et les régressions sont détectées. C'est la vérification la plus rapide et la plus fiable.

**Pré-requis :** aucun service externe.

```bash
pytest -m "not integration" -q
ruff check backend models
```

**Résultat attendu (observé le 2026-12-14) :**

```text
56 passed, 4 deselected
All checks passed!
```

**Où regarder :** `backend/tests/`, `backend/mcp/*/test_*.py`.

**Détail par fichier :**

```bash
pytest backend/tests/test_api.py -q          # health, auth, projets, ownership
pytest backend/tests/test_runs.py -q         # création/lecture de run + steps
pytest backend/tests/test_code_analysis.py -q
pytest backend/tests/test_ollama_client.py -q  # Ollama simulé
pytest backend/tests/test_security.py -q     # policy, redaction, approval
pytest backend/tests/test_sandbox.py -q      # conf Docker simulée
pytest backend/tests/test_test_generation.py -q
```

> Les 4 tests désélectionnés sont les tests live Ollama/GitHub/SonarQube (`@pytest.mark.integration`).

---

## 2. Client Ollama réel

**Ce que ça prouve :** le backend sait parler à un vrai SLM local, avec tokens et latence. C'est la brique de base de toute la Partie 2.

**Pré-requis :** Ollama démarré avec Qwen.

```bash
.venv/bin/python - <<'PY'
import asyncio
from models.serving.client import generate

async def main():
    response = await generate("Reply with exactly: OK")
    print("model      :", response.model)
    print("prompt tok :", response.prompt_tokens)
    print("output tok :", response.completion_tokens)
    print("latency ms :", response.latency_ms)
    print("text       :", repr(response.text))

asyncio.run(main())
PY
```

**Résultat attendu :** `model = qwen2.5-coder:7b`, `text = 'OK'`, tokens > 0, latence en ms.

**Variante Phi :**

```bash
.venv/bin/python - <<'PY'
import asyncio
from models.serving.client import generate
print(asyncio.run(generate("Say hello in one word.", model="phi4-mini:latest")))
PY
```

**Où regarder :** `models/serving/client.py` et `models/serving/schemas.py`.

**Valeur ajoutée :** un point d'entrée unique et typé, qui capture déjà les métriques nécessaires aux benchmarks et à l'optimisation de tokens plus tard.

---

## 3. API complète : health, auth, projets, runs

**Ce que ça prouve :** le socle « plateforme » fonctionne : un utilisateur peut s'inscrire, créer un projet, lancer une analyse et lire un rapport persisté.

### Option A — Tout dans Docker (le plus simple pour tester l'API)

Attention : `.env` contient `OLLAMA_BASE_URL=http://localhost:11434`, ce qui est faux depuis un conteneur. Surcharge-la au lancement :

```bash
OLLAMA_BASE_URL=http://host.docker.internal:11434 docker compose up -d --build
curl -s http://localhost:8000/health
# {"status":"ok"}
```

> `docker compose up -d --build` construit l'image backend avec le code actuel. C'est plus lent la première fois.

### Option B — Backend sur l'hôte

Nécessite PostgreSQL et Redis accessibles depuis l'hôte. **Redis n'est pas exposé par `docker-compose.yml` aujourd'hui** (voir le problème P0 dans `04-problemes-dettes-risques.md`). En attendant un correctif, utilise l'option A, ou publie temporairement le port Redis.

### Parcours API à exécuter

```bash
API=http://localhost:8000
EMAIL="test$(date +%s)@example.com"
PASSWORD="motdepasse-test-123"

# 1) Inscription
curl -s -X POST "$API/auth/register" \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}"
echo

# 2) Login -> token
TOKEN=$(curl -s -X POST "$API/auth/login" \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}" \
  | .venv/bin/python -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')
echo "TOKEN=${TOKEN:0:16}..."

# 3) Créer un projet sans repo_url -> utilisera le fixture local
PROJECT=$(curl -s -X POST "$API/projects" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"name":"Demo fixture","repo_url":null}')
echo "$PROJECT"
PROJECT_ID=$(echo "$PROJECT" | .venv/bin/python -c 'import sys,json; print(json.load(sys.stdin)["id"])')

# 4) Lancer un run
RUN=$(curl -s -X POST "$API/runs" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d "{\"project_id\":\"$PROJECT_ID\"}")
echo "$RUN"
RUN_ID=$(echo "$RUN" | .venv/bin/python -c 'import sys,json; print(json.load(sys.stdin)["id"])')

# 5) Attendre la fin (peut prendre 30 à 90 s avec Qwen)
for i in $(seq 1 30); do
  STATUS=$(curl -s "$API/runs/$RUN_ID" -H "Authorization: Bearer $TOKEN" \
    | .venv/bin/python -c 'import sys,json; print(json.load(sys.stdin)["status"])')
  echo "poll $i: $STATUS"
  [ "$STATUS" = "completed" ] || [ "$STATUS" = "failed" ] && break
  sleep 5
done

# 6) Lire le rapport final
curl -s "$API/runs/$RUN_ID" -H "Authorization: Bearer $TOKEN" \
  | .venv/bin/python -m json.tool
```

**Résultat attendu :**

- `register` → 201 avec `id` + `email`.
- `login` → token JWT.
- `projects` → 201 avec `id`.
- `runs` → 202 avec `status: "pending"`.
- polling → `running` puis `completed`.
- rapport JSON contenant `analysis`, `file_metrics`, `source: "fixture"`, `model`, `prompt_tokens`, `completion_tokens`, `latency_ms`, `prompt_version`.

**Important :** le rapport peut contenir `findings: []` et une erreur `parse_result`. C'est acceptable à ce stade : le workflow ne casse pas.

### Vérifier la persistance en base

```bash
docker compose exec -T postgres psql -U assistant -d assistant -c \
  "select agent, status, started_at is not null as started, finished_at is not null as finished
   from agent_steps order by created_at desc limit 10;"
```

**Résultat attendu :** 4 lignes par run (`code_analysis.ingest_repo`, `.analyze`, `.parse_result`, `.finish`), toutes `completed`.

### Vérifier les événements Redis

Les événements sont publiés sur `run:{id}:events`. Sans client Redis abonné, tu ne les vois pas directement. Tu peux vérifier le statut :

```bash
docker compose exec -T redis redis-cli GET "run:$RUN_ID:status"
# "completed"
```

**Valeur ajoutée :** c'est le vrai squelette de la plateforme : multi-utilisateur, runs persistés, progression, rapport. Tout le reste (agents, frontend, CI) vient se brancher dessus.

---

## 4. Agent Code Analysis en standalone

**Ce que ça prouve :** le premier graphe LangGraph fonctionne sans passer par l'API. C'est le test le plus direct pour comprendre l'agent.

**Pré-requis :** Ollama.

```bash
.venv/bin/python -m backend.agents.code_analysis.main
```

**Résultat attendu :** un JSON avec :

```json
{
  "analysis": { "summary": "...", "findings": [], "complexity_notes": [] },
  "file_metrics": { "file_count": 2, "line_count": 12 },
  "source": "fixture",
  "source_fallback_reason": "No GitHub repository URL was provided",
  "model": "qwen2.5-coder:7b",
  "prompt_tokens": 224,
  "completion_tokens": 81,
  "latency_ms": 29607,
  "prompt_version": "code-analysis-v1"
}
```

**Interprétation :**

- `source: "fixture"` est normal sans `repo_url`.
- `findings` peut être vide si le modèle n'a pas produit un JSON valide.
- `errors` contient alors une entrée `parse_result` : c'est le comportement de repli, pas un crash.

**Où regarder :**

- `backend/agents/code_analysis/nodes.py` : les 4 nœuds.
- `backend/agents/code_analysis/prompts.py` : le prompt et sa version.
- `backend/agents/code_analysis/schemas.py` : le contrat de sortie.

**Valeur ajoutée :** c'est la démonstration de bout en bout du pattern que tous les autres agents copieront.

---

## 5. Couche sécurité

**Ce que ça prouve :** les appels ne partent pas n'importe où, les secrets sont filtrés, les outils sont limités, et les actions sensibles demandent une approbation.

### Tests automatisés

```bash
pytest backend/tests/test_security.py -q
```

Couvre :

- refus d'un outil non allow-listé ;
- redaction d'un faux token GitHub avant l'appel modèle ;
- approbation obligatoire pour `github.push`, `github.merge`, etc. ;
- audit des appels MCP ;
- exécution sandbox via policy ;
- wrapping du texte non fiable et blocage de `curl | sh`.

### Vérifier une redaction manuellement

```bash
.venv/bin/python - <<'PY'
from backend.security.secrets import redact_text

fake = "Voici un faux token ghp_1234567890abcdef1234 et un mot de passe password=secret123"
print(redact_text(fake))
PY
```

**Résultat attendu :** les deux valeurs sont remplacées par `[REDACTED]`.

### Vérifier le refus d'un outil

```bash
.venv/bin/python - <<'PY'
import asyncio
from backend.agents.runtime import call_tool

async def main():
    try:
        await call_tool("github.push", {"repo": "demo/repo"}, agent="code_analysis")
    except PermissionError as exc:
        print("REFUSÉ :", exc)

asyncio.run(main())
PY
```

**Résultat attendu :** `REFUSÉ : Tool is not allow-listed: github.push` (ou un message équivalent).

### Vérifier l'approbation

```bash
.venv/bin/python - <<'PY'
import asyncio
from backend.agents.runtime import call_tool
from backend.security.approval import ApprovalRequiredError, approval_store

async def main():
    try:
        await call_tool("github.push", {"repo": "demo/repo"}, agent="devops")
    except ApprovalRequiredError as exc:
        print("APPROBATION REQUISE :", exc)
    print("En attente :", [r.request_id for r in approval_store.list_pending()])

asyncio.run(main())
PY
```

**Résultat attendu :** une demande `approval-...` apparaît en attente.

> Limite actuelle : il n'existe **aucun endpoint HTTP** pour lister/approuver/rejeter ces demandes. Le store est en mémoire et disparaît au redémarrage. Voir `04-problemes-dettes-risques.md`.

**Valeur ajoutée :** c'est une partie notée du projet. Même incomplète, elle est déjà démontrable et testée.

---

## 6. Sandbox Docker

**Ce que ça prouve :** le code généré peut être exécuté sans risque pour l'hôte : pas de réseau, pas d'écriture hors zone temporaire, limites de ressources et timeout.

**Pré-requis :** image sandbox présente.

```bash
docker images | grep efficient-slm-sandbox
# si absente :
make sandbox-image
```

### Test 1 — Isolation réseau

```bash
.venv/bin/python - <<'PY'
from backend.security.sandbox import run_in_sandbox

files = {
    "calc.py": "def add(a, b):\n    return a + b\n",
    "test_calc.py": (
        "from calc import add\n\n"
        "def test_add():\n    assert add(2, 3) == 5\n\n"
        "def test_network():\n"
        "    import socket\n"
        "    socket.create_connection(('1.1.1.1', 53), timeout=2)\n"
    ),
}
result = run_in_sandbox(files, ["python", "-m", "pytest", "-q"], timeout=45)
print({k: result[k] for k in ('exit_code', 'passed', 'timed_out', 'elapsed_ms')})
print(result["stdout"][-800:])
PY
```

**Résultat attendu (observé) :**

```text
{'exit_code': 1, 'passed': False, 'timed_out': False, 'elapsed_ms': 1145}
FAILED test_calc.py::test_network - OSError: [Errno 101] Network is unreachable
1 failed, 1 passed
```

Interprétation : le test métier passe, le test réseau échoue **parce que le réseau est coupé**. C'est exactement le comportement voulu.

### Test 2 — Timeout

```bash
.venv/bin/python - <<'PY'
from backend.security.sandbox import run_in_sandbox

files = {"test_loop.py": "def test_loop():\n    while True:\n        pass\n"}
result = run_in_sandbox(files, ["python", "-m", "pytest", "-q"], timeout=5)
print({k: result[k] for k in ('exit_code', 'passed', 'timed_out', 'elapsed_ms')})
print("stderr:", result["stderr"])
PY
```

**Résultat attendu :** `exit_code: 124`, `timed_out: True`, `passed: False`, durée proche de 5 s, `stderr` contient `Sandbox execution timed out`.

**Où regarder :** `backend/security/sandbox/__init__.py` (paramètres Docker) et `devops/sandbox/Dockerfile`.

**Valeur ajoutée :** c'est la garantie de sécurité la plus concrète du projet. Elle protège l'hôte contre du code généré arbitraire.

---

## 7. Agent Test Generation

**Ce que ça prouve :** le graphe sait sélectionner des cibles, demander des tests au modèle, puis exécuter pytest dans la sandbox et résumer les résultats.

### Version rapide et déterministe (LLM et sandbox simulés)

```bash
pytest backend/tests/test_test_generation.py -q
```

**Résultat attendu :** 3 tests passent.

### Version réelle avec Qwen et Docker

**Pré-requis :** Ollama + image sandbox.

```bash
PYTHONPATH=. .venv/bin/python - <<'PY'
import asyncio, json
from pathlib import Path
from backend.agents.test_generation.graph import build_graph

async def main():
    root = Path("backend/tests/fixtures/sample-project")
    files = [{"path": p.name, "content": p.read_text()} for p in sorted(root.glob("*.py"))]
    result = await build_graph().ainvoke({
        "run_id": "smoke-test-generation",
        "files": files,
        "errors": [],
    })
    print(json.dumps(result.get("test_results"), indent=2))
    print("cibles :", result.get("test_targets"))
    print("erreurs:", result.get("errors"))

asyncio.run(main())
PY
```

**Résultat observé le 2026-12-14 :**

```json
{
  "test_generation": {
    "generated_test_files": [],
    "passed": 0,
    "failed": 0,
    "failing_test_names": [],
    "stdout": "\nno tests ran in 0.00s\n",
    "stderr": "",
    "coverage_percent": null
  },
  "prompt_version": "test-generation-v1",
  "model": "qwen2.5-coder:7b",
  "prompt_tokens": 165,
  "completion_tokens": 326,
  "latency_ms": 237051
}
```

**Interprétation honnête :**

- La plomberie fonctionne : sélection des cibles, appel LLM, préparation des fichiers, sandbox, collecte.
- La **génération est vide** : le modèle n'a pas renvoyé un JSON exploitable, même après retry. Ce n'est pas un crash, mais ce n'est pas une démo convaincante.
- L'appel a pris ~237 s. C'est long.

**Valeur ajoutée :** la chaîne « génération → exécution isolée → résultat typé » est en place. Il reste à fiabiliser l'extraction JSON et le prompt.

---

## 8. MCP GitHub et SonarQube

**Ce que ça prouve :** les agents peuvent lire un vrai dépôt et de vrais résultats d'analyse statique via MCP, sous contrôle de policy.

### Tests unitaires (sans credentials)

```bash
pytest backend/mcp/github/test_github.py backend/mcp/sonarqube/test_sonarqube.py -m "not integration" -q
```

**Résultat attendu :** tous passent avec des faux clients MCP.

### Tests live (nécessitent des credentials)

```bash
export RUN_MCP_INTEGRATION=1
export GITHUB_TOKEN=...            # token read-only
export GITHUB_OWNER=...
export GITHUB_REPO=...
export SONARQUBE_TOKEN=...         # token read-only
export SONARQUBE_PROJECT_KEY=...

.venv/bin/python -m pytest \
  backend/mcp/github/test_github.py \
  backend/mcp/sonarqube/test_sonarqube.py -m integration
```

**Résultat attendu :**

- sans variables : tests `skipped` avec un message explicite ;
- avec variables et services disponibles : tests `passed`.

### Démo GitHub directe

```bash
.venv/bin/python -m backend.mcp.github.analyzer \
  --owner <owner> --repo <repo>
```

**Résultat attendu :** JSON avec métadonnées du dépôt, arborescence, fichiers importants, branches, commits, issues, PR, workflows, alertes sécurité.

### Démo SonarQube directe

```bash
.venv/bin/python -m backend.mcp.sonarqube.analyzer /chemin/vers/projet \
  --project-key mon-projet
```

**Attention :** ce script lance un vrai scan SonarQube et crée le projet si besoin. Ce n'est **pas** ce que fait un run d'analyse normal : `ingest_repo` lit seulement une analyse existante.

**Valeur ajoutée :** c'est ce qui distingue le projet d'un simple chatbot. GitHub + SonarQube donnent au modèle un contexte réel et vérifiable.

**État actuel :** non validé en live sur cette machine (tokens absents, conteneurs SonarQube arrêtés).

---

## 9. Endpoint dev `/llm/test`

**Ce que ça prouve :** on peut tester un modèle via HTTP sans écrire de code.

**Pré-requis :** backend lancé avec `APP_ENV=development`.

```bash
curl -s -X POST http://localhost:8000/llm/test \
  -H 'Content-Type: application/json' \
  -d '{"prompt":"Reply with a short greeting.","model":"qwen2.5-coder:7b"}'
```

**Résultat attendu :** JSON avec `text`, `model`, `prompt_tokens`, `completion_tokens`, `latency_ms`.

**Variante Phi :**

```bash
curl -s -X POST http://localhost:8000/llm/test \
  -H 'Content-Type: application/json' \
  -d '{"prompt":"Reply with a short greeting.","model":"phi4-mini:latest"}'
```

**Valeur ajoutée :** outil de diagnostic rapide pour vérifier la connectivité Ollama et comparer les modèles.

---

## 10. Ce qui n'est pas testable aujourd'hui

| Partie | Raison |
|---|---|
| Frontend React | Pas commencé (`frontend/README.md` seul). |
| Orchestrateur complet | Pas commencé (Phase 8). |
| Rapport final agrégé | Pas commencé. |
| WebSocket de progression | Pas commencé. |
| Approbations via API | Pas de router. |
| CI GitHub Actions | Aucun workflow. |
| Debug / Review / DevOps / Documentation | Pas commencés. |

---

## 11. Matrice de valeur

| Partie | Valeur ajoutée | Maturité |
|---|---|---|
| Tests backend | Filet de sécurité pour toutes les évolutions | ✅ solide |
| Client Ollama | Accès unique et mesuré aux SLM | ✅ solide |
| API + DB + Redis | Squelette multi-utilisateur d'une vraie plateforme | ✅ fonctionnel |
| Code Analysis | Premier agent vertical, démontrable | ✅ fonctionnel, qualité variable |
| Sécurité | Policy, redaction, guardrails, audit | 🟡 utile mais incomplet |
| Sandbox | Exécution de code non fiable sans risque | ✅ validé manuellement |
| MCP | Contexte réel GitHub + SonarQube | 🟡 code prêt, live non validé |
| Test Generation | Génération + exécution de tests | 🟡 plomberie seule |
| Frontend | Interface de pilotage | ❌ |
| Orchestrateur | Pipeline complet | ❌ |
