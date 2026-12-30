# Frontend — DevMind dashboard (hybrid mock + real backend)

React 19 + Vite 8 + TypeScript (strict) + Tailwind CSS v4 dashboard.
Originally built in Figma Make (`mock-frontend/`, since merged here on branch
`feat/mock-frontend-integration`); the previous Phase 9 dashboard is preserved
in `frontend-legacy/`.

## Hybrid data strategy

- **Real** (backend API): login/register, projects (list/create), runs
  (create, live WebSocket progress, trace, cancel), approvals
  (approve/reject in the run page), and report-derived pages
  (Analysis, Issues, Security, Tests, Review, LLMOps rows) fed by the latest
  `FinalReport` via adapters in `src/api/adapters.ts`.
- **Mock (labelled "Demo data")**: Models/Evaluation (SLM parameters — owned
  by the maintainer, do not wire), CI/CD pipelines, Pull Requests,
  Infrastructure, Settings, notifications, and any page section the backend
  cannot answer yet. Mock datasets live in `src/data/mock/` — **do not edit
  the model/evaluation datasets** (`models.ts`, model fields in `agents.ts`)
  as part of feature work; they are maintained separately.

## Develop

```bash
npm install
npm run dev        # http://localhost:5173
```

The API base URL defaults to `http://localhost:8000`
(`VITE_API_BASE_URL` at build time).

## Scripts

- `npm run build` — `tsc --noEmit` (strict) then production build into `dist/`.
- `npm run typecheck` — strict TypeScript check only.
- `npm run gen:api` — regenerate `src/api/schema.d.ts` from the backend
  OpenAPI (`OPENAPI_URL` to override, backend must be running).

## Docker

```bash
docker compose up -d --no-deps frontend   # nginx on http://localhost:5173
```

(The backend must be reachable from the browser at the baked
`VITE_API_BASE_URL`, default `http://localhost:8000`.)
