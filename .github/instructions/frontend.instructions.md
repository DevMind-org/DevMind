---
applyTo: "frontend/**"
---

# Frontend (React + TypeScript) rules

## Stack
- Vite + React + TypeScript with `"strict": true`. Functional components and hooks only.
- Talks to the backend only through REST and one WebSocket (`/runs/{id}/events`).
- Do not add UI frameworks, state libraries, or CSS frameworks unless asked. If one is approved, record it in `docs/decisions.md`.

## Structure
```
frontend/src/
├── api/          # typed API client + WebSocket helper (the only place that calls fetch/WebSocket)
├── types/        # types mirroring backend schemas (generate from OpenAPI when possible)
├── pages/        # Login, Projects, NewRun, RunDetail, Report, Approvals, Audit
├── components/   # small reusable components
├── hooks/        # useRunEvents, useAuth, etc.
└── utils/
```

## Conventions
- No `any`. Type every API response; keep types in sync with backend Pydantic schemas.
- One component per file, props typed with an interface.
- Components do not call `fetch` directly; use `src/api/`.
- WebSocket hook handles reconnect and cleanup on unmount.
- Always render loading, empty, and error states.
- API base URL from `import.meta.env`, never hardcoded.
- Store the JWT in memory or an httpOnly approach if the backend supports it; avoid putting secrets in localStorage if a safer option is available (note the choice in `docs/decisions.md`).

## Security
- Treat all report content as untrusted text: never use `dangerouslySetInnerHTML`; render Markdown through a sanitizing renderer.
- Render diffs and code as text, never execute or `eval` anything from the backend.
- Sensitive actions (approve/reject) require an explicit confirmation click and show exactly what will happen.

## UX scope for now
- Functionality over polish: simple, clean, readable. No animations or theming work yet.
- Required views: login, projects, start run, live pipeline progress, final report (analysis, review, tests, fixes, quality gate, DevOps), approvals queue, audit log.

## Tests
- Type-check (`tsc --noEmit`) and lint must pass.
- Add component tests (Vitest + Testing Library) for the pipeline progress view and the approval buttons.

## Do not
- Do not build evaluation/benchmark dashboards (Part 2 only).
- Do not invent backend endpoints; use the ones in `docs/architecture.md`, or ask first.