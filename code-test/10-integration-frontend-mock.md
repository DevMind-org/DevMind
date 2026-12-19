# 10 — Intégration du frontend mock (2026-12-19)

Branche : `feat/mock-frontend-integration` (depuis `feat/setup` @ `0144176`).

## Ce qui a été fait

- Ancien frontend (Phase 9) renommé **`frontend-legacy/`** (conservé, ignoré
  par Git via ses artifacts).
- Le mock Figma (`mock-frontend/`, importé depuis `~/Desktop/mock-frontend`)
  est devenu **`frontend/`** : React 19, Vite 8, Tailwind v4, react-router,
  recharts. Plugins Vite Figma retirés, port **5173**, build strict
  (`tsc --noEmit && vite build`), `Dockerfile` nginx restauré.
- Client API porté de l'ancien frontend (`frontend-legacy/src/api`) et
  régénéré depuis l'OpenAPI, + nouvelle méthode `getTrace`.
- **Backend (petit ajout simple)** : `GET /runs/{id}/trace` — lignes
  `agent_steps` persistées, scopées propriétaire (+ test). C'est le seul
  nouvel endpoint ; aucun schéma PostgreSQL modifié.
- **Adaptateurs réel → types du mock** (`frontend/src/api/adapters.ts`) et
  hooks hybrides (`frontend/src/api/hooks.ts`) :
  projets API → cartes mock ; findings du rapport → Issues ;
  `report.tests` → TestRun ; `report.review` → Review ;
  `step_usage` → lignes LLMOps ; trace + événements WS → nœuds du graphe.

### Pages branchées en réel

Login (vrai JWT, register automatique si 401 — wording conservé),
Projects + Connect (création réelle), Dashboard (projets réels),
ProjectOverview/Repository (projet réel, reste décoratif mock),
**Agents** (bouton « Run Full Pipeline » → `POST /runs`, runs récents réels),
**AgentRun** (statut + WS live + trace + Cancel + bandeau d'approbation
Approve/Reject + liens Analysis/Tests/Review), `AnalysisModal` (vrai run
quand projet réel), Analysis/Issues/Security/Tests/TestRun/Review/LLMOps
(depuis le dernier rapport réel ; sinon mock étiqueté « Demo data »).

### Resté mock assumé (inchangé)

Models/ModelDetail, Evaluation, CICD, PullRequests, Infrastructure, Settings,
notifications, GlobalSearch — y compris **`data/mock/models.ts`,
`mockEvaluations` et les champs `model` de `data/mock/agents.ts`**, que
l'utilisateur modifiera lui-même. Aucun badge « démo » n'a été ajouté sur
Models/Evaluation pour ne pas dénaturer son contenu futur.

## Vérifications

```bash
cd frontend && npm run typecheck   # OK
cd frontend && npm run build       # OK (warning chunk >500kB, recharts)
.venv/bin/python -m pytest -m "not integration" -q   # 91 passed
.venv/bin/ruff check backend models                    # OK
docker compose build frontend      # OK, servi sur :5173
```

E2E réel (script Node équivalent navigateur, backend hôte :8000 +
frontend Docker :5173) : register → projet fixture → `POST /runs` →
**42 événements WebSocket**, pause `approval_required`, approve → reprise,
`GET /runs/{id}/trace` → 17 étapes, rapport `partial` (token GitHub absent +
timeout documentation Ollama, déjà connus), tests sandbox **1 passed**.

## Test manuel

Même procédure que `code-test/quickstart.md` §3, en ouvrant
http://localhost:5173 : les pages Analysis/Tests/Review d'un projet réel
avec un run terminé affichent le badge « Live data » ; celles d'un projet
sans run affichent « Demo data ».

## Reste ouvert

- Commiter la branche (à la demande de l'utilisateur).
- Phase 10 (CI/CD, webhook) inchangée ; trace déjà livré ici.
- GlobalSearch/Topbar notifications : toujours mock.
- Si le mock évolue dans Figma, ré-importer dans `frontend/` en gardant
  `src/api/` (client + adaptateurs + hooks) intacts.
