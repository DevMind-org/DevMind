# CI/CD (Phase 10A) — ce qui est actif, ce qui est un template, et les secrets

> **Périmètre Phase 10A :** CI du dépôt + documentation des secrets.
> Le webhook GitHub, le commentaire automatique sur PR et le quality gate
> bloquant SonarQube appartiennent aux phases 10B/10C (voir §5).
> **Règle d'or :** aucun secret n'est commité ; tout passe par des
> variables d'environnement (`.env` local gitignoré, GitHub Secrets en CI).

---

## 1. Ce qui tourne en CI aujourd'hui

Workflow : `.github/workflows/ci.yml` — déclenché sur `push`
(branches `main`, `frontend-integration`) et sur chaque pull request.

| Job | Étapes | Services requis |
|---|---|---|
| `backend` | `ruff check backend models` puis `pytest -m "not integration"` | Aucun (SQLite isolé, LLM/MCP/Docker mockés) |
| `frontend` | `npm ci` puis `npm run typecheck` puis `npm run build` | Aucun |

**La CI ne contacte jamais** Ollama, SonarQube, GitHub API ni un backend
déployé. Les tests d'intégration (`-m integration`) restent locaux/manuel.

Semgrep n'est **pas** un job CI bloquant à ce stade : il est déjà le
détecteur principal *dans l'application* (MCP local). L'ajouter en job CI
séparé est un possible 10B, pas un prérequis 10A.

## 2. Secrets et scopes (least privilege)

### 2.1 Développement local (`.env`, jamais commité)

| Variable | Rôle | Scope recommandé |
|---|---|---|
| `POSTGRES_PASSWORD` + `DATABASE_URL` | Base PostgreSQL | Mot de passe fort, **identique** des deux côtés ; dans l'URL, encoder les caractères spéciaux (`@` → `%40`) |
| `JWT_SECRET` | Signature des tokens de session | Aléatoire ≥ 32 caractères (`openssl rand -hex 32`) ; le changer invalide toutes les sessions |
| `GITHUB_TOKEN` | Lecture GitHub via MCP (repos, issues, PR, Actions) | Fine-grained PAT **lecture seule** : Contents, Issues, Pull requests, Actions, Code scanning, Dependabot en *Read*, limité aux repos utiles |
| `SONARQUBE_TOKEN` | Lecture SonarQube via MCP (gate, mesures, issues) | Token **utilisateur lecture seule** (rôle Browse sur le projet) |
| `SONARQUBE_PROJECT_KEY` | Projet dont le gate est lu | Clé d'un projet **déjà analysé** (ex. `slm-assistant-demo`) |
| `SONARQUBE_BOOTSTRAP_TOKEN` | Réservé au futur flux scan (création projet + token éphémère) | Compte de service séparé, **à ne pas définir** tant que le scan automatique n'est pas implémenté |
| `GITHUB_WEBHOOK_SECRET` | Signature HMAC des webhooks entrants | Aléatoire fort, propre à l'environnement ; inutilisé tant que `POST /webhooks/github` n'existe pas (Phase 10C) |
| `OLLAMA_BASE_URL` | URL du SLM local | Hôte : `http://localhost:11434` ; conteneur backend : `host.docker.internal` — ne jamais inverser |

### 2.2 GitHub Actions (secrets du dépôt)

Phase 10A n'en requiert **aucun**. Si vous ajoutez plus tard le template
d'analyse ou un scan SonarQube, utilisez des secrets **séparés** :

| Secret CI (futur) | Usage | Scope |
|---|---|---|
| `SONAR_TOKEN` (scanner) | Analyse SonarQube dans le job CI uniquement | Token *Exécuter une analyse* du projet, jamais réutilisé par le backend |
| `BACKEND_URL` | URL du backend déployé (10B/10C seulement) | Variable (pas secrète) |
| `BACKEND_API_TOKEN` | Auth machine-à-machine (10B/10C seulement) | Clé de service hachée en base, scopes : créer/lire un run uniquement |

**Interdit :** réutiliser le mot de passe d'un utilisateur humain, le
`JWT_SECRET` ou un PAT personnel large dans un workflow. Un token compromis
en CI doit être révocable sans toucher au reste.

## 3. Quality gate SonarQube — état actuel et (futur) durcissement

Aujourd'hui, l'assistant **lit** un quality gate déjà calculé par
SonarQube (`quality_gate.status`, conditions `metricKey`).
Il ne lance pas `sonar-scanner` automatiquement.

Pour un vrai gate **bloquant** en CI (10B) :

1. job CI séparé `sonar` (scanner officiel ou action communautaire) avec
   `SONAR_TOKEN` + `SONAR_HOST_URL` en secrets ;
2. attendre le quality gate (`waitForQualityGate`) ;
3. échouer le job si `status != OK`, avec un interrupteur explicite
   (variable `FAIL_ON_SONAR_GATE`) — advisory d'abord, bloquant ensuite.

Ne pas confondre : le token scanner (CI) ≠ le token de lecture du backend.

## 4. Template `ai-review.yml` — pourquoi il est inerte

`.github/workflows/ai-review.yml` est un **template documenté, désactivé** :

- pas de déclencheur `pull_request` automatique ;
- aucun appel réseau, aucun commentaire posté ;
- il explique les prérequis (backend joignable, auth machine-à-machine).

Raisons : un runner hébergé GitHub ne peut pas joindre
`http://localhost:8000` sur votre machine, l'API exige aujourd'hui un JWT
utilisateur (pas adapté à un workflow), et le commentaire PR distant est
hors périmètre (décision DevOps local-only).

## 5. Phases 10B / 10C (plus tard, dans cet ordre)

1. **10B — démo contrôlée :** backend joignable (domaine HTTPS ou runner
   self-hosted assumé) + clé API de service scopée + workflow manuel qui
   produit le rapport en **artefact** (toujours sans commentaire auto).
2. **10C — intégration réelle :** endpoint `POST /webhooks/github`
   (HMAC sur body brut, déduplication `X-GitHub-Delivery`,
   mapping repo → projet scopé propriétaire, événements allow-listés)
   + quality gate bloquant configurable + commentaire PR en opt-in
   explicite avec un token bot séparé (`pull-requests: write` seulement
   pour ce job).

## 6. Vérifier la CI localement (équivalent des jobs)

```bash
.venv/bin/ruff check backend models
.venv/bin/python -m pytest -m "not integration" -q

cd frontend && npm ci && npm run typecheck && npm run build
```

Attendu : backend vert, frontend vert — sans aucun service externe démarré.
