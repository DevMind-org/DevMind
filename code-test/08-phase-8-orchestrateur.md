# 08 — Phase 8 : orchestrateur et rapport final

Date : **2026-12-14**

## Ce qui a été ajouté

- `backend/agents/orchestrator/` : graphe parent qui enchaîne ingestion →
  analyse de code → review → génération de tests (sandbox) → debug si échec
  (max 2 essais) → évaluation qualité → DevOps → documentation → rapport.
  En cas d'erreur fatale dans une étape, le graphe route vers `error_report`
  et produit quand même un rapport partiel.
- `backend/agents/report/` : schéma `FinalReport` (résumé, findings, review,
  tests, correctifs, quality gate, DevOps, documentation, résumé d'audit,
  tokens/latence par étape) et rendu Markdown.
- Endpoints :
  - `GET /runs/{id}/report` (JSON, `409` tant qu'aucun rapport n'existe)
  - `GET /runs/{id}/report.md`
  - `POST /runs/{id}/cancel` (`409` si le run est déjà terminé)
- Événements Redis sur `run:{id}:events` : `step_started`, `step_completed`,
  `step_failed`, `approval_required`, `run_completed`, `run_cancelled`.
  Chaque étape est aussi persistée dans `agent_steps`.
- Reprise après approbation : quand le DevOps propose une action GitHub
  sensible, le run passe en `approval_required` (checkpoint LangGraph).
  Approuver (`POST /approvals/{id}/approve`) fait consommer l'approbation une
  seule fois et reprend le pipeline ; rejeter annule le run.
- Correctif de robustesse : si l'écriture GitHub approuvée échoue à
  l'exécution (ex. token absent), l'erreur est enregistrée dans le rapport et
  le pipeline continue (DevOps + documentation conservés) au lieu d'échouer.

## Vérifications

```bash
.venv/bin/python -m pytest -m "not integration" -q   # 85 passed, 4 deselected
.venv/bin/ruff check backend models                  # All checks passed!
```

Nouveaux tests (`backend/tests/test_orchestrator.py`, 11 tests) : rapport
JSON/Markdown, masquage pour un autre utilisateur, annulation, rapport
partiel en cas d'échec d'un nœud, routage debug (tests en échec) et skip debug
(tests OK), pause sur approbation puis reprise, rejet qui annule, événements
Redis publiés.

Vérification réelle (Qwen + sandbox, backend hôte, PostgreSQL/Redis Docker) :

1. `POST /runs` → le run passe par toutes les étapes puis
   `approval_required` : le DevOps propose un commentaire GitHub, visible dans
   `GET /approvals` (propriétaire/repo `unknown` car projet fixture sans URL).
2. `POST /approvals/{id}/approve` → le run reprend depuis le checkpoint.
3. Statut final `completed`, rapport `partial` : l'écriture GitHub échoue sans
   `GITHUB_TOKEN` (Phase 5, normal) et un appel documentation a dépassé le
   timeout Ollama ; les deux erreurs sont listées dans `report.errors`, les
   sections DevOps/documentation et l'usage par étape sont présents.
4. `GET /runs/{id}/report` et `/report.md` → `200`.

## Test manuel

```bash
docker compose up -d postgres redis
DATABASE_URL=postgresql+asyncpg://assistant:<password>@localhost:5432/assistant \
REDIS_URL=redis://localhost:6379/0 \
.venv/bin/uvicorn backend.app.main:app --port 8010

TOKEN=$(curl -s -X POST localhost:8010/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"<email>","password":"<password>"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
PROJECT=$(curl -s -X POST localhost:8010/projects -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"name":"Demo","repo_url":null}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
RUN=$(curl -s -X POST localhost:8010/runs -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d "{\"project_id\":\"$PROJECT\"}" | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
curl localhost:8010/runs/$RUN -H "Authorization: Bearer $TOKEN"   # suivi du statut
curl localhost:8010/runs/$RUN/report -H "Authorization: Bearer $TOKEN"
curl localhost:8010/runs/$RUN/report.md -H "Authorization: Bearer $TOKEN"
```

Si le statut devient `approval_required`, décider l'action via
`GET /approvals` puis `POST /approvals/{id}/approve|reject` : le run reprend
ou est annulé.

## Reste ouvert

- Phase 5 (live GitHub/SonarQube) : toujours bloquée par les tokens.
- Phase 9 : dashboard React + WebSocket `WS /runs/{id}/events`.
- Le timeout Ollama par défaut (120 s) peut être dépassé par l'étape
  documentation sur un gros contexte ; l'erreur est alors consignée dans le
  rapport partiel, pas perdue.
