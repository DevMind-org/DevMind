# Frontend (Phase 9)

Vite + React + TypeScript (strict) dashboard for the Efficient SLM Assistant.

## Develop

```bash
npm install
npm run dev        # http://localhost:5173
```

The API base URL defaults to `http://localhost:8000`; override with
`VITE_API_BASE_URL` (see `.env.example` at the repository root and the
`frontend` service in `docker-compose.yml`).

## Scripts

- `npm run build` — typecheck (`tsc -b`) then production build into `dist/`.
- `npm run typecheck` — strict TypeScript check only.
- `npm run gen:api` — regenerate `src/api/schema.d.ts` from the running
  backend's OpenAPI document (`OPENAPI_URL` env var to override the URL).

The client in `src/api/client.ts` uses the generated schema types; nested
report sections are narrowed in `src/api/types.ts`. Live run progress comes
from `WS /runs/{id}/events` with a polling fallback.

## Docker

```bash
docker compose up -d frontend   # serves the built app on http://localhost:5173
```
