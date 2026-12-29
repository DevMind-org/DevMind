# Bader Codex — État du projet, tests effectués, problèmes rencontrés, et guide de démarrage (clone)

> **Pour qui :** un ami/développeur qui clone le repo GitHub et veut
> comprendre l'état réel du projet, ce qui a été testé (avec les sorties),
> les problèmes rencontrés, et comment démarrer pour améliorer le code.
> **Date d'audit :** 2026-12-19 (vérifié sur la machine de développement,
> pas seulement lu dans le code).
> **Aucun secret dans ce fichier** : les tokens vivent uniquement dans
> `.env` (gitignoré, jamais commité).

---

## 1. C'est quoi ce projet ?

**DevMind / Efficient SLM Assistant** — un assistant d'ingénierie logicielle
basé sur des **petits modèles de langage locaux** (SLM via Ollama :
`qwen2.5-coder:7b` par défaut, `phi4-mini:latest` en alternative).

Un utilisateur crée un projet (fixture locale ou URL GitHub), lance un run,
et un pipeline multi-agents produit un rapport structuré : analyse de code,
review, tests générés et exécutés en sandbox Docker, correctifs proposés,
évaluation qualité SonarQube, recommandations DevOps, documentation —
avec approbation humaine pour toute action sensible (jamais d'écriture
automatique vers GitHub).

Le frontend est le dashboard dessiné dans Figma (React 19 + Tailwind),
**hybride** : bran­ché en réel sur le workflow vérifié (login, projets,
runs live par WebSocket, approbations, pages alimentées par le rapport),
et en données mock étiquetées « Demo data » pour le reste
(Models, Evaluation, CI/CD, PullRequests, Infrastructure, Settings…).

---

## 2. Architecture en bref

```
Navigateur (frontend/ : React 19 + Vite + Tailwind, servi par nginx :5173)
        │  REST + WebSocket (WS /runs/{id}/events)
        ▼
FastAPI (backend/app/) ── PostgreSQL (users, projects, analysis_runs,
        │                  agent_steps, audit_logs, approvals)
        │                Redis (statut des runs + pub/sub d'événements)
        ▼
Orchestrateur LangGraph (backend/agents/orchestrator/)
  ingest → code_analysis → review → test_generation (sandbox)
        → debug si échec (max 2) → quality (SonarQube) → devops
        → documentation → rapport final (JSON + Markdown)
        │
        ├── Ollama local (SLM) — via models/serving/, jamais en direct
        ├── MCP GitHub / SonarQube (backend/mcp/) — lecture seule par défaut
        └── Sandbox Docker (devops/sandbox/) — réseau coupé, pytest borné
```

Sécurité transversale (`backend/security/`) : policies YAML par agent
(outils/modèles autorisés), redaction de secrets, guardrails de prompt,
journal d'audit persisté en base, file d'approbation humaine.

---

## 3. État des phases (roadmap `docs/roadmap.md`)

| Phase | Contenu | État réel |
|---|---|---|
| 0 | Scaffolding repo | ✅ |
| 1 | Socle, Docker, DB/Redis | ✅ |
| 2 | Client Ollama | ✅ |
| 3 | Agent Code Analysis | ✅ |
| 4 | Sécurité de base (policy, audit, sandbox, approbations) | ✅ |
| 5 | MCP GitHub + SonarQube | ⚠️ **code complet, validation live en cours/partielle** |
| 6 | Sandbox + Test Generation | ✅ |
| 7 / 7b | Agents Review, Debug, DevOps, Documentation | ✅ |
| 8 | Orchestrateur + rapport final + cancel + reprise après approbation | ✅ |
| 9 | Dashboard React + WebSocket | ✅ (puis remplacé par le mock Figma intégré, voir §5) |
| 10 | CI/CD du projet, workflow PR, webhook GitHub | ❌ pas commencée |
| 11 | LLMOps (métriques par appel, trace) | ⏳ amorcée (`GET /runs/{id}/trace` livré) |
| 12 | Hardening final | ❌ |
| 13 | (selon roadmap) | ❌ |

Branche de travail principale : **`frontend-integration`**
(`00a9114 feat(frontend): integrate Figma mock frontend (hybrid real/mock)`).
Autres branches : `main` = le frontend mock Figma seul (`a5f9232`),
`feat/setup` = l'état pré-intégration, `dev` = scaffolding initial.
Remote : `github.com/mohamediliasskaddar/DevMind.git`.

---

## 4. Tests effectués et leurs sorties (vérifiés le 2026-12-19)

### 4.1 Backend (pytest, sans services externes)

```bash
.venv/bin/python -m pytest -m "not integration" -q
```

Sortie réelle du 2026-12-19 :

```
91 passed, 4 deselected, 1 warning in 32.37s
```

- `91 passed` : auth, projets, runs + orchestrateur complet mocké
  (rapport partiel en cas d'échec, routage debug, pause/reprise/rejet sur
  approbation), les 6 agents avec LLM mocké, sandbox, sécurité
  (policies/guardrails/audit DB), approvals API, audit API,
  WebSocket (`test_websocket.py` : relais, 4401 sans token, 4404 pour le
  run d'autrui, `GET /runs/{id}/trace` scopé propriétaire).
- `4 deselected` : tests `integration` MCP (GitHub/SonarQube live),
  sautés sauf si `RUN_MCP_INTEGRATION=1` + tokens configurés.
- `1 warning` : dépréciation LangGraph (`allowed_objects`) — sans effet.

```bash
.venv/bin/ruff check backend models
# All checks passed!
```

### 4.2 Frontend

```bash
cd frontend && npm run typecheck   # tsc strict : OK (aucune sortie = succès)
cd frontend && npm run build       # OK (warning chunk > 500 kB = recharts, non bloquant)
```

Le frontend actuel est servi en Docker sur `http://localhost:5173`
(vérifié `200` le jour de l'audit).

### 4.3 Runs réels bout-en-bout (SLM + sandbox + GitHub + SonarQube)

Scénario rejoué à chaque phase (voir `code-test/06-journal-verifications.md`,
`07`, `08`, `09`, `10` pour les journaux détaillés) :

| Vérification | Résultat observé |
|---|---|
| API complète (register → login → projet fixture → run) | `completed`, rapport structuré, `file_metrics` OK (`source="fixture"`) |
| Code Analysis réel (Qwen) | JSON valide via *JSON schema* Ollama, `errors: []` |
| Audit DB réel | Événements par agent (`code_analysis`…), plus jamais `default` ; `GET /audit?run_id=` = 4+ événements |
| Sandbox réseau | Isolation confirmée (`Errno 101` / réseau injoignable depuis le conteneur) |
| Test Generation réel + sandbox | `test_calculator.py` généré, **1 passed** |
| Run fixture avec approbation (Phase 8) | Pause `approval_required` sur le commentaire PR DevOps → approve → reprise → rapport `partial` (écriture GitHub sans token + 1 timeout doc Ollama consignés) |
| Run réel GitHub (2026-12-19) | `source="github"`, **42–45 événements WebSocket**, quality gate SonarQube réel `OK` (`new_violations: 0`), debug déclenché (1 fix), documentation complétée ; 1 échec persistant : `add_issue_comment` non découvert côté MCP GitHub (voir §6) |
| `GET /runs/{id}/trace` | 17–19 étapes persistées, statuts corrects |
| Credentials réels (2026-12-19) | GitHub token → `200` sur `/user` et sur les 4 repos du compte ; SonarQube user-token → `200` ; projets Sonar visibles : `portfolio`, `diaaland`, `slm-assistant-demo` |

### 4.4 Ce qui n'a **pas** été testé

- Validation MCP live complète (`RUN_MCP_INTEGRATION=1` sur les suites
  dédiées GitHub/SonarQube) : les 4 tests sont *deselected* par défaut.
- Déploiement production (HTTPS, domaine, sauvegardes) : Phase 12/13.
- Webhooks GitHub entrants (Phase 10) : non implémentés.

---

## 5. Frontend : actuel vs legacy

| Dossier | Contenu | Statut |
|---|---|---|
| `frontend/` | Dashboard Figma intégré (branche `frontend-integration`) : React 19, Vite 8, Tailwind v4, react-router. **Hybride** réel/mock. | **Actuel** — c'est lui qu'on améliore. |
| `frontend-legacy/` | Dashboard minimal Phase 9 (React 18, navigation par hash, client API + pages simples). | Conservé tel quel au cas où ; ne plus développer dedans. |
| `mock-frontend/` (terminal) | Copie d'import du mock, supprimée après fusion. | Le mock vit dans la branche git `main` + dans `frontend/`. |

Points d'attention frontend :

- Le **registre réel** (login/register) est sur la page Login :
  onglets **Sign In / Register** (mot de passe ≥ 12 caractères).
- La création de projet se fait dans **Projects → Connect Repository** :
  carte « local project » (fixture) ou champ URL GitHub réel.
- Les paramètres SLM/évaluation (`frontend/src/data/mock/models.ts`,
  `mockEvaluations`, champs `model` de `agents.ts`) sont **le domaine de
  l'auteur** : ne pas y toucher sans consigne (voir `frontend/todo.md` §7).
- Design/mock originel : branche git `main`
  (`git archive main | tar -x -C <dossier>` pour le réextraire).

---

## 6. Problèmes rencontrés (et leur statut)

| # | Problème | Statut / contournement |
|---|---|---|
| 1 | SLM lent et capricieux : runs de 8–15 min, JSON hors schéma à normaliser, timeouts Ollama fréquents, génération de tests parfois vide | **Contourné** (JSON schema + normalisation + fallback smoke-test) mais **structurel** — piste d'évolution analysée dans `docs/slm-vs-outils-analyse.md` (outils déterministes pour détecter/mesurer, SLM seulement pour expliquer) |
| 2 | `add_issue_comment` : « MCP tool was not discovered on github » lors de l'écriture approuvée (run réel 2026-12-19) | **Ouvert** — nom d'outil/toolsets du serveur MCP GitHub à investiguer ; l'erreur est consignée dans le rapport, rien n'est perdu |
| 3 | Mot de passe PostgreSQL avec `@` qui casse `DATABASE_URL` | **Résolu** : mot de passe **encodé `%40`** dans l'URL (voir §7) |
| 4 | Volume PostgreSQL existant : changer le mot de passe dans `.env` ne change pas celui de la base | **Résolu** par `ALTER USER … PASSWORD` (aucune donnée perdue) ; procédure dans `code-test/quickstart.md` |
| 5 | `host.docker.internal` non résolu depuis le backend **hôte** (Ollama) | **Résolu** : backend hôte ⇒ `OLLAMA_BASE_URL=http://localhost:11434` en override de commande (ne pas modifier `.env`, qui sert au backend conteneur) |
| 6 | Variables d'environnement tapées ligne par ligne (rien n'est passé au processus) | **Résolu** : une seule commande avec `\` entre les parties de la **même** commande |
| 7 | Copie du mock à la racine du repo qui a fait basculer HEAD sur `main` et « effacé » le projet | **Résolu** : historique récupéré via `feat/setup`, doublon supprimé ; le mock est en branche `main` + dans `frontend/` |
| 8 | `Depends(get_redis)` ne peut pas injecter `Request` dans un WebSocket | **Résolu** : le handler lit Redis depuis `app.state` |
| 9 | Backend Docker sans socket Docker : sandbox/MCP indisponibles en mode tout-Docker | **Connu** : mode hôte recommandé pour les tests (§7) ; mode Docker = démo UI seulement |
| 10 | Warning LangGraph `allowed_objects` | cosmétique, ignoré |
| 11 | Chunk JS > 500 kB (recharts) | cosmétique (code-splitting possible plus tard) |

---

## 7. Setup pour cloner et démarrer (pour toi, ami qui clones)

### 7.1 Prérequis

- Git, Docker + Docker Compose v2
- Python **3.12** (`.venv`) + Node **22** (frontend)
- **Ollama** sur la machine hôte, avec les modèles :
  `ollama pull qwen2.5-coder:7b` et `ollama pull phi4-mini:latest`

### 7.2 Clone

```bash
git clone https://github.com/mohamediliasskaddar/DevMind.git
cd DevMind
git switch frontend-integration   # branche de travail principale
```

### 7.3 Configuration (`.env` — jamais commité, déjà gitignoré)

```bash
cp .env.example .env
```

Renseigne au minimum :

```dotenv
POSTGRES_PASSWORD=<mot-de-passe>
DATABASE_URL=postgresql+asyncpg://assistant:<mot-de-passe-encodé-URL>@postgres:5432/assistant
JWT_SECRET=<aléatoire, ≥ 32 caractères : openssl rand -hex 32>
```

⚠️ Si ton mot de passe contient des caractères spéciaux (`@`, `:`, `/`…),
**encode-le dans l'URL** : `@` → `%40`, `:` → `%3A`, `/` → `%2F`.
Exemple : mot de passe `s3cr3t@dev` →
`DATABASE_URL=postgresql+asyncpg://assistant:s3cr3t%40dev@postgres:5432/assistant`.
Le même mot de passe en clair va dans `POSTGRES_PASSWORD`.

Optionnel (mode réel GitHub/SonarQube, voir `FULLY-FUNCTIONAL.md`) :

```dotenv
GITHUB_TOKEN=<PAT fine-grained, lecture seule>
SONARQUBE_URL=http://localhost:9000
SONARQUBE_TOKEN=<token utilisateur SonarQube, lecture seule>
SONARQUBE_PROJECT_KEY=<clé d'un projet déjà analysé>
OLLAMA_BASE_URL=http://host.docker.internal:11434   # valeur Docker, voir §7.4
```

### 7.4 Démarrage — mode recommandé (backend hôte, tout fonctionne)

Trois terminaux depuis la racine du repo :

```bash
# Terminal 1 — PostgreSQL + Redis
docker compose up -d postgres redis

# Terminal 2 — backend FastAPI sur l'hôte (:8000)
source .venv/bin/activate        # ou : python3 -m venv .venv && pip install -r requirements.txt
DATABASE_URL=postgresql+asyncpg://assistant:<motdepasse-encodé>@localhost:5432/assistant \
REDIS_URL=redis://localhost:6379/0 \
OLLAMA_BASE_URL=http://localhost:11434 \
.venv/bin/uvicorn backend.app.main:app --port 8000 --reload

# Terminal 3 — frontend (build Docker servi par nginx)
docker compose up -d --no-deps frontend
```

Vérifie : `curl http://localhost:8000/health` → `{"status":"ok"}`, puis
ouvre **http://localhost:5173**.

> Astuces : `--no-deps frontend` empêche Compose de démarrer aussi le
> conteneur backend (conflit sur le port 8000). Le backend **hôte** doit
> utiliser `@localhost` dans `DATABASE_URL` et `OLLAMA_BASE_URL=http://localhost:11434` ;
> le conteneur, lui, utilise `@postgres` et `host.docker.internal` (valeurs
> de `.env`). Sandbox : `make sandbox-image` une fois.

Mode « démo rapide » (tout en Docker, sandbox/MCP indisponibles) :
`make up` puis http://localhost:5173 — runs en `partial`, normal.

### 7.5 Premier test dans l'UI

1. **Register** (mot de passe ≥ 12 caractères) ou Sign In.
2. **Projects → Connect Repository** → carte projet local
   (nom libre) **ou** champ URL GitHub réelle (`https://github.com/owner/repo`).
3. Menu du projet → **AI Agents** → **▶ Run Full Pipeline**.
4. Suivre le graphe en direct ; si bandeau *Approval required* → Approve/Reject.
5. Résultats dans **Code Analysis / Issues / Tests / Code Review**
   (badge *Live data* = dernier rapport réel ; *Demo data* = mock).

### 7.6 Tests & qualité

```bash
make test                                     # pytest hors intégration (91 tests, sans Docker)
make lint                                     # ruff check backend models
cd frontend && npm run typecheck              # tsc strict
cd frontend && npm run build                  # build production
cd frontend && npm run gen:api                # régénère les types API (backend sur :8000 requis)
```

Attendu : **91 passed, 4 deselected** (les 4 = intégration MCP live).

### 7.7 Arrêter / relancer

```bash
# Arrêter : Ctrl+C sur le backend hôte, puis
docker compose stop frontend postgres redis    # ⚠️ jamais `down -v` (supprime les données)
# Relancer : même commandes qu'en 7.4
```

Dépannage complet : `code-test/quickstart.md` (§5).

---

## 8. Pour améliorer le projet — où regarder

| Besoin | Fichiers clés |
|---|---|
| Nouvelle page / retouche UI | `frontend/src/pages/`, `frontend/src/router/index.tsx`, gardes : ne pas toucher `data/mock/models.ts` / évaluations sans consigne |
| Nouvel endpoint API | `backend/app/routers/` + `services/` + `schemas/` (+ test dans `backend/tests/`) |
| Nouvel agent / étape du pipeline | `backend/agents/<agent>/{nodes,graph,prompts,schemas}.py`, policies dans `backend/security/policies.yaml`, branchement dans `backend/agents/orchestrator/` |
| Brancher une page mock sur le réel | `frontend/todo.md` §3–§5 (mapping page par page + adaptateurs `frontend/src/api/adapters.ts`) |
| Remplacer le SLM par des outils (Semgrep…) | `docs/slm-vs-outils-analyse.md` (analyse + plan en 7 étapes) |
| Décisions/token manquants avant du backend réel | `FULLY-FUNCTIONAL.md` (racine) |
| Historique des vérifications pas à pas | `code-test/01` → `10` |

**Règle d'or du repo** : chaque changement livré se termine par
`pytest` + `ruff` verts côté backend et `typecheck` + `build` verts côté
frontend, et un vrai run de bout en bout quand le workflow est touché.

---

## 9. État au 2026-12-19 (résumé honnête)

- ✅ Workflow complet réel et vérifié (fixture **et** GitHub/SonarQube réels).
- ✅ Backend : 91 tests verts, ruff vert. Frontend : typecheck/build verts.
- ⚠️ 1 bug ouvert (`add_issue_comment` côté MCP GitHub) + 1 dette structurelle
  documentée (SLM lent — `docs/slm-vs-outils-analyse.md`).
- ⬜ Phases 10–13 du roadmap non commencées (CI/CD, webhook, hardening).
- 🔐 Aucun secret dans Git : `.env` et `data.md` sont gitignorés ;
  régénère tes tokens si tu les as partagés hors de ce repo.

*Document généré pour faciliter la reprise du projet par un tiers — à
mettre à jour à chaque jalon majeur.*
