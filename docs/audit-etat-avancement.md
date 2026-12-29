# Audit d'avancement — Ce qui fonctionne, ce qui ne fonctionne pas, et comment le régler

> **Date :** 2026-12-29 · **Branche auditée :** `frontend-integration` (`bb9d564`)
> **Méthode :** audit basé sur le code réel **et** des exécutions fraîches
> (tests, services, base) menées le jour même — pas seulement la lecture
> du roadmap. Aucun secret n'est reproduit dans ce document.
> **Documents liés :** `docs/bader-codex.md` (handover),
> `docs/codex-roadmap.md` (database → backend → frontend),
> `docs/slm-vs-outils-analyse.md` (SLM vs outils), `FULLY-FUNCTIONAL.md`,
> `code-test/01` → `10` (journaux détaillés par phase).

---

## 0. Verdict en 30 secondes

Le projet est **réellement fonctionnel sur son cœur** : un run complet
(login → projet → pipeline multi-agents → sandbox → approbation →
rapport) a été exécuté de bout en bout, en fixture **et** sur un vrai
repo GitHub avec SonarQube réel. Les tests automatisés sont verts
aujourd'hui même (**91 passed**, ruff vert, typecheck/build frontend verts).

Ce qui le rend « pas encore académique » n'est pas le workflow — c'est
**la fiabilité et la crédibilité des résultats** :

1. le SLM fait des tâches qu'il fait mal (détecter, mesurer) → lent,
   non reproductible, fragile sur la forme ;
2. une partie de l'UI affiche encore des données **mock** (assumé et
   étiqueté, mais présent) ;
3. deux bugs/impasses techniques documentés (`add_issue_comment` MCP,
   découplage SonarQube) ;
4. des dettes d'ingénierie classiques (pas de CI, pas de migrations
   formalisées, spells de setup fragiles) qui ne bloquent pas la démo
   mais bloquent le passage « projet académique solide ».

La bonne nouvelle : **aucun de ces problèmes n'exige de réécrire le
système.** Chacun a une méthode faisable compatible avec l'existant —
c'est l'objet des §4 et §5.

---

## 1. Ce qui fonctionne (vérifié)

### 1.1 Backend — le cœur est réel

| Composant | État | Preuve |
|---|---|---|
| Auth (register/login JWT) | ✅ réel | Tests + register/login de contrôle `201`/`200` sur les credentials actuels |
| Projets (CRUD scopé propriétaire) | ✅ réel | `GET/POST /projects`, masquage `404` pour autrui (testé) |
| Runs + orchestrateur complet | ✅ réel | Pipeline ingestion→analyse→review→tests→debug→quality→DevOps→documentation→rapport ; 157 `agent_steps` persistées en base |
| Rapport final JSON + Markdown | ✅ réel | `GET /runs/{id}/report`, `.md` ; `409` tant qu'il n'existe pas |
| Annulation de run | ✅ réel | `POST /runs/{run_id}/cancel`, vérifiée par test |
| Pause/reprise sur approbation | ✅ réel | Checkpoint LangGraph, approbation consommée une fois, rejet = annulation |
| WebSocket live | ✅ réel | `WS /runs/{id}/events`, relais Redis, auth par header ou `access_token` ; 42–45 événements reçus sur les runs réels |
| `GET /runs/{id}/trace` | ✅ réel | Étapes persistées scopées propriétaire (testé) |
| Audit en base | ✅ réel | Table `audit_logs`, `GET /audit?run_id=` par agent |
| Approbations persistées | ✅ réel | Table `approvals`, API liste/approve/reject scopée propriétaire |

Données en base au jour de l'audit : 12 utilisateurs, 13 projets,
14 runs (12 `completed`, 2 `approval_required`), 157 étapes, 8 approvals.
Ce ne sont pas des données de démo : ce sont de vrais runs exécutés.

### 1.2 Agents & outils réels

- **Code Analysis** : JSON structuré Ollama + normalisation défensive
  (le modèle sort souvent des clés approximatives — rattrapées avant
  validation Pydantic).
- **Test Generation** : filtre strict « fichiers que pytest collecte »
  (`test_*.py`/`*_test.py`), refus d'écraser les sources, fallback
  smoke-test importable si le modèle ne produit rien.
- **Sandbox** : exécution isolée Docker, **réseau coupé** (vérifié),
  timeouts/mémoire/image pilotés par la configuration.
- **Debug** : suggestions seulement (jamais appliquées au repo réel),
  boucle bornée (max 2) avec re-vérification sandbox.
- **Review / DevOps / Documentation** : résultats typés, JSON schema
  Ollama, parsing tolérant, repli propre sur sortie inexploitable.
- **Sécurité** : policies par agent (outils/modèles allow-listés),
  redaction des secrets, guardrails de prompt, audit de chaque appel
  LLM/outils.

### 1.3 Intégrations externes réelles

- **GitHub** : ingestion par MCP en lecture (arborescence, fichiers,
  issues, PRs, workflows — ouverts dans les policies). Run réel validé :
  `report.source == "github"` sur
  `mohamediliasskaddar/efficient-slm-se-assistant`.
- **SonarQube** : lecture seule (quality gate, mesures, issues, hotspots)
  via MCP, avec le token utilisateur (`SONARQUBE_TOKEN`, lecture seule,
  moindre privilège). Quality gate réel récupéré : `status: OK`.
  ⚠️ Instance **hors ligne au moment de cet audit** (à redémarrer côté
  utilisateur — elle tourne hors de ce repo).
- **Ollama** : `qwen2.5-coder:7b` (+ `phi4-mini:latest` autorisé) joignable
  localement, modèles présents.

### 1.4 Frontend

- **Réel** : Login/Register, Projects (+ création fixture / URL GitHub),
  Dashboard (projets réels), Agents → AgentRun (graphe live WebSocket,
  Cancel, approbations), Analysis/Issues/Security/Tests/Review/LLMOps
  alimentés par le dernier rapport réel quand il existe (badge
  « Live data »), sinon mock étiqueté « Demo data ».
- **Build** : `tsc` strict vert, `vite build` vert, image Docker
  (nginx) servie sur `:5173`.
- **Types API** générés depuis l'OpenAPI (`npm run gen:api`) — le
  frontend ne peut pas diverger silencieusement du backend.

### 1.5 Tests automatisés (exécutés aujourd'hui)

```
.venv/bin/python -m pytest -m "not integration" -q
→ 91 passed, 4 deselected, 1 warning (dépréciation LangGraph, cosmétique)

.venv/bin/ruff check backend models
→ All checks passed!

cd frontend && npm run typecheck   # OK
cd frontend && npm run build       # OK (warning chunk >500kB, recharts)
```

Couverture par domaine : auth, projets, runs + orchestrateur complet
mocké (rapport partiel en cas d'échec, routage debug, pause/reprise/
rejet), les 6 agents à LLM mocké, sandbox, sécurité, approvals API,
audit API, WebSocket + trace. Les 4 tests `integration` (MCP live)
sont *deselected* sans `RUN_MCP_INTEGRATION=1` + tokens.

---

## 2. Ce qui ne fonctionne pas (ou pas complètement)

### 2.1 Pagination des pages encore mockées (assumé, mais visible)

| Page | Raison | Impact utilisateur |
|---|---|---|
| Models / ModelDetail | Aucun catalogue backend ; paramètres SLM = domaine de l'auteur | Métriques inventées (latence, scores) présentées comme démo |
| Evaluation | Aucun pipeline d'évaluation branché ; domaine de l'auteur | Écrans entiers en données fictives |
| CICD | Pipelines Actions lisibles via MCP… mais pas d'endpoint backend | Historique fictif |
| PullRequests | Idem (outils MCP déjà allow-listés) | PRs fictives |
| Infrastructure | Aucune définition métier fournie | Contenu en dur |
| Settings | Aucune persistance des réglages | Les toggles ne sauvegardent rien |
| Notifications / GlobalSearch / Topbar | Pas de source backend dérivée | Compteurs fictifs |

→ **Méthode faisable :** roadmap `docs/codex-roadmap.md` (Phase A
schémas → B endpoints → C pages), dans cet ordre, sans toucher aux
paramètres SLM/évaluation de l'auteur.

### 2.2 Le SLM fait le travail des mauvais outils (problème n°1)

Constats mesurés sur les runs réels :

- un run complet prend **8 à 15 minutes** ;
- la génération de tests dépend d'un coup de chance textuel
  (déjà vu : 0 fichier exploitable du premier coup → fallback ajouté) ;
- un appel *documentation* a **timeout** sur un run réel ;
- deux runs sur le même code ne donnent pas les mêmes findings
  (**non reproductible**, donc non mesurable, donc non défendable
  en soutenance académique).

→ **Méthode faisable (recommandée, détaillée dans
`docs/slm-vs-outils-analyse.md`)** : inverser les rôles.

- **Outils déterministes** (Semgrep, SonarQube, ruff/complexité,
  pytest+coverage) **détectent, mesurent, exécutent** — secondes,
  reproductibles, vérifiables.
- **Backend** normalise : parsing, déduplication par fingerprint
  (`source|règle|fichier|ligne`), classification par règles,
  priorisation.
- **SLM borné** : seulement expliquer les findings retenus
  (top-N), suggérer des correctifs vérifiés en sandbox, rédiger
  review/documentation. Cache par fingerprint : le même finding
  n'est jamais réexpliqué. Si le SLM timeout, le finding reste
  affiché sans explication — le run ne devient plus `partial` pour ça.

Migration compatible (aucune réécriture) : format de finding commun
→ Semgrep lecture seule → normalisation → explication bornée →
tickets depuis les findings. Critère de succès proposé dans le
document lié : analyse **< 2 minutes** hors génération de tests,
findings 100 % traçables à une règle d'outil.

### 2.3 Bug ouvert : écriture GitHub `add_issue_comment`

Sur le run réel du 2026-12-19, l'action approuvée échoue avec :

```
MCP tool was not discovered on github: add_issue_comment
```

→ **Méthode faisable :** lister les outils réellement exposés par le
serveur MCP GitHub configuré (toolsets de `GITHUB_TOOLSETS`), aligner
le nom appelé (`frontend/todo.md` §9.2bis), ajouter un test avec faux
client MCP qui reproduit la découverte, puis revalider sur un repo de
test. L'erreur est aujourd'hui consignée dans le rapport — aucun
risque de perte silencieuse.

### 2.4 SonarQube : dépendance externe non versionnée

L'instance SonarQube (projet `slm-assistant-demo`, quality gate `OK`)
tourne **hors de ce repo** et était hors ligne le jour de l'audit.

→ **Méthode faisable :** documenter le démarrage de l'instance dans
le setup (§5 ci-dessous), ou ajouter un service `sonarqube` optionnel
au compose (profil séparé pour ne pas alourdir le démarrage par
défaut). Le mode dégradé actuel (rapport `partial` avec
`quality_gate: unavailable` explicite) est déjà le bon comportement —
il faut juste le rendre **reproductible** pour un cloneur.

### 2.5 Ingestion « projet local » limitée à la fixture

Un projet créé sans URL est analysé depuis le dossier fixture fixe
(`backend/tests/fixtures/sample-project/`). Il n'y a pas (encore) de
choix libre du dossier ni d'upload.

→ **Méthode faisable (décision à prendre, `FULLY-FUNCTIONAL.md` §3) :**
upload d'archive `.zip` dans l'UI → décompression bornée côté backend
→ ingestion comme la fixture. Évite d'exposer le disque du serveur et
reste testable en CI. Alternative « chemin allow-listé » plus simple
mais moins propre académiquement.

### 2.6 Dettes d'ingénierie (non bloquantes, mais « académiquement » visibles)

| Dette | Impact | Méthode faisable |
|---|---|---|
| Pas de CI (`.github/workflows`) dans le repo | Un cloneur ne sait pas si le code est vert ; pas de garde-fou | Phase 10 du roadmap : `ci.yml` (ruff + pytest), `frontend` (typecheck+build) — **1 journée, effet immédiat en soutenance** |
| Migrations DB par `create_all` (pas d'Alembic) | Schéma qui évolue à la main, rebuild de base nécessaire | Introduire Alembic **avant** d'ajouter les tables de la roadmap A ; seeds dev seulement |
| Setup fragile (variables par ligne, `@postgres` vs `localhost`, mot de passe `@` non encodé, `OLLAMA_BASE_URL` Docker vs hôte) | Chaque nouvel arrivant perd 30 min + risque d'erreur silencieuse | Déjà documenté (`code-test/quickstart.md`, §5) ; à terme : script `make setup` qui génère `.env` + vérifie les URLs |
| Racine du repo encombrée (anciens dossiers Figma, `frontend-legacy/`, archives) | Première impression confuse pour un jury/cloneur | Nettoyage + README « où est quoi » (déjà amorcé dans `bader-codex.md`) ; garder `frontend-legacy/` gitignoré en artifacts |
| Token WebSocket en query string (`access_token`) | Acceptable en dev local, pas en production | Ticket court éphémère (Phase 12) |
| Chunk JS > 500 kB (recharts) | Cosmétique | Code-splitting `React.lazy` sur les pages graphiques |
| Warning LangGraph `allowed_objects` | Cosmétique | Mettre à jour la dépendance quand dispo |

### 2.7 Ce qui n'a pas été testé / n'existe pas encore

- Phase 10 : CI du projet, workflow PR automatique, webhook GitHub signé.
- Phase 11 complète : LLMOps par appel (traces partielles seulement).
- Phase 12 : hardening production (HTTPS, refresh tokens, rate-limit…).
- Tests E2E navigateur automatisés (Playwright) : aujourd'hui la
  validation UI passe par typecheck/build + scénarios manuels rejoués
  en script (`code-test/06`, `10`).

---

## 3. État d'avancement par phase (résumé exécutif)

| Phase | Intitulé | État |
|---|---|---|
| 0–4 | Socle, Ollama, analyse, sécurité | ✅ terminé et testé |
| 5 | MCP GitHub + SonarQube | 🟡 code complet, **validé en réel sur 1 repo** ; bug d'écriture restant (§2.3) |
| 6 | Sandbox + génération de tests | ✅ (avec fallback nécessaire — voir §2.2) |
| 7/7b | Review, Debug, DevOps, Documentation | ✅ |
| 8 | Orchestrateur, rapport, cancel, approbations | ✅ |
| 9 | Dashboard + WebSocket | ✅ puis **remplacé** par le mock intégré (hybride) |
| 9bis | Intégration frontend mock | ✅ branché sur le workflow réel ; reste 🟡 sur les pages §2.1 |
| 10 | CI/CD + webhook | ❌ à faire (recommandé en premier, §4) |
| 11 | LLMOps | 🟡 trace livré, métriques à finir |
| 12–13 | Hardening / production | ❌ |

Estimation honnête : **le workflow académique démontrable est là** ;
il manque la couche « résultats crédibles et reproductibles »
(outils déterministes, §2.2) et la couche « projet présentable »
(CI, pages réelles, setup reproductible).

---

## 4. Plan d'action recommandé (dans l'ordre, faisabilité en tête)

### Étape 1 — CI du repo (effort : faible, impact : élevé)

`.github/workflows/ci.yml` : ruff + pytest (backend), typecheck +
build (frontend). Badge dans le README. C'est le signal « projet
académique » le moins cher à obtenir.

### Étape 2 — Outils déterministes en tête de pipeline

1. Format `Finding` commun + écriture en base (schéma A1 de la roadmap).
2. Semgrep dans l'image sandbox (règles sobres), sortie JSON parsée.
3. Normalisation/déduplication/classification **sans SLM** — testable
   unitairement, déterministe.
4. SLM limité aux explications top-N (cache par fingerprint).
5. Mesure avant/après sur fixture + repo réel ; publier les chiffres
   dans le rapport de soutenance (durée, nb d'appels SLM, faux positifs).

### Étape 3 — Corriger `add_issue_comment`

Lister les outils MCP GitHub réellement exposés, aligner l'appel,
test unitaire avec faux client, revalidation sur repo de test
(issue créée pour de vrai, puis fermée).

### Étape 4 — Pages restantes (roadmap C)

CI/CD, PullRequests, Repository via endpoints MCP lecture seule ;
LLMOps par agrégats réels ; Models = tags Ollama réels (métriques
d'évaluation : domaine de l'auteur, inchangées jusque-là).

### Étapes 5+ — Ingestion locale réelle (upload zip), Alembic,
webhook Phase 10, hardening Phase 12 — dans cet ordre, seulement
quand 1–4 sont verts en réel.

---

## 5. Setup reproductible (rappel condensé)

Détail complet : `docs/bader-codex.md` §7 et `code-test/quickstart.md`.

```bash
git clone https://github.com/mohamediliasskaddar/DevMind.git
cd DevMind && git switch frontend-integration

cp .env.example .env
# POSTGRES_PASSWORD == mot de passe dans DATABASE_URL (encodé %XX si spécial,
# ex. @ → %40) ; JWT_SECRET ≥ 32 caractères (openssl rand -hex 32).

docker compose up -d postgres redis
# backend hôte (recommandé : sandbox + MCP fonctionnent)
DATABASE_URL=postgresql+asyncpg://assistant:<mdp-encodé>@localhost:5432/assistant \
REDIS_URL=redis://localhost:6379/0 \
OLLAMA_BASE_URL=http://localhost:11434 \
.venv/bin/uvicorn backend.app.main:app --port 8000 --reload

docker compose up -d --no-deps frontend     # http://localhost:5173
make sandbox-image                          # une fois
curl http://localhost:8000/health           # {"status":"ok"}
```

---

## 6. Conclusion

Le projet n'est **pas un prototype jetable** : le workflow est réel,
testé, et a survécu à de vrais runs GitHub/SonarQube. Il n'est pas
encore « académique » au sens strict, pour trois raisons précises et
corrigeables : (1) le SLM y fait un travail qu'il fait mal — les
outils déterministes doivent prendre la détection, le SLM garde
l'explication ; (2) une fraction de l'UI reste de la démo étiquetée,
à brancher dans l'ordre database→backend→frontend ; (3) l'ingénierie
de surface (CI, migrations, setup reproductible) n'a pas encore le
niveau de polish d'un projet livrable.

Rien de tout cela n'exige de recommencer. Chaque étape du §4 est
indépendante, mesurable, et laisse le système plus crédible qu'avant.
