# DevMind · Texte à lire pour la démonstration

Durée de la vidéo silencieuse — 04:57. Les horaires servent de repères. Lisez uniquement les paragraphes. Laissez une courte pause entre les séquences. Les temps d’attente ont été raccourcis et certaines images sont prolongées.

## 00:00 – 00:11 · Connexion

Je me connecte à DevMind. Nous allons suivre un projet Python, depuis sa création jusqu’au rapport de vérification.

## 00:11 – 00:16 · Accueil

Depuis le tableau de bord, j’ouvre la création de projet.

## 00:16 – 00:25 · Nouveau projet

Je peux indiquer une adresse GitHub. Ici, je crée un projet local que j’appelle Livraison Express.

## 00:25 – 00:30 · Projet local

Les compteurs sont encore vides. J’ouvre la page de vérification.

## 00:30 – 00:40 · Configuration

Je sélectionne le modèle spécialisé T2 pour les tests. Je garde la demande d’approbation activée, puis je lance les sept agents.

## 00:40 – 00:52 · Code source

Voici la fonction à vérifier. Pour les commandes de cinquante ou plus, la livraison est gratuite. Le code utilise pourtant une comparaison strictement supérieure.

## 00:52 – 00:57 · Exécution

LangGraph transmet les résultats de l’analyse à l’agent de revue.

## 00:57 – 01:01 · Exécution

La revue terminée, le modèle prépare les tests.

## 01:01 – 01:05 · Exécution

Un test échoue. Le débogage commence.

## 01:05 – 01:10 · Exécution

Le contrôle qualité est calculé. L’agent de documentation commence son travail.

## 01:10 – 01:14 · Exécution

DevOps reçoit les résultats et prépare son diagnostic.

## 01:14 – 01:25 · Premier bilan

La couverture atteint cent pour cent. Pourtant, un défaut subsiste. Sur la copie corrigée, les onze tests réussissent.

## 01:25 – 01:34 · Approbation

Je peux refuser ou approuver cette opération. Ici, j’autorise uniquement une compilation dans un conteneur temporaire.

## 01:34 – 01:40 · Aperçu

La compilation réussit. Rien n’a été publié et le contrôle qualité reste bloqué.

## 01:40 – 01:51 · Analyse

J’ouvre le détail des résultats. L’analyse recense les fonctions et signale deux problèmes de documentation, avec le fichier et la ligne concernés.

## 01:51 – 02:01 · Revue IA

L’agent de revue repère le problème de seuil. Il se trompe aussi sur un commentaire manquant. Vérifions le comportement avec des tests.

## 02:01 – 02:12 · Génération

DevMind ajoute l’import de pytest oublié par T2. Aux trois tests du modèle s’ajoutent sept cas couvrant les fonctions, l’intégration, l’API et la régression.

## 02:12 – 02:21 · Tests existants

Au départ, un seul test réussit. Il vérifie une livraison payante et couvre environ dix-huit pour cent du code.

## 02:21 – 02:33 · Échec observé

Voici la sortie de pytest dans Docker. Dix tests passent. Celui qui vérifie la gratuité à cinquante échoue. Le service facture encore cinq.

## 02:33 – 02:44 · Diagnostic

Le modèle propose de modifier la valeur attendue. Cette suggestion masquerait le défaut. Nous conservons donc le test et revenons à la règle métier.

## 02:44 – 02:54 · Correctif

Le correctif prévu pour cet exemple remplace supérieur par supérieur ou égal. Il est appliqué à une copie temporaire. Le dépôt reste intact.

## 02:54 – 03:04 · Vérification

Je relance exactement les mêmes tests. Les onze réussissent, y compris le test de régression qui échouait avant la modification.

## 03:04 – 03:13 · Qualité

La version originale reste bloquée. Le succès de la copie corrigée ne suffit pas pour autoriser sa livraison.

## 03:13 – 03:24 · Documentation

L’agent de documentation génère un brouillon de README. Il décrit le service et son fonctionnement. La sortie atteint la limite de longueur et doit être relue.

## 03:24 – 03:34 · DevOps

L’agent DevOps identifie un échec des tests et recommande de revoir la modification, puis de relancer l’intégration continue avant toute publication.

## 03:34 – 03:43 · GitHub Actions

Sur DevMind lui-même, les contrôles GitHub du frontend et du backend passent, avec deux cent quatorze tests réussis.

## 03:43 – 03:48 · Audit

Le journal d’audit conserve la trace des opérations et des décisions.

## 03:48 – 03:57 · Traçabilité

La trace détaille les six appels au modèle. Le septième agent applique des règles de qualité déterministes.

## 03:57 – 04:07 · Suivi LLMOps

Pour notre exemple local, LLMOps affiche mille six cent seize jetons en entrée et huit cent quatre-vingt-quatre en sortie.

## 04:07 – 04:15 · Expériences

L’étude compare Qwen, Phi et Llama. Sur le petit Qwen, la quantification réduit la mémoire et la précision.

## 04:15 – 04:23 · Spécialisation

Deux suites sur quatre détectent un défaut avec T2. Aucune ne le détecte avec le modèle de base.

## 04:23 – 04:33 · Entraînement

Nous avons aussi entraîné un petit adaptateur QLoRA sur seize exemples. Sur huit cas distincts, le score reste à cinquante pour cent.

## 04:33 – 04:41 · Optimisation

Sur huit essais, le prompt compact réussit six fois, contre cinq pour le prompt standard.

## 04:41 – 04:48 · Export

Je télécharge enfin le rapport Markdown associé à cette exécution.

## 04:48 – 04:57 · Résultat final

Le rapport conserve les preuves. DevMind aide à corriger les défauts, et le développeur garde la décision finale.
