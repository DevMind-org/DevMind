# Migration du frontend actuel vers le frontend mock (Figma) — TODO

> Rédigé le 2026-12-18 après lecture de `mock-frontend/src` (dont
> `src/data/mock/*`), du frontend actuel (`frontend/`) et des endpoints
> backend réels. **Ce fichier est un plan, pas une migration.**
> Aucun code n'a été modifié pour le produire.

---

## 1. Mon avis : oui, c'est une bonne idée — avec conditions

**Oui, garde le frontend mock comme nouvelle base visuelle**, parce qu'il est
nettement mieux structuré que le dashboard actuel (Phase 9, volontairement
minimal) :

- routing propre (`react-router`, layout avec sidebar/topbar, pages par route) ;
- pages déjà dessinées pour nos concepts : Dashboard, Projects, Repository,
  Analysis, Security, Tests, Agents + AgentRun, Issues, Review, PullRequests,
  CICD, Infrastructure, Models, Evaluation, LLMOps, Settings ;
- types TypeScript déjà écrits (`src/types/index.ts`) qui ressemblent beaucoup
  à nos objets backend (un `AgentRun` avec des `nodes`, des `Issue` avec
  file/line/severity, des `TestRun` avec logs…) ;
- un `AnalysisModal` qui simule le déroulé du pipeline étape par étape —
  parfait comme modèle visuel pour notre vrai suivi de run.

**Conditions pour que ça marche :**

1. **Ne pas viser 100 % fonctionnel.** Le mock contient des écrans pour des
   fonctionnalités backend qui n'existent pas (Models, Evaluation, pipelines
   CI/CD, PRs, Infrastructure, notifications…). On les laisse **en données
   mock**, étiquetées comme telles.
2. **Brancher uniquement le workflow déjà vérifié** : login réel → projets
   réels → lancer un run (SLM appelé via le backend) → suivi live →
   explication simple des résultats (analyse + tests + review issus du
   rapport réel) → approbations → rapport.
3. **Ne pas réécrire les pages mock.** La stratégie la moins risquée :
   garder les pages telles quelles et remplacer leur *source de données*
   par un adaptateur qui convertit les réponses API réelles vers les types
   du mock (`src/types/index.ts`). Les pages restent inchangées au début.
4. **Nettoyer le doublon à la racine du repo** (voir §2) avant de commencer,
   sinon on ne saura plus quelle copie modifier.

Ce que je **ne touche pas** (consigne utilisateur) :

- les paramètres/évaluation des SLM : `src/data/mock/models.ts`
  (`mockModels`, `mockEvaluations` — noms, quantisation, métriques…),
  les champs `model` de `src/data/mock/agents.ts`, et la section
  « AI Configuration » de Settings. Tu les modifieras toi-même plus tard.
- le backend, les prompts, les policies, la sandbox : la migration est
  100 % frontend + adaptateurs.

---

## 2. État des lieux (ce que j'ai lu)

### 2.1 Le mock (`mock-frontend/`)

- React 19, Vite 8, TypeScript 5.7, Tailwind CSS v4 (`@tailwindcss/vite`),
  `react-router` v8, `recharts`. Build actuel : `vite build` **sans**
  `tsc` (les erreurs de types ne bloquent pas le build — à corriger).
- `src/main.tsx` → `App.tsx` (`RouterProvider`) → `src/router/index.tsx`
  (24 routes, layout `AppLayout` avec `Sidebar` + `Topbar`).
- Données 100 % mock dans `src/data/mock/` :

  | Fichier | Contient | Consommé par |
  |---|---|---|
  | `projects.ts` | 4 projets fictifs (Java/TS/Go/Python) | Dashboard, Projects, ProjectOverview, Repository, Sidebar, Topbar, GlobalSearch |
  | `agents.ts` | 6 agents (noms de modèles fictifs) + `mockAgentRun` (graphe de nœuds façon LangGraph) | Agents, AgentRun |
  | `models.ts` | 4 modèles + évaluations | Models, ModelDetail, Evaluation |
  | `issues.ts` | findings type Sonar/Semgrep/AI | Analysis, Issues, Security, GlobalSearch |
  | `tests.ts` | test runs Maven fictifs + logs | Tests, TestRun |
  | `pipelines.ts` | pipelines CI/CD fictives | CICD |
  | `pullRequests.ts` | PRs fictives | PullRequests |
  | `llmops.ts` | runs LLM + séries tokens/latence (aléatoires !) | LLMOps |
  | `notifications.ts` | notifications fictives | Dashboard, Topbar |

- Login **100 % factice** : `sessionStorage.setItem('devmind_auth', '1')`
  après un `setTimeout`, garde dans `AppLayout`. Aucun appel API.
- `AnalysisModal` : exécution **simulée** (`setTimeout` en chaîne, textes en
  dur) — c'est exactement le genre d'écran à alimenter avec nos vrais
  événements WebSocket.
- Pages sans source mock externe : `Review` (diff + dimensions en dur dans le
  fichier), `Settings` (états locaux), `Infrastructure` (données en dur),
  `Projects/Connect` (formulaire visuel).

### 2.2 ⚠️ Doublon dangereux

Le même frontend Figma existe **aussi à la racine du repo** (`/src`,
`/index.html`, `/vite.config.ts`, `/package.json` racine — copie identique,
vérifié par `diff -rq`). Il faut choisir **une seule source canonique**
(je propose `mock-frontend/`) et supprimer/ignorer la copie racine, sinon
les modifications partiront dans tous les sens. À faire en toute première
étape, et à committer séparément.

### 2.3 Le frontend actuel (`frontend/`, Phase 9)

React 18, Vite 5, pas de router (navigation par hash maison), pas de Tailwind.
Il contient la seule chose précieuse à réutiliser : le **client API typé**
généré depuis l'OpenAPI (`src/api/client.ts`, `src/api/schema.d.ts`) et la
logique métier déjà vérifiée (login réel, création de run, WebSocket +
polling, rapport, approvals, audit). La migration doit **porter ce client
tel quel** dans le nouveau frontend, pas le réécrire.

### 2.4 Ce que le backend sait vraiment faire aujourd'hui

Endpoints réels (vérifiés dans `backend/app/routers/`) :

- Auth : `POST /auth/register`, `POST /auth/login`
- Projets : `GET/POST /projects`, `GET /projects/{id}`
- Runs : `POST /runs`, `GET /runs`, `GET /runs/{id}`,
  `GET /runs/{id}/report`, `GET /runs/{id}/report.md`,
  `POST /runs/{id}/cancel`, `WS /runs/{id}/events`
- Approvals : `GET /approvals`, `POST /approvals/{id}/approve|reject`
- Audit : `GET /audit?run_id=`
- Dev uniquement : `POST /llm/test`

Tables PostgreSQL : `users`, `projects`, `analysis_runs`, `agent_steps`,
`audit_logs`, `approvals`. **Il n'y a pas** de tables models, evaluations,
pipelines, pull_requests, issues (les findings vivent dans le JSON du
rapport), ni notifications — d'où les pages mockées ci-dessous.

---

## 3. Mapping page par page (cible)

Légende : ✅ réel · 🟡 hybride (réel si dispo, mock étiqueté sinon) ·
⬜ mock assumé (on ne touche pas aux données)

| Page mock | Route | Source réelle | État cible |
|---|---|---|---|
| Login | `/login` | `POST /auth/login` (+ register) | ✅ réel — remplacer `sessionStorage devmind_auth` par le vrai token |
| Dashboard | `/dashboard` | `GET /projects`, `GET /runs` (compteurs/statuts) | 🟡 hybride |
| Projects | `/projects` | `GET/POST /projects` | ✅ réel |
| ConnectRepository | `/projects/connect` | `POST /projects` (simplifié : nom + URL → mode fixture si vide) | ✅ réel (formulaire actuel conservé visuellement) |
| ProjectOverview | `/projects/:id` | projet réel + dernier run réel ; métriques (quality…) en mock | 🟡 hybride |
| Repository | `/projects/:id/repository` | infos projet réelles ; fichiers : mock (pas d'endpoint arbre de fichiers) | 🟡 hybride |
| Analysis | `/projects/:id/analysis` | findings du **dernier rapport** (`GET /runs/{id}/report`) | ✅ réel si un run existe, sinon mock étiqueté |
| Security | `/projects/:id/security` | sous-ensemble findings du rapport (severity/type) | 🟡 hybride |
| Tests | `/projects/:id/tests` | `report.tests` du dernier run | ✅ réel si run existe |
| TestRun | `/projects/:id/tests/:testRunId` | détail `report.tests` (logs/stdout, failing names) | ✅ réel si run existe |
| Agents | `/projects/:id/agents` | les 6 agents **en dur** (fiches) + bouton « Run pipeline » (`POST /runs`) | 🟡 hybride — ⚠️ ne pas toucher aux champs `model` de `mockAgents` |
| AgentRun | `/projects/:id/agents/:runId` | `GET /runs/{id}` + **WebSocket** + cancel + lien approvals + `POST /approvals/{id}/approve` | ✅ réel — c'est **la** page workflow, priorité n°1 |
| Issues | `/projects/:id/issues` | findings du dernier rapport | ✅ réel si run existe |
| Review | `/projects/:id/review` | `report.review` (verdict, commentaires) ; le diff reste mock | 🟡 hybride |
| PullRequests | `/projects/:id/pulls` | — | ⬜ mock (aucun backend PR en liste) |
| CICD | `/projects/:id/cicd` | — (les `agent_steps` pourraient un jour alimenter un faux pipeline) | ⬜ mock |
| Infrastructure | `/projects/:id/infrastructure` | — | ⬜ mock |
| Models / ModelDetail | `/models`, `/models/:id` | — | ⬜ mock **inchangé** (`mockModels` : tes paramètres SLM, tu y toucheras toi-même) |
| Evaluation | `/evaluation` | — | ⬜ mock **inchangé** (`mockEvaluations`) |
| LLMOps | `/llmops` | amorce possible : `report.step_usage` (agent, modèle, tokens, latence, prompt_version) + `GET /audit` ; ttft/coût absents → garder mock pour les graphes | 🟡 hybride léger |
| Settings | `/settings` | — (section AI Configuration = tes paramètres, ne pas câbler) | ⬜ mock |
| Notifications (Topbar), GlobalSearch | — | compteurs éventuels depuis runs/approvals ; sinon mock | ⬜ mock |
| `AnalysisModal` | (transversal) | brancher sur les **événements WebSocket réels** d'un run lancé | ✅ réel — remplace la simulation `setTimeout` |
| Approvals (à ajouter) | `/approvals` ou bloc dans AgentRun | `GET /approvals`, approve/reject | ✅ réel — le mock n'a pas de page dédiée : ajouter un lien/bandeau dans AgentRun au lieu d'une page complète (plus simple) |
| Audit (à ajouter si place) | `/audit` | `GET /audit` | 🟡 optionnel — le backend existe déjà ; page.hash actuelle à porter seulement si le temps le permet |

**« Explication simple » demandée** : sur Analysis/Issues, le champ
`aiExplanation` du mock n'a pas d'équivalent backend aujourd'hui. On peut le
remplir avec le `message` du finding (texte du SLM) — c'est déjà une
explication réelle, sans nouvel endpoint.

---

## 4. Adaptateurs de types (le cœur de la migration)

Créer `src/api/adapters.ts` qui convertit réel → types du mock, pour ne pas
réécrire les pages :

- `ProjectResponse` → mock `Project` : `id`, `name`, `repo` =
  `repo_url ?? "fixture"`, `lastAnalysis` = date du dernier run ;
  `quality/coverage/language/framework/technologies` = valeurs par défaut
  neutres ou mock étiqueté (le backend ne les connaît pas).
- `FinalReport.findings[]` → mock `Issue[]` : `file`, `line`, `severity`
  (mêmes valeurs), `title`/`description`/`aiExplanation` = `message`,
  `source` = `"AI Analysis"`, `category` = `"ai_finding"`.
- `FinalReport.tests` → mock `TestRun` : `passed/failed/generated_test_files`,
  `logs` = `[stdout]`, `failedTests` depuis `failing_test_names`,
  `aiGenerated = true`, `command = "pytest -q (sandbox)"`.
- `FinalReport.review` → page Review : verdict + commentaires tels quels.
- Événements WebSocket (`step_started`, … déjà émis par le backend) →
  `AgentNode[]` pour AgentRun et `Stage[]` pour AnalysisModal :
  un agent backend = un nœud, statut =
  `running|completed|failed|approval_required`.
- `FinalReport.step_usage[]` → lignes LLMOps (agent, model, promptVersion,
  input/outputTokens, latency) ; `ttft`/`cost` : laisser mock ou `—`.

Règle d'honnêteté : quand aucune donnée réelle n'existe (projet sans run),
les pages affichent le mock **avec un badge « Demo data »**, jamais présenté
comme réel.

---

## 5. Étapes de migration (dans l'ordre)

### Étape 0 — Nettoyage (avant tout code)
- [ ] Choisir `mock-frontend/` comme copie canonique ; supprimer la copie
      Figma à la racine (`src/`, `index.html`, `vite.config.ts` racine,
      `package.json` racine…) ou l'exclure explicitement.
- [ ] Taguer l'ancien frontend (`frontend/`) dans Git (`git tag legacy-frontend`)
      pour pouvoir y revenir ; ne pas le supprimer tout de suite.
- [ ] Vérifier que `git status` est propre avant de fusionner (le repo
      contient actuellement beaucoup de fichiers non suivis/dupliqués).

### Étape 1 — Fusion des scaffolds
- [ ] Remplacer le contenu de `frontend/` par la structure du mock
      (`src/`, `router`, `components`, `pages`, Tailwind v4, React 19,
      `react-router`, `recharts`) — ou faire du mock le nouveau `frontend/`
      et inverser les noms. Décider **un seul dossier** à la fin.
- [ ] Nettoyer `vite.config.ts` : retirer les plugins Figma
      (`figmaMakeKitPlugin`, sourcemap Figma, `.figma/make/site.json`),
      fixer le port à **5173** (notre `FRONTEND_ORIGIN`/CORS actuel),
      garder l'alias `@`.
- [ ] Restaurer la rigueur : `"build": "tsc -b && vite build"`,
      `typecheck` strict (le mock ne typecheck pas aujourd'hui : `vite build`
      seul masque les erreurs).
- [ ] Garder le `Dockerfile` nginx actuel en l'adaptant (Node 22,
      `VITE_API_BASE_URL=http://localhost:8000`, port 5173).

### Étape 2 — Couche API (portée de l'existant)
- [ ] Porter `frontend/src/api/client.ts` + régénérer `schema.d.ts`
      (`npm run gen:api` contre le backend :8000), inchangés fonctionnellement.
- [ ] Ajouter `src/api/adapters.ts` (§4) et un mini-store d'auth
      (token `localStorage`, comme l'actuel `App.tsx`).
- [ ] `VITE_API_BASE_URL` par défaut `http://localhost:8000` ; CORS déjà OK
      (`FRONTEND_ORIGIN=http://localhost:5173`).

### Étape 3 — Login réel
- [ ] Brancher `pages/Login` sur `client.login/register` (conserver le design) ;
      le garde de route lit le vrai JWT (plus de `devmind_auth`), bouton
      GitHub → soit supprimé, soit désactivé (pas d'OAuth backend).
- [ ] Gestion d'erreur « Cannot reach the API » portée de l'actuel.

### Étape 4 — Projets réels
- [ ] `Projects` + `ConnectRepository` + `Sidebar`/`Topbar`/`GlobalSearch`
      alimentés par `listProjects/createProject` via l'adaptateur ;
      l'ID réel (UUID) remplace `proj-1` dans les URLs — attention :
      les pages mock filtrent les données par `projectId` (`proj-1`) :
      l'adaptateur doit mapper l'UUID réel partout, ou les fallbacks mock
      filtrent sur l'UUID du projet réel quand il existe.
- [ ] `ProjectOverview`/`Repository` : infos réelles + dernier run ;
      métriques inconnues en mock étiqueté.

### Étape 5 — LE workflow (priorité absolue)
- [ ] Bouton « Run full pipeline » (page Agents ou ProjectOverview) →
      `POST /runs` → navigation vers `/projects/:id/agents/:runId(reel)`.
- [ ] `AgentRun` réel : statut (`GET /runs/{id}` + polling), **WebSocket**
      `WS /runs/{id}/events?access_token=…` → nœuds du graphe mis à jour en
      direct ; bouton Cancel (`POST /runs/{id}/cancel`) ; si
      `approval_required` : bandeau + boutons Approve/Reject
      (`GET /approvals` filtré sur ce run) ; à `completed` : lien « Voir le
      rapport » qui alimente les pages ci-dessous.
- [ ] `AnalysisModal` : même branchement WebSocket (les étapes visuelles
      existent déjà, on remplace les `setTimeout` par les événements réels).
- [ ] Critère de sortie identique à celui déjà vérifié en Phase 8/9 :
      run fixture complet, pause sur approbation, reprise, rapport
      `partial`/`completed` affichable.

### Étape 6 — Pages alimentées par le rapport
- [ ] Dernier run du projet (via `GET /runs?project_id=`) → adapter →
      `Analysis`, `Issues`, `Tests`, `TestRun`, `Review` (+ `Security` en
      sous-ensemble). Sans run : écran vide propre + badge démo si on
      affiche le mock.
- [ ] LLMOps : lignes réelles depuis `step_usage` du dernier rapport ;
      graphes tokens/latence : rester mock (les séries actuelles sont
      aléatoires, `Math.random()` dans `llmops.ts` — à étiqueter démo).

### Étape 7 — Ce qui reste mock (assumé, étiqueté)
- [ ] Models/ModelDetail, Evaluation, CICD, PullRequests, Infrastructure,
      Settings, Notifications : **aucun changement de données**.
      `data/mock/models.ts`, les `model:` de `data/mock/agents.ts` et les
      métriques d'évaluation restent tels quels (tu les modifieras toi-même).
- [ ] Ajouter un badge discret « Demo data » sur ces pages (ou un bandeau
      global quand le mode démo est actif).

### Étape 8 — Vérification & bascule
- [ ] `npm run typecheck && npm run build` verts ; `pytest` backend inchangé
      (aucun changement backend requis pour cette migration).
- [ ] Test manuel complet (même scénario que `code-test/quickstart.md` §3) :
      register → projet fixture → run → WebSocket live → approbation →
      rapport visible dans Analysis/Tests/Review.
- [ ] Reconstruire l'image Docker frontend, vérifier http://localhost:5173.
- [ ] Seulement ensuite : supprimer l'ancien `frontend/` minimal et la
      copie racine, mettre à jour `code-test/quickstart.md` et le README.

---

## 6. Risques et points d'attention

1. **Versions** : le mock est en React 19 / Vite 8 / TS 5.7, l'actuel en
   React 18 / Vite 5. La fusion impose de monter l'actuel (ou de rétrograder
   le mock — déconseillé). Prévoir une étape de correction de types.
2. **Plugins Figma** dans `vite.config.ts` : à retirer, sinon le build hors
   Figma casse (dépendance `.figma/make/site.json`, overlay d'erreurs, etc.).
3. **Dates/noms en dur** dans le mock (2024, `proj-1`, « Mohamed Developer »…) :
   l'adaptateur doit tout remplacer par les données réelles ; le reste doit
   être étiqueté démo pour ne pas tromper.
4. **Séries aléatoires** (`mockTokenUsageOverTime` avec `Math.random()`) :
   ne jamais les présenter comme des mesures LLMOps réelles.
5. **Token en query WebSocket** : déjà le comportement actuel (Phase 9) ;
   acceptable en dev local, à traiter en durcissement (Phase 12).
6. **Aucun nouvel endpoint backend n'est requis** pour le périmètre
   fonctionnel ci-dessus. Un futur `GET /runs/{id}/trace` (déjà prévu
   Phase 11) améliorerait AgentRun/LLMOps, mais ce n'est pas bloquant :
   les événements WebSocket + `step_usage` suffisent.

## 7. Hors périmètre (confirmé)

- Paramètres des SLM, fine-tuning, quantization, évaluations :
  `data/mock/models.ts`, `mockEvaluations`, champs `model` de
  `data/mock/agents.ts`, section AI de `Settings` — **inchangés**, tu t'en
  occuperas toi-même après que le workflow frontend soit branché.
- Nouvelles tables/colonnes PostgreSQL pour Models/Evaluations/Pipelines/PR :
  non requises tant que ces pages restent en mock étiqueté.

## 8. Conclusion

Bonne idée, à condition de la garder **cosmétique d'abord, fonctionnelle sur
le seul workflow déjà prouvé** : login réel, projets réels, run réel suivi en
direct (agents + approbations), résultats réels dans Analysis/Issues/Tests/
Review. Tout le reste du mock reste du mock — beau, présentable, et honnête
(badges « Demo data »). La migration est essentiellement un travail
d'adaptateurs de données et de branchement API, pas une réécriture de pages.

---

## 9. Roadmap « projet réaliste » — vérification de `data.md` (2026-12-19)

> Source vérifiée : `/data.md` à la racine du repo (credentials fournis par
> l'utilisateur). **Aucune valeur secrète n'est reproduite ici** — uniquement
> les noms de variables et les résultats de vérification.
> Référence complète des besoins : `FULLY-FUNCTIONAL.md` (racine).

### 9.1 Vérification des informations fournies

| Élément (nom `.env`) | Fourni dans `data.md` | Vérification (masquée) | Appliqué |
|---|---|---|---|
| `POSTGRES_PASSWORD` | ✅ | présent, longueur OK | ✅ `.env` mis à jour **et** instance existante réalignée (`ALTER USER`, aucune donnée perdue). ⚠️ Le mot de passe contient `@` : dans `DATABASE_URL` il est **encodé `%40`** (sinon l'URL est cassée et le backend ne démarre pas — vérifié en réel). |
| `JWT_SECRET` | ✅ | longueur ≥ 32 OK | ✅ `.env` mis à jour (les anciens tokens sont invalidés : re-login nécessaire). Register/login de contrôle : `201`/`200`. |
| `GITHUB_TOKEN` | ✅ | PAT fine-grained, appel `GET /user` → `200` | ✅ `.env` mis à jour |
| `SONARQUBE_TOKEN` ← « user-token » (`squ_…`) | ✅ | `GET /api/users/current` → `200` | ✅ `.env` mis à jour (token de **lecture**, least-privilege) |
| « global-analysis-token » (`sqa_…`) | ✅ reçu | format OK | ⬜ **Non utilisé** (trop large pour l'usage quotidien). À conserver hors `.env` du projet ; ne sert que si on déclenche des scans multi-projets. |
| « projetc-analysis-token » (`sqp_…`) | ✅ reçu | format OK | ⬜ Réservé : futur flux scan du projet (scanner). Pas encore câblé (`SONARQUBE_BOOTSTRAP_TOKEN` reste vide). |
| Modèles Ollama (`qwen2.5-coder:7b`, `phi4-mini:latest`) | ✅ déclarés présents | `GET /api/tags` → `200` | ✅ déjà les modèles des policies |
| Instance SonarQube (`SONARQUBE_URL`, défaut `localhost:9000`) | ✅ répond | `GET /api/system/status` → `200` | ✅ |
| **`SONARQUBE_PROJECT_KEY`** | ✅ confirmé par l'utilisateur : `slm-assistant-demo` | Projet visible, quality gate `OK` (`GET /api/qualitygates/project_status` → 200) | ✅ renseignée dans `.env`, backend redémarré |
| Repo GitHub de test | ✅ fourni (accès du token vérifié `200` sur les 4) | `mohamediliasskaddar/efficient-slm-se-assistant`, `UBU-CONV`, `face-recognition-pipline`, `portfolio-3d` | ✅ validation réelle faite sur `efficient-slm-se-assistant` (voir §9.2bis) |
| Décisions §3 de `FULLY-FUNCTIONAL.md` | ❌ non répondues | — | ⬜ Minimum requis : mode backend (hôte confirmé par l'usage), ingestion locale (fixture vs upload zip), modèle par défaut. |

Backend redémarré avec les nouveaux credentials et l'override hôte
(`DATABASE_URL@…@localhost:5432`, `OLLAMA_BASE_URL=http://localhost:11434`) :
`GET /health` → `{"status":"ok"}`. ⚠️ `data.md` lui-même contient des secrets
en clair : à supprimer/permettre uniquement en local, **ne jamais committer**.

### 9.2 Roadmap d'implémentation pour rendre le projet réaliste

Ordre strict — chaque étape se termine par une vérification avant la suivante.

1. **Clore les manques du §9.1** (utilisateur) : confirmer la
   `SONARQUBE_PROJECT_KEY` parmi les 3 projets listés + fournir l'URL du
   repo GitHub de test + répondre aux 3 décisions minimales
   (ingestion locale, modèle par défaut, Settings persistés ou non).
2. **Configurer** (nous) : `SONARQUBE_PROJECT_KEY` dans `.env`, redémarrage
   backend hôte (rappel : mot de passe URL-encodé `%40` dans `DATABASE_URL`),
   vérification `GET /health`.
3. ✅ **Validation GitHub réelle** (faite le 2026-12-19, voir §9.2bis) : créer le projet dans l'UI avec
   l'URL du repo de test → lancer un run → vérifier dans le rapport :
   `source == "github"`, fichiers réels du repo, quality gate SonarQube
   différent de `unavailable`. Si fallback fixture → lire
   `source_fallback_reason` dans le rapport pour diagnostiquer
   (token/permissions).
4. **Pages hybrides restantes** (nous, §4 de `FULLY-FUNCTIONAL.md`) :
   endpoints MCP simples scopés propriétaire pour **CI/CD**
   (`list_workflows`/`actions_list`), **Pull Requests**
   (`list_pull_requests`), **Repository** (`get_repository_tree`) ;
   agrégats LLMOps depuis `agent_steps`/`audit_logs` ; notifications
   dérivées des runs/approvals. Aucun nouvel endpoint sans test.
5. **Models réel** (nous, lecture seule) : `GET /models` depuis Ollama
   (`/api/tags`) branché sur la page Models — **sans toucher** aux
   paramètres/métriques de `data/mock/models.ts` ni aux `model:` de
   `data/mock/agents.ts` (domaine utilisateur, §7).
6. **Evaluation** : branchement uniquement quand l'utilisateur fournit
   jeux de données + métriques cibles (§4). D'ici là : mock assumé.
7. **Test E2E de validation finale** (nous) : scénario complet UI sur le
   vrai repo (login → projet GitHub réel → run → approbation → rapport
   réel GitHub+SonarQube+SLM) + suite `pytest` complète + build frontend.
8. **Nettoyage credentials** (utilisateur) : supprimer `data.md` du repo
   après application, tokens uniquement dans `.env` (déjà gitignoré) ;
   envisager la régénération du global-analysis-token s'il a circulé.

### 9.2bis Validation réelle effectuée (2026-12-19)

Après configuration (`SONARQUBE_PROJECT_KEY=slm-assistant-demo`, backend
redémarré), run complet lancé via l'API sur
`https://github.com/mohamediliasskaddar/efficient-slm-se-assistant` :

- `report.source == "github"`, aucun `source_fallback_reason` ;
- quality gate SonarQube **réel** récupéré : `status: OK`
  (`new_violations: 0`) ;
- pipeline complet en 19 étapes tracées, dont **debug déclenché**
  (tests générés en échec → 1 fix suggéré) et **documentation complétée** ;
- 45 événements WebSocket, pause sur approbation puis reprise après
  approve ;
- rapport `partial` pour une seule raison : l'écriture GitHub approuvée
  échoue avec « MCP tool was not discovered on github:
  `add_issue_comment` » — à investiguer (nom d'outil/toolsets du serveur
  MCP GitHub) ; enregistré comme erreur d'étape, rien n'est perdu.
  Les 4 repos du token répondent `200`.

### 9.3 Critère de sortie

Le projet est « réaliste » quand : un run lancé depuis l'UI sur le repo de
test produit un rapport `source="github"` avec quality gate SonarQube réel,
et qu'aucune page n'affiche de mock sans le badge « Demo data »
(cf. `FULLY-FUNCTIONAL.md` §6).
