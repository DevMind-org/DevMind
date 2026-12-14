# code-test — état réel du projet et guide de test

> Dossier de diagnostic, pas de code de production.
> Audit réalisé le **2026-12-14** sur le dépôt `efficient-slm-se-assistant`.

## 1. Résumé en 30 secondes

Le projet est un assistant d'ingénierie logicielle basé sur des SLM locaux (Qwen / Phi via Ollama). La partie « workflow » (Partie 1 du roadmap) est **réellement avancée jusqu'à la Phase 6**, mais elle n'est pas terminée :

| Élément | État réel |
|---|---|
| Tests backend | ✅ `56 passed, 4 deselected` |
| Lint Ruff | ✅ `All checks passed` |
| API FastAPI + auth + projets + runs | ✅ testée manuellement de bout en bout |
| PostgreSQL + Redis | ✅ démarrent via Docker Compose |
| Client Ollama | ✅ Qwen répond réellement |
| Agent Code Analysis | ✅ le graphe tourne de bout en bout |
| Couche sécurité (policy, secrets, guardrails, audit, approval) | ⚠️ partielle : pas d'API d'approbation, audit en fichier et non en base |
| MCP GitHub + SonarQube | ⚠️ code + tests avec faux clients, **pas de validation live** |
| Sandbox Docker | ✅ testée manuellement : pas de réseau, pytest s'exécute |
| Agent Test Generation | ⚠️ la plomberie tourne, mais le modèle réel a généré **0 test** |
| Orchestrateur / rapport final | ❌ pas commencé (Phase 8) |
| Frontend React | ❌ pas commencé (Phase 9) |
| CI/CD, LLMOps, hardening final | ❌ pas commencés (Phases 10 à 13) |

**Conclusion :** les Phases 0 à 3 sont fonctionnelles. La Phase 4 est fonctionnelle à 80 %. Les Phases 5 et 6 ont le code mais ne sont pas validées en conditions réelles. La prochaine vraie étape est de **stabiliser et commiter** ce qui existe, puis d'attaquer la Phase 7 (agents Debug / Review / DevOps).

## 2. À lire dans l'ordre

| Fichier | Contenu |
|---|---|
| [`01-etat-avancement.md`](01-etat-avancement.md) | Phase par phase : fait, partiel, manquant, avec les preuves. |
| [`02-comment-tester.md`](02-comment-tester.md) | Commandes concrètes pour tester toi-même chaque partie qui marche, et sa valeur ajoutée. |
| [`03-fonctionnement-sous-le-capot.md`](03-fonctionnement-sous-le-capot.md) | Comment le projet fonctionne à l'exécution : requêtes, graphes, sécurité, sandbox, MCP. |
| [`04-problemes-dettes-risques.md`](04-problemes-dettes-risques.md) | Bugs, incohérences, risques de sécurité et dettes, classés par priorité. |
| [`05-prochaines-etapes.md`](05-prochaines-etapes.md) | Plan ordonné de la suite, avec les fichiers exacts à créer ou modifier. |
| [`06-journal-verifications.md`](06-journal-verifications.md) | Journal des commandes exécutées pendant l'audit et des résultats observés. |

## 3. Vérifications réellement effectuées

Tout ce qui est marqué ✅ ci-dessous a été exécuté sur ta machine, pas seulement lu dans le code :

- `pytest -m "not integration"` → **56 tests passent**.
- `ruff check backend models` → **aucune erreur**.
- Appel réel au client Ollama avec `qwen2.5-coder:7b` → réponse `OK`, tokens et latence mesurés.
- Démarrage de PostgreSQL et Redis via `docker compose up -d postgres redis` → conteneurs sains.
- Démarrage du backend en local + `GET /health` → `{"status":"ok"}`.
- Inscription, login, création de projet, lancement d'un run, attente de fin → run `completed` avec rapport JSON.
- Vérification en base : 4 lignes `agent_steps` créées (`ingest_repo`, `analyze`, `parse_result`, `finish`).
- Exécution directe du sandbox Docker avec un test réseau → le test réseau échoue avec `Network is unreachable`, ce qui prouve l'isolation.
- Exécution réelle de l'agent Test Generation avec Qwen + sandbox → le graphe termine, mais aucun test n'est généré (sortie modèle non exploitable).

## 4. Point important avant de continuer

Le dépôt contient **beaucoup de travail non commité** :

```text
31 fichiers modifiés
9 fichiers non suivis (dont tout backend/agents/test_generation/ et backend/mcp/client.py)
```

Les Phases 5 et 6 sont donc **en danger** : un `git checkout` ou un nettoyage malheureux peut les faire disparaître. La toute première action recommandée est de commiter ce travail (voir `05-prochaines-etapes.md`).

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
