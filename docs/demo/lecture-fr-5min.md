# DevMind · Démonstration complète

**05:00 · Texte de voix off**

Lisez uniquement les paragraphes. Les horaires et les titres servent de repères. Démarrez à la première image. Prenez une respiration à chaque changement de rubrique. Les temps d’inférence sont raccourcis au montage.

## 00:00 – 00:13 · Connexion

Je me connecte à DevMind. Notre assistant utilise Qwen pour analyser du code en local. Aujourd’hui, nous allons vérifier que la livraison est gratuite à partir de cinquante.

## 00:13 – 00:20 · Nouveau projet

Depuis le tableau de bord, j’ouvre la création de projet. Je choisis de parcourir mon ordinateur.

## 00:20 – 00:24 · Explorateur

Le sélecteur Windows s’ouvre dans le répertoire Projets.

## 00:24 – 00:28 · Sélection

Je sélectionne le dossier Livraison Express, puis je valide.

## 00:28 – 00:32 · Autorisation

Chrome me demande de confirmer les quatre fichiers.

## 00:32 – 00:40 · Import local

Je vérifie les fichiers cochés. DevMind enregistre une copie et laisse les fichiers d’origine intacts.

## 00:40 – 00:49 · Dix tâches

Chaque fiche correspond à un adaptateur. Si je choisis DevOps, ses paramètres apparaissent à droite.

## 00:49 – 00:57 · Configuration

Pour préparer un plan de tests, je sélectionne le fichier de calcul des tarifs et pytest.

## 00:57 – 01:02 · Exécution seule

Je lance T1 seul. Le montage raccourcit l’attente.

## 01:02 – 01:12 · Scénarios

Le modèle propose trois scénarios. Pour un montant de zéro, il prévoit la gratuité. C’est une erreur. Le tarif prévu est de cinq.

## 01:12 – 01:21 · Historique

Je retourne au projet. L’historique me permet de retrouver cette analyse et ses paramètres, sans solliciter le modèle une deuxième fois.

## 01:21 – 01:31 · Workflow facultatif

Je décide maintenant de lancer les sept agents. Je sélectionne la version affinée de T2 et je garde la demande d’approbation pour l’aperçu.

## 01:31 – 01:42 · Code source

La dernière ligne utilise « strictement supérieur à cinquante ». À cinquante exactement, le client paie donc cinq au lieu de zéro.

## 01:42 – 01:46 · Analyse

LangGraph commence par analyser les fichiers du projet.

## 01:46 – 01:50 · Revue

Après la revue, T2 génère les tests.

## 01:50 – 01:54 · Tests

DevMind lance les tests dans un conteneur isolé.

## 01:54 – 01:58 · Contrôle

Puis viennent le diagnostic, la qualité et la documentation.

## 01:58 – 02:07 · Approbation

DevMind demande mon accord. Je peux refuser. Ici, j’autorise uniquement la compilation d’une copie dans un conteneur temporaire.

## 02:07 – 02:13 · Aperçu

La compilation réussit. Le contrôle qualité reste en échec et rien n’est publié.

## 02:13 – 02:22 · Analyse détaillée

L’analyse retrouve les fonctions de calcul et le service web. Elle signale notamment deux fonctions dont la documentation manque.

## 02:22 – 02:31 · Revue de code

La revue affirme que la fonction postage manque de documentation. Nous avons pourtant vu sa description dans le code.

## 02:31 – 02:41 · Génération

Un des deux tests importés échoue à cinquante. T2 propose six cas supplémentaires, mais il importe un module qui n’existe pas.

## 02:41 – 02:52 · Diagnostic

Pytest s’arrête avant d’exécuter la suite élargie. L’agent de débogage repère le problème d’import. Sa suggestion conserve pourtant le chemin absent.

## 02:52 – 03:02 · Reprise manuelle

Sur une copie, je corrige l’import et la gestion de l’exception pour les montants négatifs. Les valeurs attendues ne changent pas.

## 03:02 – 03:12 · Relance Docker

Je relance les huit tests dans Docker. Deux échouent à cinquante, celui du projet et celui du modèle. Tous deux obtiennent cinq.

## 03:12 – 03:21 · Correction

Je remplace « supérieur » par « supérieur ou égal ». Les huit tests réussissent sur la copie. Le dossier d’origine reste intact.

## 03:21 – 03:29 · Qualité

DevMind garde le verdict initial. Le succès de mon essai séparé n’autorise aucune publication.

## 03:29 – 03:38 · Documentation

Le brouillon de documentation annonce la gratuité dès cinquante. Il décrit bien la règle métier, mais pas le défaut observé.

## 03:38 – 03:46 · DevOps

DevOps classe les erreurs du journal et recommande de bloquer la livraison tant que les tests échouent.

## 03:46 – 03:55 · Traçabilité

Chaque ligne indique le modèle, l’adaptateur éventuel, les jetons consommés et le temps de réponse.

## 03:55 – 04:03 · Export

Je télécharge le rapport Markdown. Son identifiant permet de retrouver l’exécution et la version exacte du projet.

## 04:03 – 04:11 · Supervision

La page de supervision permet de comparer les temps de réponse et de suivre la consommation de jetons.

## 04:11 – 04:20 · Intégration continue

Pour DevMind lui-même, GitHub Actions confirme la compilation de l’interface et la réussite des deux cent vingt-neuf tests.

## 04:20 – 04:31 · Entraînement

Sur le petit modèle, nous avons entraîné un adaptateur LoRA sur seize questions. Après quarante-huit mises à jour, le score d’évaluation reste inchangé.

## 04:31 – 04:41 · Adaptation T2

Sur quatre essais de génération de tests, le modèle de base n’en réussit aucun. Avec T2, il en réussit deux.

## 04:41 – 04:51 · Quantification

En quatre bits, le pic de mémoire graphique baisse de trente-sept pour cent. Le score descend de soixante et un à quarante-quatre pour cent.

## 04:51 – 05:00 · Bilan

Le résultat final est clair. Sur la copie corrigée, la livraison est gratuite dès cinquante. Les huit tests passent.
