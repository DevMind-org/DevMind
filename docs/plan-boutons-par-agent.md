# Plan : bouton « Lancer cet agent seul » (run ciblé par agent)

> **Date :** 2026-12-29 · **Statut :** proposition (à valider avant dev)
> **Idée :** sur la page **AI Agents** de chaque projet, un bouton par agent
> (« ▶ Run Code Review », « ▶ Run DevOps », …) qui lance **uniquement cet agent**
> sur le projet actuel et montre son résultat — au lieu du seul
> « Run Full Pipeline » actuel. Objectif : tester/vérifier chaque agent
> isolément, vite, sans attendre 10 minutes de pipeline complet.
> **Références :** orchestrateur actuel
> (`backend/agents/orchestrator/graph.py`), agents
> (`backend/agents/{code_analysis,review,test_generation,debug,devops,documentation}/`),
> roadmap `docs/codex/codex-roadmap.md`, état `docs/codex/bader-codex.md`.
> **Hors périmètre inchangé :** paramètres/évaluation SLM (domaine de
> l'auteur), pages Models/Evaluation/LLMOps/CICD/Infrastructure/Settings
> (mock assumé — pas de bouton dessus dans un premier temps).

---

## 1. Pourquoi c'est une bonne idée (et une limite honnête)

**Pour :**

- Diagnostic rapide : un agent cassé (ex. Review en timeout sur le run
  `78b2e1c6`) se reproduit en ~2-4 minutes au lieu de 16 minutes de pipeline.
- Démo académique : montrer « cet agent, seul, fait exactement ceci ».
- Testabilité : chaque agent devient une feature testable indépendamment.

**Limite à afficher dans l'UI :** certains agents **consomment le résultat
d'autres agents**. Un run ciblé doit donc explicitement décider d'où
viennent ses entrées (voir §3) — sinon l'utilisateur conclura à tort que
l'agent « ne marche pas » alors qu'il lui manque son contexte.

---

## 2. Ce qui existe déjà (à réutiliser, pas à réécrire)

L'orchestrateur est déjà découpé en nœuds LangGraph réutilisables
(`backend/agents/orchestrator/nodes.py`) :

| Nœud orchestrateur | Fonction | Agent source |
|---|---|---|
| `run_ingest` | ingestion repo/fixture | `code_analysis.ingest_repo` |
| `run_code_analysis` | analyse | `code_analysis` (analyze/parse/finish) |
| `run_review` | review | `review` (ensure_files/review_code/finish) |
| `run_test_generation` | génération + sandbox | `test_generation` (select/generate/write/run_tests/collect) |
| `run_debug` | correctifs bornés | `debug` (prepare/propose/verify/finish) |
| `assess_quality` | quality gate SonarQube | (données Sonar déjà en state) |
| `run_devops` | DevOps + proposition GitHub | `devops` (prepare/assess/propose/finish) |
| `run_documentation` | documentation | `documentation` (prepare/document/finish) |
| `build_report` / `error_report` | rapport final | `report` |

Chaque agent a aussi son graphe standalone (`graph.py` + `main.py`),
déjà utilisé pour les démos/tests unitaires. Le run ciblé réutilise ces
mêmes nœuds — **aucun nouvel agent à écrire**.

État partagé : `RunState` (`backend/agents/state.py`) porte
`files`, `analysis`, `review`, `test_results`, `fixes`, `sonarqube_data`,
`step_usage`, `errors`, etc. C'est ce state qui rend l'exécution ciblée
possible (et qui pose la question des entrées, §3).

---

## 3. La question clé : d'où viennent les entrées d'un agent seul ?

Trois options, **par agent** (à valider ligne par ligne) :

| Agent seul | Entrées requises | Option recommandée |
|---|---|---|
| **Code Analysis** | fichiers du projet | ✅ **Autonome** : `run_ingest` + `run_code_analysis` (mode fixture ou GitHub selon `repo_url`) |
| **Review** | fichiers + analyse + SonarQube issues | 🟡 **Ingest + analyse d'abord** (lancement = ingest→analysis→review), **ou** réutiliser la dernière analyse persistée du projet si elle existe. Sans analyse, la review tourne « à vide » (déjà le cas dans le dernier run réel : findings `[]`) |
| **Test Generation** | fichiers sources | ✅ **Autonome** : `run_ingest` + `run_test_generation` (sandbox incluse) |
| **Debug** | fichiers + **résultats de tests en échec** | 🟡 **Dépendant** : sans échecs connus, rien à corriger. Lancer d'abord Test Generation (ciblé), enchaîner Debug seulement si `failed > 0` — ou bouton désactivé avec raison affichée |
| **DevOps** | repo + **résultats des autres agents** (analyse/review/tests) | 🟡 **Lecture seule autonome** : ingest + assess suffit pour « as-tu un Dockerfile / une CI ? » ; la proposition de commentaire GitHub reste derrière approbation (existant). Le résumé complet (review/tests) vient du dernier run s'il existe |
| **Documentation** | fichiers + analyse + review | 🟡 Comme Review : ingest (+last analysis/review si dispo), sinon analyse minimale d'abord |
| **Quality (SonarQube)** | projet SonarQube configuré | ✅ **Autonome** : lecture seule, quelques secondes — le plus rapide à brancher, parfait pour valider les tokens |

**Règle produit proposée (simple à expliquer en soutenance) :**

> Un run ciblé exécute **l'agent choisi + ses prérequis minimaux**
> (ingestion, et analyse si l'agent en dépend), réutilise le **dernier
> rapport persisté** pour le contexte déjà calculé quand il existe, et
> écrit un **nouveau run** (même table `analysis_runs`, nouveau `run_id`)
> avec `options={"target_agent": "<agent>"}` pour traçabilité.

---

## 4. Design backend proposé

### 4.1 Pas de nouveau pipeline : un graphe « ciblé » qui réutilise les nœuds

Nouveau builder dans `backend/agents/orchestrator/graph.py` :

```python
def build_target_graph(target: str):
    """START -> ingest -> [prérequis de l'agent] -> <agent> -> report -> END"""
```

Mapping `target → séquence` (nœuds existants uniquement) :

| `target` | Séquence |
|---|---|
| `code_analysis` | ingest → code_analysis → report |
| `review` | ingest → code_analysis → review → report *(analyse fraîche ; variante rapide : ingest → review si dernier rapport dispo)* |
| `test_generation` | ingest → test_generation → report |
| `debug` | ingest → code_analysis → test_generation → debug → report *(debug seul n'a de sens qu'après un échec de test frais)* |
| `quality` | ingest → quality_assessment → report |
| `devops` | ingest → code_analysis → review → test_generation → devops → report *(mode complet résumé) ; variante « rapide » : ingest → devops seul, résumé = dernier rapport si dispo* |
| `documentation` | ingest → code_analysis → review → documentation → report |

Chaque étape conserve : events Redis/WebSocket existants, garde
anti-annulation entre étapes, `error_report` partielle en cas d'échec
fatal, approbation DevOps (pause + reprise) **inchangée**.

### 4.2 API (extension minimale, rétrocompatible)

```text
POST /runs            { "project_id": "..." }                      # inchangé (full pipeline)
POST /runs            { "project_id": "...", "target_agent": "review" }   # NOUVEAU (optionnel)
GET  /runs/{id}       ... inchangé (report.target_agent visible via options)
```

- `AnalysisRunCreate.target_agent: Literal[...] | None = None`
  (schéma Pydantic, aligné sur les clés du tableau ci-dessus).
- `create_run(..., target_agent)` persiste `options={"target_agent": …}`
  (colonne `options` JSON déjà existante — **aucune migration**).
- `execute_run` choisit `build_graph()` si `target_agent is None`,
  sinon `build_target_graph(target_agent)`.
- Validation : agent inconnu → `422` ; permissions/agents existants
  inchangées (mêmes policies par agent).

### 4.3 Ce que voit le rapport

Le `FinalReport` rafraîchi par `build_report` reste le même schéma ;
les sections non exécutées sont vides/`not run` (comportement actuel),
et le résumé le dira :

```text
Targeted run (review) — 2 findings; review verdict: request_changes; ...
```

La page **Tests**/**Review**/**Analysis** (qui lit le *dernier* rapport du
projet) affichera donc le résultat du run ciblé dès qu'il remplace
l'ancien comme « dernier complété » — à décider : le run ciblé doit-il
devenir le « dernier rapport » affiché ? **Recommandation : oui pour sa
section, non pour écraser les autres sections** — d'où la variante
« réutiliser le dernier rapport comme contexte de base » (§3) qui évite
de perdre l'analyse précédente quand on lance un DevOps seul.

> Variante simple v1 : le graphe ciblé **charge le dernier rapport
> complété du projet dans le state initial** (analyse/review/tests déjà
> là), puis n'exécute que l'agent demandé (+ ingest si besoin de
> fichiers frais). Zéro perte d'historique, zéro surprise UI.

### 4.4 Tests backend à écrire (avant branchement UI)

- [ ] `POST /runs` avec `target_agent="review"` (LLM/sandbox mockés,
      pattern `agent_mocks.py`) → seul `review.*` (+ prérequis) en trace,
      rapport `status` correct, sections non demandées non exécutées.
- [ ] `target_agent` invalide → `422`.
- [ ] `target_agent="debug"` sans échec de test → rapport honnête
      (« rien à corriger » / debug sauté), pas d'erreur.
- [ ] `target_agent="devops"` avec proposition GitHub → pause
      `approval_required` + reprise (comportement existant, non régressé).
- [ ] Annulation pendant un run ciblé (`POST /runs/{id}/cancel`) → idem.

---

## 5. Design frontend proposé

Page **AI Agents** (`frontend/src/pages/Agents/index.tsx`) :

- **Carte par agent** (déjà présente visuellement) : ajouter le bouton
  **« ▶ Run this agent »** (libellé : `Run Code Review`, `Run DevOps`…).
  Aucun nouveau design — même carte, un bouton en plus.
- Au clic : `POST /runs {project_id, target_agent}` → navigation vers
  la page du nouveau run (`AgentRun` existante, graphe live WebSocket).
- **Debug** : bouton conditionnel — actif seulement si le dernier
  rapport a des tests en échec, sinon désactivé avec tooltip
  (« Aucun test en échec dans le dernier run »). Pas de bouton mort
  silencieux.
- **DevOps** : le bouton lance l'assessment ; la proposition de
  commentaire GitHub reste derrière le bandeau d'approbation existant
  (aucun changement de flux).
- Garder « Run Full Pipeline » en tête de page, inchangé.

Aucune page nouvelle. `api/client.ts` : ajouter
`createRun(projectId, targetAgent?)` (rétrocompatible).

---

## 6. Plan d'implémentation (ordre, par incrément livrable)

| Étape | Travail | Vérification |
|---|---|---|
| **1 (MVP)** | `POST /runs.target_agent` + `build_target_graph` pour `review` + `devops` + `quality` (les 3 demandés en premier) ; tests mockés | Suite backend verte ; run ciblé Review sur fixture : trace = ingest→analysis→review seulement |
| **2** | Boutons UI sur ces 3 agents (cartes existantes) | Clic → navigation run → graphe live → rapport partiel honnête |
| **3** | Étendre à `code_analysis`, `test_generation`, `documentation` (+ contexte = dernier rapport) | Idem par agent ; pas de régression full-pipeline (91+ tests) |
| **4** | `debug` ciblé (garde-fou « échecs connus » ou chaîne test→debug) | Cas sans échec : message clair, pas d'erreur |
| **5** | Validation réelle complète | 1 run ciblé DevOps sur repo GitHub réel (Dockerfile manquant détecté) + 1 run ciblé Review ; comparer durée vs full pipeline (~16 min → objectif < 5 min) |

Chaque étape : `pytest` + `ruff` verts, `npm run typecheck && npm run build`,
image frontend rebuildée si l'UI change — **jamais de fonctionnalité
annoncée sans rebuild** (leçon du piège nginx, `docs/bader-codex.md` §6).

---

## 7. Ce plan ne change pas

- Le full pipeline (`POST /runs` sans `target_agent`) — comportement,
  rapport, approbations inchangés.
- Les policies/sécurité par agent, la sandbox, l'audit, le WebSocket.
- Les pages hors périmètre (Models, Evaluation, LLMOps, CICD,
  Infrastructure, Settings) et les données `data/mock/models.ts` /
  `mockEvaluations` / champs `model:` de `agents.ts`.
- Le schéma DB (la cible vit dans `options` JSON déjà existant).

---

## 8. Décisions validées (2026-12-29)

1. **Contexte réutilisé** ✅ — le run ciblé charge le dernier rapport
   complété du projet (voir §9 pour le mécanisme exact).
2. **Ordre des agents** ✅ — Review + DevOps + Quality en premier,
   puis les autres.
3. **Debug** ✅ — bouton **désactivé si aucun test en échec** dans le
   dernier rapport (raison affichée), **activé dès qu'il y a quelque
   chose à corriger** (`tests.failed > 0` ou `failing_test_names` non vide).

## 9. Comment le contexte réutilisé est chargé (décision 1)

Au lancement d'un run ciblé (`target_agent` présent), `execute_run` :

1. Cherche le **dernier run `completed` avec un `report` non vide** du
   même projet (`WHERE project_id = ? AND status = 'completed' AND
   report IS NOT NULL ORDER BY created_at DESC LIMIT 1`), en excluant
   le run courant.
2. S'il existe, il **réhydrate** le `RunState` initial depuis ce rapport :
   - `analysis` ← `report.analysis` revalidé `CodeAnalysisResult`
   - `review` ← `report.review` revalidé `ReviewResult` (+ `review_report` si présent)
   - `test_results` ← `report.tests` (section `test_generation`)
   - `fixes`/`debug_report`, `devops`/`devops_report`,
     `documentation`/`documentation_report`, `quality_gate` ← sections
     correspondantes, revalidées dans leurs schémas typés
   - `file_metrics`, `source`, `github_data`, `sonarqube_data` ← métadonnées du rapport
   - `step_usage`, `errors` ← **non** repris (historique du nouveau run seulement)
   Toute section absente ou invalide est simplement ignorée (repli vide),
   jamais d'échec du run ciblé pour un vieux rapport abîmé.
3. Le graphe ciblé démarre ensuite : `ingest_repo` (fichiers frais) →
   prérequis éventuels → **agent demandé** → `report`. L'agent demandé
   écrase sa section ; les autres sections conservées viennent de
   l'ancien rapport.
4. Si **aucun** rapport complété n'existe, le graphe ciblé exécute ses
   prérequis minimaux (§4.1) avant l'agent demandé (ex. Review lance
   d'abord l'analyse). L'UI l'indique dans le résumé du run.

Le nouveau rapport mentionne la provenance :
`options = {"target_agent": "...", "context_run_id": "<id ou null>"}` —
visible dans l'API et la page du run, pour ne jamais confondre
« résultat frais » et « contexte réutilisé ».
