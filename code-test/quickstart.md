# Quickstart — lancer le projet et tester l'UI

> Objectif : démarrer l'application, ouvrir le dashboard sur
> **http://localhost:5173**, et savoir quoi tester dans l'interface.
> Temps de démarrage : ~2 minutes si tout est déjà installé.

---

## 1. Prérequis (une seule fois)

| Outil | Vérification |
|---|---|
| Docker (+ Compose) | `docker --version` |
| Python 3.12 + dépendances | `source .venv/bin/activate` puis `pip install -r requirements.txt` si `.venv` n'existe pas |
| Ollama sur l'hôte, modèle `qwen2.5-coder:7b` | `curl http://localhost:11434/api/tags` — sinon `ollama pull qwen2.5-coder:7b` |
| Image sandbox (tests générés) | `make sandbox-image` (une fois) |

Configuration (une seule fois) :

```bash
cp .env.example .env
```

Puis dans `.env`, mets **le même mot de passe** pour `POSTGRES_PASSWORD` et
dans `DATABASE_URL`, et un secret JWT d'au moins 32 caractères
(`openssl rand -hex 32`) :

```dotenv
DATABASE_URL=postgresql+asyncpg://assistant:<mot-de-passe>@postgres:5432/assistant

DATABASE_URL=postgresql+asyncpg://assistant:replace-this-password@postgres:5432/assistant
POSTGRES_PASSWORD=replace-this-password

POSTGRES_PASSWORD=<mot-de-passe>
JWT_SECRET=<secret-aleatoire-32-caracteres-minimum>
```

Les tokens `GITHUB_TOKEN` / `SONARQUBE_TOKEN` sont **optionnels** : sans eux,
les runs utilisent le projet fixture local et le rapport est `partial`
(c'est normal, voir §5).

---

## 2. Lancer le projet

### Mode complet recommandé (backend hôte : sandbox + MCP fonctionnent)

Ouvre **trois terminaux** dans `/home/imk/web/efficient-slm-se-assistant` :

```bash
# Terminal 1 — PostgreSQL + Redis (Docker)
docker compose up -d postgres redis

# Terminal 2 — backend FastAPI sur l'hôte (port 8000)
source .venv/bin/activate
DATABASE_URL=postgresql+asyncpg://assistant:<mot-de-passe>@localhost:5432/assistant \
REDIS_URL=redis://localhost:6379/0 \
OLLAMA_BASE_URL=http://localhost:11434 \
.venv/bin/uvicorn backend.app.main:app --port 8000 --reload

# Terminal 3 — frontend (build de production servi par nginx)
docker compose up -d --no-deps frontend
```

> `--no-deps` empêche Compose de démarrer aussi le conteneur backend
> (conflit sur le port 8000 avec le backend hôte du terminal 2).

Vérification :

```bash
curl http://localhost:8000/health        # {"status":"ok"}
curl http://localhost:8000/docs          # documentation interactive de l'API
```

Puis ouvre **http://localhost:5173** dans le navigateur 🎉

### Mode simple « démo UI » (tout en Docker)

```bash
make up    # postgres + redis + backend + frontend
```

Ouvre http://localhost:5173. ⚠️ Le backend conteneur n'a pas accès au socket
Docker : la sandbox de tests et les MCP GitHub/SonarQube y sont indisponibles,
les runs seront donc en `partial`. Parfait pour juste découvrir l'interface,
pas pour tester le pipeline complet.

### Arrêter

```bash
docker compose down        # ou : make down (garde les données)
# + Ctrl+C dans le terminal du backend hôte
```

---

## 3. Tester l'UI pas à pas

Sur http://localhost:5173 :

1. **Register** : crée un compte (mot de passe ≥ 12 caractères), bouton
   « Register » puis « Create account » (tu es connecté automatiquement).
2. **Projects** : crée un projet (nom + URL optionnelle ; vide = mode fixture).
3. **New run** : clique « New run » sur le projet → la page du run s'ouvre.
4. **Pipeline en direct** : chaque agent passe de `pending` → `running` →
   `completed` grâce au WebSocket (repli polling si le socket tombe).
   Un run complet prend plusieurs minutes (appels LLM locaux).
5. **Approbation** (si le DevOps propose une action GitHub) : le run affiche
   « waiting for a human approval » → page **Approvals** → **Approve**
   (le run reprend) ou **Reject** (le run est annulé).
6. **Cancel** : bouton « Cancel run » sur la page du run (avant la fin).
7. **Report** : bouton « View report » — sections analyse, review, tests,
   correctifs, quality gate, DevOps, documentation, usage par étape ;
   export **Markdown** inclus. Avant la fin du run, la page indique
   « No report yet » (HTTP 409 côté API).
8. **Audit log** : page Audit, filtrable par run ID (depuis la page du run,
   bouton « Audit log for this run »).

Attendus réalistes sur le fixture : statut final `completed`, rapport
`partial` tant que `GITHUB_TOKEN` est absent (l'écriture GitHub approuvée
échoue proprement et est consignée dans les erreurs du rapport).

---

## 4. Tests automatisés

```bash
make test                                   # backend : pytest hors intégration (90 tests, sans Docker)
make lint                                   # ruff
cd frontend && npm run typecheck            # TypeScript strict
cd frontend && npm run build                # build production
cd frontend && npm run gen:api              # régénère les types depuis l'API (backend sur :8000)
```

---

## 5. Dépannage

| Symptôme | Cause probable / remède |
|---|---|
| Page blanche ou login en échec (CORS) | Le frontend Docker appelle `http://localhost:8000` : vérifie que le backend répond sur ce port (`curl localhost:8000/health`). Si l'API est ailleurs, reconstruis le frontend avec `VITE_API_BASE_URL`. |
| `port is already allocated` au démarrage du backend hôte | Le conteneur backend tourne déjà : `docker compose stop backend` (ou utilise `--no-deps frontend` comme au §2). |
| Le run reste bloqué / timeouts Ollama | Modèle absent ou PC chargé : `curl localhost:11434/api/tags`, `ollama pull qwen2.5-coder:7b`. |
| `code_analysis.analyze` échoue en quelques secondes, rapport « Ollama request timed out » | Le backend hôte utilise `OLLAMA_BASE_URL=http://host.docker.internal:11434` venu du `.env` (valeur Docker, non résolue sur l'hôte Linux). Ajoute `OLLAMA_BASE_URL=http://localhost:11434` devant la commande `uvicorn` hôte (comme au §2) — ne modifie pas le `.env`, qui sert au backend conteneur. |
| Rapport `partial`, tests à 0 | Image sandbox manquante : `make sandbox-image`. En mode tout-Docker (conteneur backend), c'est attendu. |
| Erreur d'authentification base de données | Mots de passe différents entre `POSTGRES_PASSWORD` et `DATABASE_URL` dans `.env`. Attention : changer le mot de passe dans `.env` ne change **pas** celui d'un volume PostgreSQL déjà initialisé. Réaligne la base sans perdre les données : `docker compose exec postgres psql -U assistant -d assistant -c "ALTER USER assistant PASSWORD '<password-du-.env>';"` (ou recrée le volume avec `docker compose down -v`, données perdues). |
| `socket.gaierror: Name or service not known` au démarrage du backend hôte | L'URL contient `@postgres:5432` : ce nom d'hôte n'existe que dans le réseau Docker. Depuis l'hôte, utilise `@localhost:5432`. Vérifie aussi que tu tapes les variables **dans la même commande** que `uvicorn` (une variable par ligne = rien n'est passé au processus). |
| « No report yet » | Normal avant la fin du run ; attends le statut `completed`. |

---

Voir aussi : `README.md` (section *How to run*), `frontend/README.md`,
et les documents `01` → `09` de ce dossier pour l'état détaillé par phase.
