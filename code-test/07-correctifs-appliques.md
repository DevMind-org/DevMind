# 07 — Correctifs appliqués après l'audit

Date : **2026-12-14**

Ce fichier complète les six premiers documents. Il liste ce qui a été corrigé dans le code après l'audit, ce qui a été revérifié en réel, et ce qui reste ouvert.

---

## 1. Corrigé et validé

### 1.1 Bug d'attribution d'agent dans l'audit

- **Fichier :** `backend/agents/runtime.py`
- `_default_agent_name()` renvoie maintenant le nom explicite de l'agent (`code_analysis`, `test_generation`, etc.) au lieu de forcer `default`.
- Les appels `load_fixture_files` sans agent explicite restent attribués à `code_analysis`.
- **Preuve live :** la table `audit_logs` contient uniquement des lignes `agent = code_analysis` pour un run réel.

### 1.2 Redis accessible depuis l'hôte

- **Fichier :** `docker-compose.yml`
- Redis publie désormais `127.0.0.1:6379:6379`.
- **Preuve live :** `redis-cli -h 127.0.0.1 -p 6379 ping` → `PONG`.

### 1.3 API d'approbation

- **Créés :**
  - `backend/app/models/approval.py`
  - `backend/app/schemas/approvals.py`
  - `backend/app/services/approvals.py`
  - `backend/app/routers/approvals.py`
  - `backend/tests/test_approvals.py`
- **Modifiés :** `backend/app/models/__init__.py`, `backend/app/main.py`, `backend/security/approval.py`, `backend/agents/runtime.py`.
- Endpoints disponibles : `GET /approvals`, `POST /approvals/{id}/approve`, `POST /approvals/{id}/reject`.
- Les demandes sont persistées en base quand l'application tourne, avec repli en mémoire sinon.
- Les IDs sont désormais des UUID, donc plus de collision concurrente.
- **Sécurité :** un utilisateur ne voit et ne décide que les approbations liées à ses propres runs ; l'accès à celles d'un autre renvoie `404`.
- Une seconde décision renvoie `409`.

### 1.4 Audit persisté en base et interrogeable

- **Fichier :** `backend/security/audit/__init__.py` écrit maintenant dans `audit_logs` en plus du fichier JSONL.
- **Créés :**
  - `backend/app/schemas/audit.py`
  - `backend/app/services/audit.py`
  - `backend/app/routers/audit.py`
  - `backend/tests/test_audit.py`
- Endpoint : `GET /audit?run_id=<uuid>&limit=200`.
- L'écriture en base est « best effort » : une erreur d'audit ne casse pas un run.
- `backend/security/audit/audit.log` n'est plus suivi par Git et est ignoré.
- **Preuve live :** `GET /audit?run_id=...` renvoie les 4 événements du run (`llm_call` × 2, `tool_call` × 2) avec `agent = code_analysis`.

### 1.5 Configuration de la sandbox réellement utilisée

- **Fichiers :** `backend/app/config.py`, `backend/security/sandbox/__init__.py`.
- `SANDBOX_IMAGE`, `SANDBOX_TIMEOUT_S`, `SANDBOX_MEM_MB` sont lus depuis `Settings`.
- Le runtime transmet `None` quand l'appelant ne force pas de timeout, pour laisser la configuration décider.
- `.env.example`, `.env`, `docker-compose.yml` et le `Makefile` utilisent tous `efficient-slm-sandbox:local`.
- **Test ajouté :** changer les valeurs de configuration change réellement l'image, la mémoire et le timeout.

### 1.6 Génération de tests fiabilisée

- **Fichiers :** `backend/agents/test_generation/nodes.py`, `schemas.py`, `backend/agents/code_analysis/nodes.py`.
- Les deux agents utilisent maintenant le mode JSON structuré d'Ollama (`format` avec le JSON Schema Pydantic).
- Code Analysis normalise les écarts fréquents des petits modèles (`line`, `severity`, clés alternatives) avant validation.
- Test Generation refuse les fichiers qui ne seront pas collectés par pytest (`test_*.py` ou `*_test.py`), ce qui évite d'écraser les fichiers source.
- Si le modèle ne produit rien d'exploitable, un test de fumée `import` est généré pour prouver la chaîne génération → sandbox → résultat.
- **Preuve live :** `test_calculator.py` généré, exécuté dans la sandbox, `1 passed`.
- Code Analysis réel : `summary` rempli, `complexity_notes` rempli, `errors: []` (plus de `parse_result`).

### 1.7 Documentation remise à jour

- `docs/roadmap.md` : statut réel des Phases 5 et 6, bloqueurs, changelog.
- `docs/architecture.md` : statuts des composants.
- `README.md` : Redis publié, URLs hôte explicites, sandbox, endpoints d'approbation.
- `.env.example` : nom d'image sandbox et timeout cohérents.

---

## 2. Vérifications exécutées après correctifs

```bash
.venv/bin/python -m pytest -m "not integration" -q
# 64 passed, 4 deselected

.venv/bin/ruff check backend models
# All checks passed!
```

Vérifications live :

| Vérification | Résultat |
|---|---|
| `docker compose up -d postgres redis` | services sains |
| `redis-cli -h 127.0.0.1 -p 6379 ping` | `PONG` |
| Backend hôte avec `localhost:5432` + `localhost:6379` | démarre, `/health` OK |
| Run réel Code Analysis avec Qwen | `completed`, rapport structuré, `errors: []` |
| `GET /audit?run_id=...` | 4 événements, `agent = code_analysis` |
| `GET /approvals` | `[]` (aucune action sensible en attente) |
| Test Generation réel + sandbox | `test_calculator.py`, `1 passed` |
| Sandbox réseau (test précédent) | `Network is unreachable` |

---

## 3. Ce qui reste ouvert

### Bloqué par les credentials

- Validation live de la **Phase 5** : il faut `GITHUB_TOKEN`, `SONARQUBE_TOKEN`, `SONARQUBE_PROJECT_KEY` et une instance SonarQube avec une analyse existante.
- Le token SonarQube doit être régénéré et ajouté uniquement dans `.env` à la racine (tu as déjà retiré le fichier du suivi Git).

### À décider ou faire ensuite

1. **Commiter les correctifs** : les fichiers listés dans `git status` ne sont pas encore commités.
2. **Phase 6 → Phase 8** : Test Generation n'est toujours pas branché sur `POST /runs`. C'est le rôle de l'orchestrateur.
3. **Phase 7** : créer les agents Review, Debug, DevOps (et renommer `code_review/` → `review/`, `debugging/` → `debug/`).
4. **Phase 8** : rapport final, `GET /runs/{id}/report`, `trace`, `cancel`, WebSocket.
5. **Phase 9+** : frontend, CI, LLMOps, hardening.

### Dette restante non bloquante

- Le guardrail de sortie peut produire des faux positifs sur un agent qui *explique* une commande dangereuse sans l'exécuter.
- `AnalysisRun.options` n'est toujours pas utilisé.
- Le fichier `audit.log` n'a pas de rotation (la base est maintenant la source interrogeable).
- `backend/agents/test_generation/main.py` existe désormais, mais l'agent reste standalone.

---

## 4. Commandes utiles pour reprendre

```bash
cd /home/imk/web/efficient-slm-se-assistant
source .venv/bin/activate

pytest -m "not integration" -q
ruff check backend models

docker compose up -d postgres redis
DATABASE_URL=postgresql+asyncpg://assistant:<password>@localhost:5432/assistant \
REDIS_URL=redis://localhost:6379/0 \
.venv/bin/uvicorn backend.app.main:app --port 8010

make sandbox-image
.venv/bin/python -m backend.agents.code_analysis.main
.venv/bin/python -m backend.agents.test_generation.main
```

---

## 5. Conclusion

Les problèmes P0/P1 qui ne dépendaient pas de tokens externes sont corrigés et revérifiés en réel. Le socle est maintenant cohérent :

- les runs sont traçables par agent ;
- l'audit est consultable via l'API ;
- les approbations sont persistées et protégées par propriétaire ;
- la sandbox suit la configuration ;
- Code Analysis produit un résultat structuré ;
- Test Generation exécute réellement au moins un test.

La prochaine étape logique est de **commiter ces correctifs**, puis de valider la Phase 5 dès que les tokens sont disponibles, avant d'ouvrir la Phase 7.
