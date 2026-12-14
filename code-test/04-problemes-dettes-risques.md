# 04 — Problèmes, dettes et risques

Classement :

- **P0** : à traiter avant de continuer, sinon perte de travail ou faille réelle.
- **P1** : à traiter avant de déclarer une phase terminée.
- **P2** : amélioration / dette normale pour la suite.

Chaque point indique la preuve, l'impact et le correctif recommandé.

---

## P0 — Bloquants immédiats

### P0-1. Un token SonarQube est versionné dans Git

**Fichier :** `backend/mcp/sonarqube/.env`

**Preuve :**

```bash
git ls-files backend/mcp/sonarqube/.env
# backend/mcp/sonarqube/.env
```

Le fichier est bien présent dans `.gitignore`, mais il a été ajouté **avant** l'ajout de la règle. `.gitignore` n'ignore pas un fichier déjà suivi par Git. Il a été introduit dans les commits `1b37db3` et `5acc44f`, donc le token est aussi dans l'historique.

**Impact :** si le dépôt est publié ou partagé, le token est exposé. Même si SonarQube est local, c'est une mauvaise pratique et un point de sécurité noté.

**Correctif :**

1. **Révoquer / régénérer le token SonarQube** immédiatement.
2. Retirer le fichier du suivi sans le supprimer du disque :

```bash
git rm --cached backend/mcp/sonarqube/.env
```

3. Vérifier que `.gitignore` contient déjà la règle (oui : `/backend/mcp/sonarqube/.env`).
4. Si le dépôt a déjà été poussé, nettoyer l'historique (`git filter-repo`) ou considérer le token comme compromis.
5. Documenter que les tokens passent uniquement par `.env` à la racine, jamais par un `.env` de sous-dossier.

---

### P0-2. Redis n'est pas accessible depuis l'hôte, alors que le README le suppose

**Fichiers :** `docker-compose.yml`, `README.md`.

**Preuve :** le service `redis` n'a pas de section `ports`. Seul PostgreSQL publie `127.0.0.1:5432`.

```yaml
redis:
  image: redis:7.4.2-alpine
  command: ["redis-server", "--appendonly", "yes"]
  # pas de ports:
```

Or le README dit :

> « use Compose only for PostgreSQL and Redis » puis « Start the backend from the host with: `.venv/bin/uvicorn ...` »

Avec `REDIS_URL=redis://redis:6379/0`, un backend hôte ne résout pas le nom `redis`. Avec `redis://localhost:6379/0`, le port n'est pas publié. **Le workflow MCP recommandé est donc impossible en l'état.**

**Impact :** impossible de lancer le backend sur l'hôte pour utiliser GitHub/SonarQube MCP, alors que c'est le mode prévu (le backend Docker n'a pas le socket Docker, donc il ne peut pas lancer les serveurs MCP).

**Correctif recommandé :**

```yaml
redis:
  ports:
    - "127.0.0.1:6379:6379"
```

Puis, pour le backend hôte :

```bash
DATABASE_URL=postgresql+asyncpg://assistant:<password>@localhost:5432/assistant \
REDIS_URL=redis://localhost:6379/0 \
.venv/bin/uvicorn backend.app.main:app --reload
```

**Alternative :** ajouter un profil Docker `host-backend` avec les ports, sans casser le mode « tout Docker ».

---

### P0-3. Le travail des Phases 5 et 6 n'est pas commité

**Preuve :** `git status --short` → 31 fichiers modifiés, 9 non suivis, dont :

```text
backend/agents/test_generation/*.py
backend/mcp/client.py
backend/tests/test_sandbox.py
backend/tests/test_test_generation.py
devops/sandbox/
```

**Impact :** un nettoyage, un `git checkout`, un changement de branche ou une manipulation d'agent peut faire perdre tout le travail Phase 5/6.

**Correctif :**

```bash
git add backend/agents/test_generation backend/mcp/client.py backend/mcp/test_client.py \
        backend/tests/test_sandbox.py backend/tests/test_test_generation.py \
        devops/sandbox backend/tests/test_security.py backend/tests/test_code_analysis.py \
        backend/tests/test_runs.py backend/agents/runtime.py backend/agents/state.py \
        backend/security backend/app backend/mcp docs README.md Makefile pyproject.toml \
        requirements.txt .env.example
git commit -m "feat: mcp client and sandbox test generation workflow"
```

Vérifier ensuite `git status` : il ne doit rester que les fichiers volontairement ignorés.

> Ne pas ajouter `backend/security/audit/audit.log` ni `backend/mcp/sonarqube/.env` au commit.

---

### P0-4. Les Phases 5 et 6 sont déclarées terminées alors qu'elles ne sont pas validées

**Preuve :**

- Phase 5 : aucun `GITHUB_TOKEN`, aucun `SONARQUBE_TOKEN`, conteneurs SonarQube arrêtés, première case du roadmap toujours décochée.
- Phase 6 : l'agent réel a généré 0 test ; il n'est pas branché sur l'API ; le test d'isolation réseau n'est pas dans la suite pytest.

**Impact :** le roadmap et l'état réel divergent. Si tu présentes le projet, tu ne peux pas encore démontrer ces deux phases.

**Correctif :** soit valider réellement (voir `05-prochaines-etapes.md`), soit remettre les cases concernées à `[ ]` et documenter l'état partiel. Ne pas laisser des cases cochées sans preuve.

---

## P1 — À corriger avant de déclarer une phase terminée

### P1-1. Les appels LLM sont audités avec le mauvais agent

**Fichier :** `backend/agents/runtime.py`

**Code actuel :**

```python
def _default_agent_name(name: str | None) -> str:
    if name == "load_fixture_files":
        return "code_analysis"
    return "default"
```

**Problème :** `call_llm(..., agent="code_analysis")` passe par cette fonction et devient `"default"`. Vérifié dans `audit.log` : les appels Code Analysis sont enregistrés avec `"agent":"default"`.

**Impact :**

- audit faux ;
- policy de modèle appliquée à `default` au lieu de l'agent réel ;
- impossible de filtrer correctement les traces par agent.

**Correctif :**

```python
def _default_agent_name(name: str | None) -> str:
    if name:
        return name
    return "default"
```

Puis adapter l'appel de `call_tool("load_fixture_files")` pour passer explicitement `agent="code_analysis"` (c'est déjà le cas dans `ingest_repo`).

**Test à ajouter :** vérifier que `call_llm(..., agent="code_analysis")` produit un événement d'audit avec `agent="code_analysis"`.

---

### P1-2. Les endpoints d'approbation n'existent pas

**Preuve :** `backend/app/main.py` n'inclut que `auth`, `health`, `llm`, `projects`, `runs`. Aucun fichier `backend/app/routers/approvals.py`. Aucun modèle `approvals` en base.

Pourtant `docs/roadmap.md` coche :

- `GET /approvals` ;
- `POST /approvals/{id}/approve|reject`.

**Impact :**

- une action sensible lève `ApprovalRequiredError` puis le run échoue ;
- aucun moyen de l'approuver via l'API ;
- le store est en mémoire, donc perdu au redémarrage ;
- la Phase 9 (boutons approve/reject) ne pourra pas se brancher.

**Correctif :**

- créer `backend/app/models/approval.py` ;
- créer `backend/app/services/approvals.py` ;
- créer `backend/app/routers/approvals.py` ;
- enregistrer le router dans `main.py` ;
- ajouter les tests : lister, approuver, rejeter, mauvais propriétaire.

Voir les chemins exacts dans `05-prochaines-etapes.md`.

---

### P1-3. L'audit n'est pas persisté en base et le fichier est suivi par Git

**Preuve :**

- `backend/app/models/audit_log.py` existe.
- `backend/security/audit/__init__.py` écrit dans `audit.log`.
- `git ls-files backend/security/audit/audit.log` → fichier suivi.
- Le fichier contient 88 lignes d'événements réels.

**Impact :**

- le modèle `AuditLog` et la table `audit_logs` sont inutilisés ;
- les logs ne sont pas interrogeables via l'API ;
- le fichier grossit sans rotation ;
- des extraits de prompts et de réponses sont versionnés.

**Correctif :**

1. Écrire aussi (ou uniquement) dans la table `audit_logs` via une session SQLAlchemy.
2. Garder le fichier JSONL comme log local de secours, mais l'ignorer :

```bash
git rm --cached backend/security/audit/audit.log
echo "backend/security/audit/audit.log" >> .gitignore
```

3. Ajouter `GET /audit` (prévu Phase 8/9).
4. Ajouter une rotation ou une limite de taille.

---

### P1-4. L'agent Test Generation ne génère aucun test avec le vrai modèle

**Preuve :** exécution réelle le 2026-12-14 :

```json
"generated_test_files": [],
"stdout": "\nno tests ran in 0.00s\n",
"latency_ms": 237051
```

**Causes probables :**

- le modèle entoure le JSON de Markdown ;
- le schéma demandé n'est pas assez contraint ;
- le prompt ne montre pas d'exemple ;
- le retry ne change pas assez la consigne ;
- le parsing ignore peut-être une structure légèrement différente.

**Impact :** la Phase 6 est censée démontrer « génère des tests (valides ou non), les exécute, renvoie pass/fail ». Ici, elle n'exécute rien.

**Correctif recommandé :**

1. Utiliser le mode structuré d'Ollama via `generate_json()` ou le paramètre `format` avec le JSON Schema de `TestGenerationPayload`.
2. Ajouter un exemple few-shot court dans le prompt.
3. Logger la réponse brute complète (redactée) quand le parsing échoue.
4. Normaliser les clés (`generated_tests`, `tests`, `files`) avant de rejeter.
5. Ajouter un test avec une réponse Qwen réelle (fencée) pour verrouiller le comportement.
6. Si le modèle ne produit toujours rien, accepter un fallback : générer un test trivial qui vérifie l'import du module, afin de prouver l'exécution sandbox.

---

### P1-5. L'agent Test Generation n'est pas branché sur l'API

**Preuve :** `backend/app/services/runs.py` importe uniquement `backend.agents.code_analysis.graph.build_graph`.

**Impact :** `POST /runs` ne lance jamais Test Generation. La Phase 6 n'est démontrable qu'en script.

**Correctif :** c'est le rôle de la Phase 8 (orchestrateur). En attendant, soit documenter clairement que c'est standalone, soit ajouter un mode `options={"agent": "test_generation"}` dans `POST /runs` (petit changement, mais à décider).

---

### P1-6. Les variables de configuration de la sandbox sont ignorées

**Fichiers :** `backend/security/sandbox/__init__.py`, `.env.example`, `docker-compose.yml`.

**Preuve :**

```python
SANDBOX_IMAGE = "efficient-slm-sandbox:local"
...
mem_limit="512m",
```

Alors que `.env.example` définit :

```text
SANDBOX_IMAGE=se-assistant-sandbox:latest
SANDBOX_TIMEOUT_S=60
SANDBOX_MEM_MB=512
```

**Impact :**

- l'image réellement utilisée n'est pas celle configurée ;
- impossible de changer les limites sans modifier le code ;
- un utilisateur qui build `se-assistant-sandbox:latest` obtient une erreur `image not found` au moment de l'exécution.

**Correctif :**

- lire `Settings` dans `run_in_sandbox` (ou passer les paramètres depuis le runtime) ;
- aligner `.env.example`, `Makefile` et le nom réel de l'image ;
- documenter la variable `SANDBOX_IMAGE`.

---

### P1-7. Le README et les instructions ne correspondent plus au code

**Exemples :**

| Document | Affirmation | Réalité |
|---|---|---|
| `docs/architecture.md` | « Security layer : not started », « LangGraph : not started » | Les deux existent. |
| `docs/architecture.md` | « MCP layer : client integration not started » | `backend/mcp/client.py` existe. |
| `.github/instructions/agents.instructions.md` | sample project dans `evaluation/benchmarks/sample-project/` | Il est dans `backend/tests/fixtures/sample-project/`. |
| `docs/roadmap.md` | Phases 5 et 6 cochées | Non validées live / génération vide. |
| `README.md` | backend hôte + Compose Redis | Redis non exposé. |

**Impact :** un nouvel arrivant (ou un agent) est induit en erreur.

**Correctif :** mettre à jour les statuts dans `docs/architecture.md` et le changelog du roadmap après chaque phase réellement validée. Ne pas cocher une case sans commande de vérification.

---

### P1-8. Le backend Docker ne peut pas exécuter MCP, et le backend hôte ne peut pas joindre Redis

C'est la combinaison de deux contraintes :

- les serveurs MCP sont lancés avec le CLI Docker de l'hôte ;
- le backend Docker n'a pas le socket Docker (volontaire, décision de sécurité).

Donc :

- backend Docker → API OK, Ollama OK (avec `host.docker.internal`), mais MCP impossible ;
- backend hôte → MCP possible, mais Redis non publié.

**Correctif :** publier Redis (P0-2), et documenter deux modes explicites :

1. **Mode API seule** : tout dans Docker.
2. **Mode MCP** : PostgreSQL + Redis dans Docker, backend sur l'hôte.

---

## P2 — Dettes et améliorations

### P2-1. Aucun frontend

`frontend/README.md` seulement. Phase 9.

### P2-2. Aucun workflow CI

Pas de `.github/workflows/`. Les tests ne tournent donc pas automatiquement sur PR. Phase 10.

### P2-3. Pas de rapport final, de trace, d'annulation ni de WebSocket

Endpoints prévus mais absents :

- `GET /runs/{id}/report`
- `GET /runs/{id}/trace`
- `POST /runs/{id}/cancel`
- `WS /runs/{id}/events`
- `GET /audit`

Phase 8/9.

### P2-4. Le test d'isolation sandbox n'est pas dans la suite automatisée

`backend/tests/test_sandbox.py` utilise un faux client Docker. Il vérifie les paramètres passés, pas l'isolation réelle. La preuve réseau a été faite manuellement.

**Correctif :** ajouter un test `integration` qui exécute réellement la sandbox si Docker est disponible, et le marquer comme tel.

### P2-5. Latence élevée du modèle

Observé :

- ~27 s pour une réponse courte Qwen ;
- ~237 s pour la génération de tests.

Ce n'est pas un bug, mais c'est un point à mesurer et optimiser en Partie 2 (quantization, prompt, batching).

### P2-6. Le blocage des commandes dangereuses peut produire des faux positifs

`validate_dangerous_output()` s'applique à **toute** sortie LLM. Un agent Review qui explique « cette commande `rm -rf` est dangereuse » sera bloqué, même si le modèle ne propose pas de l'exécuter.

**Correctif :** distinguer « mention » et « proposition d'exécution », ou n'appliquer le blocage qu'aux champs destinés à être exécutés (patch, commande sandbox).

### P2-7. Noms de dossiers d'agents incohérents

Existent :

```text
backend/agents/code_review/
backend/agents/debugging/
```

Prévus :

```text
backend/agents/review/
backend/agents/debug/
```

**Correctif :** renommer avant d'écrire la Phase 7, pour éviter d'éparpiller le code.

### P2-8. `policies.yaml` est incomplet pour les futurs agents

Il contient `default`, `code_analysis`, `test_generation`, `devops`. Il manque `review`, `debug`, `documentation`. À ajouter avec chaque agent.

### P2-9. Le store d'approbation n'est pas thread-safe pour les IDs

`ApprovalStore.create()` calcule `request_id = len(self._requests) + 1` **avant** de prendre le lock. Deux créations concurrentes peuvent produire le même ID.

**Correctif :** déplacer le calcul sous le lock, ou utiliser `uuid4()`.

### P2-10. `audit.log` n'a pas de rotation ni de verrou d'écriture

Plusieurs runs en parallèle peuvent écrire dans le même fichier. Les lignes sont petites, mais il n'y a aucune garantie formelle.

**Correctif :** passer par la base (P1-3) ou utiliser un logger avec verrou.

### P2-11. Les options de run sont ignorées

`AnalysisRun.options` existe, mais `create_run()` le fixe à `{}` et `execute_run()` ne le lit pas.

**Correctif :** à utiliser en Phase 8 pour choisir les agents, le modèle, le mode debug, etc.

### P2-12. Le code de test generation n'a pas de `main.py`

Code Analysis en a un. Test Generation non. Cela oblige à passer par un script inline.

**Correctif :** ajouter `backend/agents/test_generation/main.py` sur le même modèle.

### P2-13. `generate_json()` existe mais n'est pas utilisé par les agents

Le client Ollama sait produire du JSON structuré, mais Code Analysis et Test Generation utilisent encore `generate()` + parsing manuel. C'est la cause probable des résultats vides.

**Correctif :** migrer les agents vers `generate_json()` quand le schéma est stable.

---

## Tableau récapitulatif

| ID | Sévérité | Problème | Fichier(s) |
|---|---|---|---|
| P0-1 | P0 | Token SonarQube versionné | `backend/mcp/sonarqube/.env` |
| P0-2 | P0 | Redis non exposé à l'hôte | `docker-compose.yml` |
| P0-3 | P0 | Phases 5/6 non commitées | Git |
| P0-4 | P0 | Phases 5/6 déclarées finies sans validation | `docs/roadmap.md` |
| P1-1 | P1 | Agent d'audit toujours `default` | `backend/agents/runtime.py` |
| P1-2 | P1 | Pas d'API d'approbation | `backend/app/` |
| P1-3 | P1 | Audit non persisté en base + fichier suivi | `backend/security/audit/` |
| P1-4 | P1 | Test Generation ne génère rien | `backend/agents/test_generation/` |
| P1-5 | P1 | Test Generation non branché à `/runs` | `backend/app/services/runs.py` |
| P1-6 | P1 | Config sandbox ignorée | `backend/security/sandbox/` |
| P1-7 | P1 | Docs désynchronisées | `docs/`, `README.md`, `.github/` |
| P1-8 | P1 | Modes Docker/hôte incompatibles | `docker-compose.yml`, `README.md` |
| P2-1 | P2 | Frontend absent | `frontend/` |
| P2-2 | P2 | CI absente | `.github/workflows/` |
| P2-3 | P2 | Report/trace/cancel/WS absents | `backend/app/routers/` |
| P2-4 | P2 | Isolation sandbox non testée en CI | `backend/tests/test_sandbox.py` |
| P2-5 | P2 | Latence modèle élevée | Partie 2 |
| P2-6 | P2 | Faux positifs guardrail | `backend/security/guardrails/` |
| P2-7 | P2 | Noms de dossiers incohérents | `backend/agents/` |
| P2-8 | P2 | Policies futures absentes | `backend/security/policies.yaml` |
| P2-9 | P2 | IDs d'approbation non thread-safe | `backend/security/approval.py` |
| P2-10 | P2 | Audit sans rotation/verrou | `backend/security/audit/` |
| P2-11 | P2 | Options de run ignorées | `backend/app/services/runs.py` |
| P2-12 | P2 | Pas de `main.py` Test Generation | `backend/agents/test_generation/` |
| P2-13 | P2 | `generate_json()` non utilisé | `backend/agents/*/nodes.py` |
