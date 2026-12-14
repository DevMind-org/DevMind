# 09 — Phase 9 : dashboard React + WebSocket

Date : **2026-12-14**

## Ce qui a été ajouté

### Backend

- `WS /runs/{id}/events` (`backend/app/routers/runs.py`) : authentification par
  en-tête Bearer **ou** paramètre `access_token` (les navigateurs ne peuvent pas
  poser d'en-tête sur un WebSocket), contrôle de propriété (4401 si non
  authentifié, 4404 si le run n'appartient pas à l'utilisateur), puis relais
  des messages Redis `run:{id}:events`. Un événement `subscribed` avec le statut
  courant est envoyé à la connexion.
- Le relais vit dans `backend/app/services/runs.py` (`stream_run_events`) :
  abonnement pub/sub, renvoi au client, désabonnement propre à la déconnexion.
- `GET /runs?project_id=&limit=` : historique des runs de l'utilisateur
  (nécessaire à la page Projets), toujours scopé au propriétaire.

> **Bug réel trouvé par le test live et corrigé :** `Depends(get_redis)` ne
> peut pas injecter `Request` dans une chaîne de dépendances WebSocket
> (`TypeError: get_redis() missing ... 'request'`). Le handler WebSocket lit
> donc le client Redis depuis `app.state.redis`.

### Frontend (`frontend/`)

- Scaffold Vite + React + TypeScript **strict** (`tsc -b` vert), aucun
  framework de routing : navigation par état + `location.hash`.
- Client API typé : les types sont **générés depuis l'OpenAPI du backend**
  (`frontend/src/api/schema.d.ts`, régénérable via `npm run gen:api`) ;
  `frontend/src/api/client.ts` les consomme, `frontend/src/api/types.ts`
  resserre les sections imbriquées du rapport.
- Pages : Login/Register, Projets (création + historique des runs + bouton
  « New run »), Détail d'un run (visualisation du pipeline par agent,
  événements live via WebSocket avec repli polling toutes les 5 s, bouton
  Cancel), Rapport (toutes les sections : analyse, review, tests, correctifs
  avec patch dépliable, quality gate, DevOps, documentation, usage par étape,
  erreurs — plus export Markdown), Approvals (Approve/Reject), Audit (filtre
  par run).
- États de chargement et d'erreur partout, aucun polish visuel.

### Docker

- `frontend/Dockerfile` multi-stage (build Node 22 → nginx 1.27, fallback SPA),
  service `frontend` dans `docker-compose.yml` publié sur `localhost:5173`.

## Vérifications

```bash
cd frontend && npm run typecheck   # OK (strict)
cd frontend && npm run build       # OK
.venv/bin/python -m pytest -m "not integration" -q   # 90 passed, 4 deselected
.venv/bin/ruff check backend models                    # All checks passed!
docker compose build frontend && docker compose up -d frontend
curl localhost:5173/                 # index.html servi par nginx
```

Tests backend ajoutés (`backend/tests/test_websocket.py`, 5 tests + faux Redis
pub/sub dans `conftest.py`) : relais et arrêt propre sur déconnexion, refus
4401 sans/après mauvais token, 4404 pour le run d'un autre utilisateur, relais
au propriétaire, `GET /runs` scopé.

Vérification réelle (parcours équivalent navigateur, script Node contre le
backend hôte + Qwen + sandbox, dashboard servi par nginx) :

1. Register/login → projet → `POST /runs` → connexion au WebSocket du run.
2. **41 événements reçus en direct**, dont `approval_required` sur le DevOps.
3. Approbation via l'API (ce que fait le bouton Approve) → reprise du run.
4. `run_completed` reçu sur le socket ; `GET /report` → 200, tests sandbox
   **1 passed**, rapport `partial` (token GitHub absent + timeout documentation
   Ollama, erreurs consignées — inchangé par rapport à la Phase 8).

## Test manuel

```bash
docker compose up -d postgres redis frontend
# backend hôte (mode sandbox/MCP) :
DATABASE_URL=postgresql+asyncpg://assistant:<password>@localhost:5432/assistant \
REDIS_URL=redis://localhost:6379/0 \
.venv/bin/uvicorn backend.app.main:app --port 8000
# puis ouvrir http://localhost:5173
```

1. Créer un compte (mot de passe ≥ 12 caractères) ou se connecter.
2. Créer un projet (URL optionnelle), cliquer « New run ».
3. Suivre le pipeline en direct ; si le run passe en `approval_required`,
   aller dans Approvals et Approve/Reject.
4. Ouvrir le rapport depuis la page du run (ou Projects → Report).

## Reste ouvert

- Phase 5 (live GitHub/SonarQube) : toujours bloquée par les tokens.
- Phase 10 : CI du projet, workflow PR automatique, webhook GitHub signé.
- Le token WebSocket transite en query string (`access_token`) : acceptable en
  dev local, à remplacer par un ticket court en production (Phase 12).
- Pas de tests automatisés côté frontend pour l'instant (typecheck + build
  seulement) ; un test E2E navigateur serait un plus en Phase 10/12.
