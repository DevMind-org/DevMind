# code-test — état réel du projet et guide de test

> Dossier de diagnostic, pas de code de production.
> Audit réalisé le **2026-12-14** sur le dépôt `efficient-slm-se-assistant`.

## 1. Résumé en 30 secondes

Le projet est un assistant d'ingénierie logicielle basé sur des SLM locaux (Qwen / Phi via Ollama). La partie « workflow » (Partie 1 du roadmap) est **réellement avancée jusqu'à la Phase 6**, mais elle n'est pas terminée :

| Élément | État réel |
|---|---|
| Tests backend | ✅ `91 passed, 4 deselected` |
| Lint Ruff | ✅ `All checks passed` |
| API FastAPI + auth + projets + runs | ✅ testée manuellement de bout en bout |
| PostgreSQL + Redis | ✅ démarrent via Docker Compose, Redis accessible depuis l'hôte |
| Client Ollama | ✅ Qwen répond réellement |
| Agent Code Analysis | ✅ graphe complet, résultat JSON structuré sans erreur de parsing |
| Couche sécurité (policy, secrets, guardrails, audit, approval) | ✅ API d'approbation + audit persistant en base |
| MCP GitHub + SonarQube | ⚠️ code + tests avec faux clients, **pas de validation live** (tokens manquants) |
| Sandbox Docker | ✅ testée manuellement : pas de réseau, pytest s'exécute, config respectée |
| Agent Test Generation | ✅ génère, exécute et retourne pass/fail ; pas encore branché sur `/runs` |
| Orchestrateur / rapport final | ✅ Phase 8 : pipeline complet, rapport JSON/Markdown, annulation, reprise après approbation (voir [`08-phase-8-orchestrateur.md`](08-phase-8-orchestrateur.md)) |
| Frontend React | ✅ Phase 9 : dashboard complet (login, projets, run live WebSocket, rapport, approvals, audit), build Docker (voir [`09-phase-9-dashboard.md`](09-phase-9-dashboard.md)) |
| CI/CD, LLMOps, hardening final | ❌ pas commencés (Phases 10 à 13) |

**Conclusion :** les Phases 0 à 4 sont fonctionnelles. La Phase 5 est codée mais attend les tokens pour sa validation live. La Phase 6 est maintenant démontrable en réel. La prochaine vraie étape est de **commiter ces correctifs**, puis d'ouvrir la Phase 7 (agents Debug / Review / DevOps).

## 2. À lire dans l'ordre

| Fichier | Contenu |
|---|---|
| [`quickstart.md`](quickstart.md) | **Commencer ici** : lancer le projet (backend + frontend Docker), ouvrir l'UI sur http://localhost:5173 et tester pas à pas. |
| [`01-etat-avancement.md`](01-etat-avancement.md) | Phase par phase : fait, partiel, manquant, avec les preuves. |
| [`02-comment-tester.md`](02-comment-tester.md) | Commandes concrètes pour tester toi-même chaque partie qui marche, et sa valeur ajoutée. |
| [`03-fonctionnement-sous-le-capot.md`](03-fonctionnement-sous-le-capot.md) | Comment le projet fonctionne à l'exécution : requêtes, graphes, sécurité, sandbox, MCP. |
| [`04-problemes-dettes-risques.md`](04-problemes-dettes-risques.md) | Bugs, incohérences, risques de sécurité et dettes, classés par priorité. |
| [`05-prochaines-etapes.md`](05-prochaines-etapes.md) | Plan ordonné de la suite, avec les fichiers exacts à créer ou modifier. |
| [`06-journal-verifications.md`](06-journal-verifications.md) | Journal des commandes exécutées pendant l'audit et des résultats observés. |
| [`07-correctifs-appliques.md`](07-correctifs-appliques.md) | Correctifs appliqués après l'audit, preuves live, et ce qui reste ouvert. |
| [`08-phase-8-orchestrateur.md`](08-phase-8-orchestrateur.md) | Phase 8 : orchestrateur, rapport final, annulation, reprise après approbation, vérification live. |
| [`09-phase-9-dashboard.md`](09-phase-9-dashboard.md) | Phase 9 : dashboard React/TS, client généré OpenAPI, WebSocket live, service Docker frontend, vérification de bout en bout. |
| [`10-integration-frontend-mock.md`](10-integration-frontend-mock.md) | Intégration du frontend mock Figma (branche `feat/mock-frontend-integration`) : hybride réel/mock, `GET /runs/{id}/trace`, E2E vérifié. |

## 3. Vérifications réellement effectuées

Tout ce qui est marqué ✅ ci-dessous a été exécuté sur ta machine, pas seulement lu dans le code :

- `pytest -m "not integration"` → **64 tests passent**.
- `ruff check backend models` → **aucune erreur**.
- Appel réel au client Ollama avec `qwen2.5-coder:7b` → réponse `OK`, tokens et latence mesurés.
- Démarrage de PostgreSQL et Redis via `docker compose up -d postgres redis` → conteneurs sains.
- Démarrage du backend en local + `GET /health` → `{"status":"ok"}`.
- Inscription, login, création de projet, lancement d'un run, attente de fin → run `completed` avec rapport JSON.
- Vérification en base : 4 lignes `agent_steps` créées (`ingest_repo`, `analyze`, `parse_result`, `finish`).
- Exécution directe du sandbox Docker avec un test réseau → le test réseau échoue avec `Network is unreachable`, ce qui prouve l'isolation.
- Exécution réelle de l'agent Test Generation avec Qwen + sandbox → `test_calculator.py` généré et `1 passed` après correctif.
- Audit réel consulté via `GET /audit?run_id=...` → événements `agent = code_analysis`.

> Les correctifs détaillés sont dans [`07-correctifs-appliques.md`](07-correctifs-appliques.md).

## 4. Point important avant de continuer

Le travail Phases 5/6 a été sécurisé depuis l'audit initial. Les correctifs décrits dans `07-correctifs-appliques.md` sont, eux, **encore non commités** :

```bash
git status --short
```

Il reste à créer un commit propre de ces correctifs. Ne pas inclure de fichier `.env` ni `backend/security/audit/audit.log` (désormais ignorés).

## 5. Ce que tu n'as pas à faire

D'après `docs/decisions.md` (D-001, D-011) :

- Tu n'as pas à toucher au fine-tuning, à la quantization, aux benchmarks, aux métriques ni aux ablations : c'est la Partie 2 (Phases 14 à 18).
- La qualité des réponses du modèle n'est pas encore un critère. Un résultat vide mais **valide** ne casse pas le workflow.
- En revanche, la **plomberie** doit être fiable, testable et sécurisée. C'est là que se trouvent les vrais problèmes actuels.

## 6. Convention utilisée dans les documents

Toutes les commandes supposent que tu es à la racine du dépôt :

```bash
cd /home/imk/web/efficient-slm-se-assistant
source .venv/bin/activate
```

Le projet utilise le Python du `.venv` local. Si tu n'actives pas le venv, préfixe les commandes par `.venv/bin/`.
