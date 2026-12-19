# Projet 100 % fonctionnel (100 % réel, plus de mock) — ce qu'il me faut de toi

> Objectif de ce fichier : liste **exacte** des informations, credentials et
> décisions que tu dois fournir pour que je puisse rendre l'application
> entièrement fonctionnelle et réaliste, sans données mock.
> Le socle fonctionne déjà (voir §1) ; tout le reste est ci-dessous,
> par ordre de priorité. Coche au fur et à mesure.

---

## 1. Déjà fonctionnel aujourd'hui (rien à fournir)

- Backend FastAPI complet : auth (register/login JWT), projets, runs,
  pipeline multi-agents réel (analyse → review → tests sandbox → debug →
  DevOps → documentation) avec SLM local Ollama, approbations persistées,
  audit en base, rapport JSON/Markdown, WebSocket live, annulation.
- Dashboard hybride : login/projets/runs/approbations réels ; pages
  Analysis/Issues/Tests/Review alimentées par le dernier rapport réel.
- Mode fixture local (sans aucun token) déjà testable de bout en bout.

**Il manque uniquement** : (§2) des accès externes, (§3) des décisions
produit, et (§4) le branchement des pages encore mockées.

---

## 2. Credentials et accès à fournir OBLIGATOIREMENT

| # | Élément à fournir | Détail exact | Où le mettre |
|---|---|---|---|
| ☐ | **Mot de passe PostgreSQL cohérent** | Un mot de passe dont tu te souviens ; il doit être **identique** dans `POSTGRES_PASSWORD` et dans la partie `assistant:<motdepasse>@` de `DATABASE_URL`. Si tu en changes, voir la note « volume existant » dans `code-test/quickstart.md` (réalignement `ALTER USER`). | `.env` |
| ☐ | **`JWT_SECRET`** | Chaîne aléatoire ≥ 32 caractères (`openssl rand -hex 32`). | `.env` |
| ☐ | **`GITHUB_TOKEN`** | Fine-grained PAT GitHub, **lecture seule** : *Contents: Read*, *Issues: Read*, *Pull requests: Read*, *Actions: Read*, *Code scanning alerts: Read*, *Dependabot alerts: Read*. Limité au(x) repo(x) de test. Commence par un repo **public** pour valider. | `.env` |
| ☐ | **Instance SonarQube joignable** | URL (défaut `http://localhost:9000`) + instance **déjà démarrée** (Docker chez toi, ou SonarCloud). | `.env` → `SONARQUBE_URL` |
| ☐ | **`SONARQUBE_TOKEN`** | Token SonarQube de l'utilisateur qui lira les analyses (rôle *Browse* sur le projet suffit en lecture). | `.env` |
| ☐ | **`SONARQUBE_PROJECT_KEY`** | Clé d'un projet **déjà analysé** (une analyse existante doit être visible dans l'UI SonarQube). Sans lui, le code cherche `<owner>:<repo>`. | `.env` |
| ☐ | **Modèles Ollama présents** | Sur la machine qui héberge Ollama : `ollama pull qwen2.5-coder:7b` (recommandé) et `ollama pull phi4-mini:latest` (2ᵉ modèle autorisé par les policies). Annonce-moi si tu veux d'autres modèles (noms exacts des tags). | Machine Ollama |
| ☐ | **Image sandbox construite** | `make sandbox-image` une fois sur la machine du backend hôte. | Machine backend |

Validation quand c'est en place (à faire ensemble) :

```bash
curl http://localhost:11434/api/tags                 # les 2 modèles listés
curl http://localhost:8000/health                    # {"status":"ok"}
# puis : créer un projet avec l'URL GitHub réelle du repo de test,
# lancer un run depuis l'UI et vérifier source == "github"
# et quality_gate SonarQube != "unavailable" dans le rapport.
```

## 3. Décisions produit que tu dois prendre (avec ma recommandation)

Réponds simplement « ok » ou ta variante pour chaque ligne — ces réponses
débloquent les branchements du §4.

| # | Décision | Recommandation |
|---|---|---|
| ☐ | **Mode backend de référence** : hôte (sandbox+MCP OK) ou tout-Docker (simple mais sandbox/MCP indisponibles) ? | **Hôte** pour rendre réel ; Docker pour démo. |
| ☐ | **Ingestion « projet local »** : (a) fixture fixe actuelle, (b) **upload d'une archive .zip** dans l'UI, (c) chemin local allow-listé côté backend, (d) GitHub uniquement ? | (b) upload zip : vrai « projet local » testable depuis l'UI, sans exposer le disque du serveur. À trancher avant tout développement. |
| ☐ | **SonarQube** : lecture seule (état actuel) ou déclencher aussi des scans (`sonar-scanner` + token d'administration) ? | Lecture seule d'abord ; scan = phase séparée (le projet actuel ne crée jamais de projet SonarQube). |
| ☐ | **Modèle par défaut par agent** et paramètres SLM affichés (Models, Settings → AI Configuration) | **C'est ton domaine** (cf. `frontend/todo.md` §7) : dis-moi les noms exacts des modèles et valeurs par défaut à afficher/utiliser, ou laisse les valeurs actuelles des policies (`qwen2.5-coder:7b`, `phi4-mini:latest`). |
| ☐ | **Page Settings** : quelles valeurs doivent devenir persistées en base (modèle par défaut, timeouts sandbox, approbation auto ou non) vs rester dans `.env` ? | Persistées : modèle par défaut + `SANDBOX_TIMEOUT_S`/`SANDBOX_MEM_MB` (déjà en Settings backend) ; secrets : jamais en base. |
| ☐ | **Métriques du Dashboard** (Quality score, Coverage) : quelle formule ? (ex. quality = mesure Sonar `sqale_rating`/quality gate, coverage = mesure Sonar `coverage`) | Utiliser les mesures SonarQube du dernier rapport ; « — » quand Sonar est absent. |
| ☐ | **Notifications** : quelles sources réelles ? (run terminé, approbation en attente, échec) | Dérivées des runs/approvals réels (pas de nouvelle table au début). |
| ☐ | **Webhooks GitHub** (Phase 10) : veux-tu rendre le backend joignable depuis GitHub ? Fournis soit un domaine public + HTTPS, soit accepte ngrok pour les tests, + le `GITHUB_WEBHOOK_SECRET`. | ngrok pour tester, domaine ensuite. |
| ☐ | **Environnements** : dev local uniquement, ou déploiement (domaine, HTTPS, sauvegardes PostgreSQL) ? | Dev local d'abord ; le déploiement est la Phase 12/13 du roadmap. |

## 4. Pages encore mockées — ce qu'il faut pour les rendre réelles

Pour chacune : **l'info/la décision de ta part**, puis le travail backend
associé (souvent un simple endpoint qui expose des données MCP déjà
disponibles en interne).

| Page | Données mock actuelles | Ce qu'il me faut de toi | Travail backend ensuite |
|---|---|---|---|
| **Models / ModelDetail** | `data/mock/models.ts` (4 modèles inventés, métriques) | **Ton domaine** : catalogue réel des modèles (ceux servis par Ollama ? fine-tunés ? noms exacts), et ce que chaque métrique doit mesurer. | Endpoint lecture `GET /models` depuis Ollama (`/api/tags`) + table éventuelle si tu veux stocker métriques d'évaluation → décision §3. |
| **Evaluation** | `mockEvaluations` | Tes jeux de données d'évaluation et métriques cibles (code correctness, taux de réussite tests…) + qui les lance. | Hors workflow actuel : chantier séparé (evaluation/). Ne pas brancher tant que tes paramètres ne sont pas définis. |
| **CI/CD** | `pipelines.ts` | Un repo GitHub connecté (token §2) suffit : les pipelines réelles viennent de l'API GitHub Actions (outils MCP `list_workflows`, `actions_list`, `list_workflow_runs` déjà allow-listés). | Petit endpoint proxy scopé propriétaire qui appelle le MCP GitHub — **simple**. |
| **Pull Requests** | `pullRequests.ts` | Idem : repo connecté. Les PRs viennent de `list_pull_requests` / `pull_request_read` (déjà allow-listés). | Petit endpoint proxy MCP — **simple**. |
| **Repository** | arbre de fichiers en dur | Repo connecté (ou upload zip si décision §3). L'arbre réel existe déjà en interne (`get_repository_tree`). | Petit endpoint proxy MCP — **simple**. |
| **Security** | issues mock | Rien de nouveau : déjà branchée sur les findings du rapport + SonarQube (§2) pour la partie réelle. | Amélioration possible : endpoint issues SonarQube dédié (données déjà récupérées pendant les runs). |
| **Infrastructure** | données en dur | **Ta définition** : qu'y afficher ? (conteneurs du projet via Docker ? services compose ? statuts Sonar ?) Sans définition, reste mock. | Dépend de ta réponse. |
| **Settings** | états locaux non persistés | Tes choix du §3 (ce qui est persisté). | Table `app_settings` simple si tu valides la persistance. |
| **Notifications / GlobalSearch / Topbar** | mock | Tes choix du §3 (sources = runs/approvals). | Dérivation côté frontend, probablement aucun backend. |
| **Dashboard (stats/recent activity)** | compteurs en dur | Validation des formules (§3). | Dérivation frontend depuis `/projects`, `/runs`, rapports. |
| **LLMOps (graphes)** | séries aléatoires `Math.random()` | Acceptes-tu des agrégats calculés depuis `agent_steps`/`audit_logs` existants ? (tokens/latence par run déjà persistés) | Endpoint d'agrégation simple sur les tables existantes. |

## 5. Ordre d'activation recommandé (checklist copiable)

1. ☐ Fournir §2 (tokens GitHub lecture seule + SonarQube démarré avec un
   projet déjà analysé + modèles Ollama) et valider les 3 `curl`.
2. ☐ Répondre aux décisions §3 (au minimum : mode backend, ingestion locale,
   modèle par défaut).
3. ☐ Je branche CI/CD, PullRequests, Repository (endpoints MCP simples),
   puis Dashboard/Notifications dérivés des données réelles.
4. ☐ Tu définis Models/Evaluation (tes paramètres SLM) → je branche la
   lecture Ollama réelle ; le reste (métriques d'évaluation) suit ton plan.
5. ☐ Test E2E complet sur un vrai repo GitHub public : création → run →
   approbation → rapport avec `source="github"` et quality gate réel.
6. ☐ Ensuite seulement : Phase 10 (CI du projet, workflow PR, webhook signé
   avec `GITHUB_WEBHOOK_SECRET`) et Phase 12 (hardening).

## 6. Critère « projet fonctionnel et réaliste »

Le projet sera considéré 100 % réel quand :

- ☐ aucun écran n'affiche de données mock sans le badge « Demo data » ;
- ☐ un run lancé depuis l'UI sur un vrai repo GitHub produit un rapport
  dont l'analyse, les tests, la review et le quality gate viennent des
  systèmes réels (GitHub + SonarQube + SLM local) ;
- ☐ Models affiche les modèles réellement servis par Ollama ;
- ☐ toutes les pages du §4 sont soit branchées, soit explicitement
  marquées démo avec ta validation.
