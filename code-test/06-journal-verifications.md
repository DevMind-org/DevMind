# 06 — Journal des vérifications

Date : **2026-12-14**
Machine : Ubuntu, dépôt `/home/imk/web/efficient-slm-se-assistant`
Python : `.venv` local (3.12 dans le venv, projet ciblé 3.11+)
Docker : disponible
Ollama : disponible sur `http://localhost:11434`

Ce journal liste ce qui a été **réellement exécuté** pendant l'audit, avec le résultat observé. Il sert de preuve et de référence pour reproduire.

---

## 1. Tests automatisés

### Commande

```bash
.venv/bin/python -m pytest -m "not integration" -q
```

### Résultat

```text
........................................................                 [100%]
56 passed, 4 deselected, 1 warning in 7.19s
```

### Lint

```bash
.venv/bin/ruff check backend models
```

```text
All checks passed!
```

### Interprétation

- 56 tests passent sans service externe.
- 4 tests sont désélectionnés : ce sont les tests live (`integration`) Ollama / GitHub / SonarQube.
- Aucune erreur de lint.

---

## 2. Inventaire des tests

| Fichier | Nombre de tests | Couverture |
|---|---:|---|
| `backend/tests/test_api.py` | 3 | health, auth, projets, ownership |
| `backend/tests/test_runs.py` | 3 | création/lecture run, steps, auth |
| `backend/tests/test_code_analysis.py` | 6 | graphe, parsing, retry, GitHub simulé |
| `backend/tests/test_ollama_client.py` | 8 | client, retry, JSON, endpoint dev |
| `backend/tests/test_security.py` | 7 | policy, redaction, approval, MCP, sandbox |
| `backend/tests/test_sandbox.py` | 2 | paramètres Docker simulés |
| `backend/tests/test_test_generation.py` | 3 | graphe test generation simulé |
| `backend/mcp/github/test_github.py` | 4 + 1 integration | client et analyseur GitHub |
| `backend/mcp/sonarqube/test_sonarqube.py` | 8 + 1 integration | client, pagination, workflow Sonar |

---

## 3. Ollama réel

### Commande

```bash
.venv/bin/python - <<'PY'
import asyncio
from models.serving.client import generate

async def main():
    r = await generate("Reply with exactly: OK", model="qwen2.5-coder:7b")
    print(r.model, r.prompt_tokens, r.completion_tokens, r.latency_ms, repr(r.text))

asyncio.run(main())
PY
```

### Résultat

```text
qwen2.5-coder:7b 34 2 26716 'OK'
```

### Interprétation

- Le client fonctionne.
- Les tokens et la latence sont bien remontés.
- La latence inclut probablement le chargement du modèle ; elle n'est pas représentative d'un appel à chaud.

---

## 4. Sandbox Docker : isolation réseau

### Commande

```bash
.venv/bin/python - <<'PY'
from backend.security.sandbox import run_in_sandbox

files = {
    "calc.py": "def add(a, b):\n    return a + b\n",
    "test_calc.py": (
        "from calc import add\n\n"
        "def test_add():\n    assert add(2, 3) == 5\n\n"
        "def test_net():\n"
        "    import socket\n"
        "    socket.create_connection(('1.1.1.1', 53), timeout=2)\n"
    ),
}
r = run_in_sandbox(files, ["python", "-m", "pytest", "-q"], timeout=45)
print({k: r[k] for k in ('exit_code', 'passed', 'timed_out', 'elapsed_ms')})
print(r['stdout'][-800:])
PY
```

### Résultat

```text
{'exit_code': 1, 'passed': False, 'timed_out': False, 'elapsed_ms': 1145}
...
FAILED test_calc.py::test_net - OSError: [Errno 101] Network is unreachable
1 failed, 1 passed in 0.07s
```

### Interprétation

- Le test métier passe.
- Le test réseau échoue **parce que le réseau est coupé**.
- L'isolation réseau de la sandbox est donc réelle, pas seulement déclarative.

---

## 5. Agent Code Analysis en standalone

### Commande

```bash
timeout 280 .venv/bin/python -m backend.agents.code_analysis.main
```

### Résultat (extrait)

```json
{
  "analysis": {
    "summary": "",
    "findings": [],
    "complexity_notes": []
  },
  "file_metrics": {
    "file_count": 2,
    "line_count": 12
  },
  "source": "fixture",
  "source_fallback_reason": "No GitHub repository URL was provided",
  "errors": [
    {
      "step": "parse_result",
      "message": "Model output could not be parsed as a code-analysis result."
    }
  ],
  "model": "qwen2.5-coder:7b",
  "prompt_tokens": 224,
  "completion_tokens": 81,
  "latency_ms": 29607,
  "prompt_version": "code-analysis-v1"
}
```

### Interprétation

- Le graphe s'exécute complètement.
- Le fallback fixture fonctionne.
- Le modèle a répondu, mais la sortie n'a pas respecté le schéma.
- Le workflow ne plante pas : il renvoie un résultat vide valide et une erreur non fatale.

---

## 6. API de bout en bout

### Démarrage

```bash
docker compose up -d postgres redis
# backend lancé sur le port 8010 avec :
# DATABASE_URL=postgresql+asyncpg://assistant:<password>@localhost:5432/assistant
# REDIS_URL=redis://172.18.0.3:6379/0  (IP du conteneur Redis, car le port n'est pas publié)
```

> Le recours à l'IP du conteneur confirme le problème P0-2 : Redis n'est pas accessible via `localhost`.

### Health

```bash
curl -s http://127.0.0.1:8010/health
```

```json
{"status":"ok"}
```

### Parcours

1. `POST /auth/register` → 201 :

```json
{"id":"6635aa39-16b5-4f34-b939-274484dc2216","email":"smoke...@example.com"}
```

2. `POST /auth/login` → token JWT.
3. `POST /projects` → 201 :

```json
{"id":"88ccdaa7-2c86-4c18-b825-d356ac5e8729","name":"Smoke fixture","repo_url":null}
```

4. `POST /runs` → 202 :

```json
{"id":"f00966fb-9f88-4fa6-a04d-14c51003315a","status":"pending"}
```

5. Polling : `running` pendant ~60 s, puis `completed`.
6. `GET /runs/{id}` → rapport JSON complet.

### Vérification en base

```bash
docker exec efficient-slm-se-assistant-postgres-1 psql -U assistant -d assistant -c \
  "select agent,status,started_at is not null as started, finished_at is not null as finished
   from agent_steps order by id desc limit 10;"
```

```text
           agent            |  status   | started | finished
----------------------------+-----------+---------+----------
 code_analysis.parse_result | completed | t       | t
 code_analysis.finish       | completed | t       | t
 code_analysis.ingest_repo  | completed | t       | t
 code_analysis.analyze      | completed | t       | t
```

### Vérification de l'audit

```bash
tail -n 3 backend/security/audit/audit.log
```

Les événements sont bien écrits, avec redaction. **Mais** le champ `agent` vaut `"default"` au lieu de `"code_analysis"` : c'est le bug P1-1.

### Interprétation

- Toute la chaîne API → DB → Redis → graphe → Ollama → rapport fonctionne.
- Le run est bien persisté et relu avec un contrôle d'accès.
- Les étapes sont bien enregistrées.

---

## 7. Agent Test Generation réel

### Commande

```bash
PYTHONPATH=. timeout 280 .venv/bin/python - <<'PY'
import asyncio, json
from pathlib import Path
from backend.agents.test_generation.graph import build_graph

async def main():
    root = Path("backend/tests/fixtures/sample-project")
    files = [{"path": p.name, "content": p.read_text()} for p in sorted(root.glob("*.py"))]
    result = await build_graph().ainvoke({
        "run_id": "smoke-test-gen",
        "files": files,
        "errors": [],
    })
    print(json.dumps(result.get("test_results"), indent=2))
    print("extra:", {k: result.get(k) for k in ("test_targets", "errors")})

asyncio.run(main())
PY
```

### Résultat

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

```text
extra: {'test_targets': ['calculator.py', 'user.py'], 'errors': []}
```

### Interprétation

- Le graphe et la sandbox fonctionnent.
- Le modèle n'a produit aucun fichier de test exploitable.
- `no tests ran` est cohérent avec `generated_test_files: []`.
- L'appel a pris ~237 s.
- Ce n'est pas un crash, mais la Phase 6 n'est pas démontrable en l'état.

---

## 8. MCP : ce qui a été vérifié et ce qui ne l'a pas été

### Vérifié

- Le code des clients GitHub et SonarQube existe.
- Les tests unitaires avec faux clients passent (inclus dans les 56).
- Les tests d'intégration sont correctement marqués et se désactivent sans variables.

### Non vérifié

- Aucun `GITHUB_TOKEN` dans `.env`.
- Aucun `SONARQUBE_TOKEN` ni `SONARQUBE_PROJECT_KEY`.
- Les conteneurs SonarQube sont arrêtés :

```text
sonarqube      sonarqube          Exited (130)
sonarqube-db   postgres:15-alpine Exited (0)
```

- Aucun run réel avec un dépôt GitHub.
- Aucune lecture réelle d'issues / quality gate SonarQube.

### Conclusion

La Phase 5 est **code-complete mais non validée**. C'est le principal écart avec le roadmap.

---

## 9. Nettoyage effectué après l'audit

- Backend de test arrêté.
- Conteneurs PostgreSQL et Redis arrêtés (`docker compose stop postgres redis`).
- Script temporaire supprimé de `/tmp/opencode`.
- Aucun fichier de production modifié.
- Seul le dossier `code-test/` a été créé.

---

## 10. Ce qu'il faut retenir de ce journal

| Preuve | Conclusion |
|---|---|
| 56 tests passent | Le socle est sain. |
| Ollama répond | La brique SLM fonctionne. |
| Sandbox sans réseau | La sécurité d'exécution est réelle. |
| API de bout en bout | La plateforme fonctionne. |
| Code Analysis termine | Le pattern agent est validé. |
| Test Generation vide | La qualité/prompt doit être corrigée. |
| MCP non testé live | La Phase 5 n'est pas terminée. |
| Audit `agent=default` | Bug de traçabilité à corriger. |
| Redis non publié | Le workflow MCP documenté est bloqué. |
