# Grille de métriques — Groupe 3 (EDT, agentique)

Métriques retenues pour comparer l'approche agentique (groupe 3) et l'approche classique (groupe 2). Chaque métrique indique la source qui la justifie. Les métriques abandonnées, et la raison de leur abandon, sont dans le document de travail « Mise au propre métriques.docx » (commentaires en rouge), qui n'est pas versionné dans le dépôt. L'ancienne grille est conservée dans `docs/metriques_ancien.md`.

## I) Mesures communes liées au temps

- **Temps de code total**
  - **Source** : SPACE Framework (Microsoft Research / GitHub / University of Victoria, 2021), publié dans ACM Queue, framework complet pour mesurer la productivité développeur à travers 5 dimensions : Satisfaction, Performance, Activity, Communication, Efficiency.
  - **Lien** : https://queue.acm.org/detail.cfm?id=3454124
- **Temps de complétion par tâche** : chronomètre.
  - **Source** : METR (Model Evaluation & Threat Research, 2025) — essai randomisé contrôlé avec 16 développeurs expérimentés. Les développeurs utilisant l'IA ont mis en moyenne 19 % plus de temps pour compléter leurs tâches. Avant l'étude, ils prédisaient une accélération de 24 %.
  - **Lien** : https://metr.org/blog/2025-02-06-ai-and-open-source-dev/
- **Productivité = fonctionnalités livrées / heures totales**
  - **Source** : Harvard Working Paper, Chen & Stratton, « Artificial Intelligence in the Firm: Bottlenecks in Software Production », 2026 — 718 entreprises, +30 % LOC mais 0 gain en issues résolues.
  - **Lien** : https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5131938

## II) Mesures quantitatives communes

- **Nombre de lignes de code**
  - **Source** : SPACE Framework (Microsoft Research / GitHub / University of Victoria, 2021), publié dans ACM Queue, framework complet pour mesurer la productivité développeur à travers 5 dimensions : Satisfaction, Performance, Activity, Communication, Efficiency.
  - **Lien** : https://queue.acm.org/detail.cfm?id=3454124
- **Tests qui passent du premier coup**
  - **Source** : FeatureBench: Benchmarking Agentic Coding for Complex Feature Engineering, 2026.
  - **Lien** : https://arxiv.org/abs/2602.10975
- **Taux de première soumission acceptée**
  - **Source** : « Do AI-Generated Pull Requests Get Rejected More? (Yes but Why?) », ACM 2026.
  - **Lien** : https://dl.acm.org/doi/10.1145/3793302.3793568
- **Taux de rejet de PR**
  - **Source** : « Do AI-Generated Pull Requests Get Rejected More? (Yes but Why?) », ACM 2026.
  - **Lien** : https://dl.acm.org/doi/10.1145/3793302.3793568
- **Nombre de tests unitaires**
  - **Source** : Malaiya, Li, Bieman, Karcich & Skibbe — « The Relationship Between Test Coverage and Reliability ».
  - **Lien** : https://www.cs.colostate.edu/~malaiya/p/li94coverage.pdf
- **Nombre de tests d'intégration**
  - **Source** : Malaiya, Li, Bieman, Karcich & Skibbe — « The Relationship Between Test Coverage and Reliability ».
  - **Lien** : https://www.cs.colostate.edu/~malaiya/p/li94coverage.pdf
- **Taux de couverture (%)**
  - **Source** : Malaiya, Li, Bieman, Karcich & Skibbe — « The Relationship Between Test Coverage and Reliability ».
  - **Lien** : https://www.cs.colostate.edu/~malaiya/p/li94coverage.pdf
- **Nombre de PR mergées par sprint**
  - **Source** : SPACE Framework (Microsoft Research / GitHub / University of Victoria, 2021), publié dans ACM Queue, framework complet pour mesurer la productivité développeur à travers 5 dimensions : Satisfaction, Performance, Activity, Communication, Efficiency.
  - **Lien** : https://queue.acm.org/detail.cfm?id=3454124
- **Taille des PR (lignes ajoutées + supprimées)**
  - **Source** : « Where Do AI Coding Agents Fail? An Empirical Study of Agentic Pull Requests », 2026.
  - **Lien** : https://dl.acm.org/doi/10.1145/3793302.3793579
- **Nombre total de fichiers source**
  - **Source** : Perera, Tempero, Tu & Blincoe, 2024 — « A Systematic Mapping Study Exploring Quantification Approaches to Code, Design, and Architecture Technical Debt », *ACM TOSEM*, 33(7).
  - **Lien** : https://dl.acm.org/doi/10.1145/3675393
- **Fichiers par module**
  - **Source** : Perera, Tempero, Tu & Blincoe, 2024 — « A Systematic Mapping Study Exploring Quantification Approaches to Code, Design, and Architecture Technical Debt », *ACM TOSEM*, 33(7).
  - **Lien** : https://dl.acm.org/doi/10.1145/3675393
- **Fichiers orphelins**
  - **Source** : Perera, Tempero, Tu & Blincoe, 2024 — « A Systematic Mapping Study Exploring Quantification Approaches to Code, Design, and Architecture Technical Debt », *ACM TOSEM*, 33(7).
  - **Lien** : https://dl.acm.org/doi/10.1145/3675393

**Mesure automatique** : `journal/repo_stats.py` (lancé à chaque run de CI, résultat dans l'artefact `reports`) mesure le nombre de lignes de code, les tests unitaires et d'intégration, le nombre de PR fusionnées (par semaine, faute de sprints), la taille des PR, le taux de rejet des PR, le taux de première soumission acceptée, le nombre de fichiers source, les fichiers par module et les fichiers orphelins. La couverture vient de pytest en CI. Les tests qui passent du premier coup restent à mesurer.

## III) Dette technique

La dette technique fait référence aux coûts futurs de révision ou de maintenance résultant de la priorité donnée à la vitesse et aux raccourcis plutôt qu'à la qualité du code dans le développement de logiciels, la dette s'accumulant au fil du temps et nécessitant des ressources pour être remboursée. La dette s'accumule au fil du temps et nécessite des ressources pour être remboursée. Il est essentiel pour l'équipe de développement d'aborder et de minimiser cette dette dès le début d'un projet afin de maintenir l'efficacité et le succès à long terme.

Pour la calculer, nous allons utiliser **la méthode SQALE (Software Quality Assessment based on Lifecycle Expectations) avec SonarQube Cloud**, méthode approuvée dans l'ensemble de la communauté informatique. C'est une méthode de référence pour quantifier la dette technique en estimant le temps de remédiation des défauts de qualité (fiabilité, sécurité, maintenabilité).

Cependant la méthode SQALE ne mesure pas la dette liée à l'architecture ou au design.

- **Le SQALE index** : effort total, exprimé en **minutes**, nécessaire pour corriger tous les *code smells* (problèmes de maintenabilité) du code analysé.
- **Le SQALE debt ratio** : ratio (en **pourcentage**) entre le coût de remédiation (la dette) et le coût estimé pour re-développer l'application from scratch.
- **Le SQALE rating** : note de **A à E** attribuée au projet en fonction de la valeur de son *Technical Debt Ratio*.

En dehors de l'indice SQALE mais lisible dans SonarQube :

- **Duplication de code** : SonarQube mesure la duplication à plusieurs niveaux pour évaluer le risque de maintenance et la qualité de la conception.
- **Compréhensibilité ; lisibilité/nommage/commentaires via SonarQube** : SonarQube fournit des règles et des métriques de maintenabilité (complexité cognitive, duplication, densité de commentaires) qui alimentent l'évaluation de la compréhensibilité.

Outil retenu : SonarQube Cloud, lancé par GitHub Actions. Le dépôt étant public, il est gratuit et analyse chaque PR, ce qui permet de suivre la dette PR par PR. SonarQube for IDE ne calcule pas les métriques SQALE.

Lien vers SonarQube Cloud : https://www.sonarsource.com/products/sonarqube/cloud/

**Sources :**

- Perera et al., « A Systematic Mapping Study Exploring Quantification Approaches to Code, Design, and Architecture Technical Debt ». https://acm-stag.literatumonline.com/doi/full/10.1145/3675393
- Robredo Manero et al., « Evaluating Time-Dependent Methods and Seasonal Effects in Code Technical Debt Prediction ». https://oulurepo.oulu.fi/bitstream/handle/10024/58007/nbnfioulu-202508195393.pdf?sequence=1&isAllowed=y#8#14#8
- « SQALE, the Ultimate Quality Model to Assess Technical Debt ». [sonarsource](https://www.sonarsource.com/blog/sqale-the-ultimate-quality-model-to-assess-technical-debt/#1)

### Relevés

Commande : `python journal/sonar_stats.py -o rapport/donnees/sonarqube-<date>.json` (API publique de SonarQube Cloud, sans token).

| Date | SQALE index | Debt ratio | Note SQALE | Fiabilité | Sécurité | Duplication | Complexité cognitive | Couverture |
| :--- | ---: | ---: | :---: | :---: | :---: | ---: | ---: | ---: |
| 2026-12-04 | 0 min | 0,0 % | A | A | D | 0,0 % | 331 | 97,7 % (PR) |
| 2026-12-15 | 0 min | 0,0 % | A | A | A | 0,0 % | 329 | 96,3 % (dev) |

Le 2026-12-04 : la branche principale vue par SonarQube est `main`, analysée avant la CI (analyse automatique, sans couverture) ; la couverture vient des analyses de PR. La note de sécurité D vient de 4 alertes sur `backend/Dockerfile` (image lancée en `root`, copie récursive de tout le dossier, dépendances non verrouillées, installation sans `--only-binary`).

Le 2026-12-15 : la branche principale vue par SonarQube est désormais `dev` (renommée par Daniel), et la couverture vient d'une analyse de la CI. La note de sécurité est revenue à A : le Dockerfile a été corrigé (utilisateur non `root`, copie explicite des fichiers, dépendances verrouillées avec hachages, `--only-binary`). Relevé : `rapport/donnees/sonarqube-2026-12-15.json`.

**Quality gate** : l'équipe garde celle par défaut de SonarQube Cloud (« Sonar way », appliquée au nouveau code), non bloquante (décision de Daniel, 2026-12-15). Pour que la comparaison de la dette entre approche classique et agentique tienne, le groupe 2 doit utiliser la même : à confirmer avec lui.

## IV) Qualitatif social / psychologique

- **Plaisir à la réalisation du projet** : « J'ai pris du plaisir à faire ce projet ».

  | Tout à fait d'accord | D'accord | Plutôt d'accord | Indifférent | Plutôt pas d'accord | Pas d'accord | Pas du tout d'accord |
  | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
  |  |  |  |  |  |  |  |

- **Apprentissage** : « Je me sens progresser techniquement » ou « L'IA m'empêche d'apprendre » ou « L'IA m'aide à apprendre ».
  - **Lien** : https://arxiv.org/pdf/2601.20245
- **Collaboration d'équipe** : facilité à relire le code des autres - répartition équitable du travail perçue.
  - **Lien** : https://arxiv.org/pdf/2607.13196
- **Relation à l'IA** : « L'IA me fait gagner du temps » - « L'IA génère du code que je ne comprends pas » - « Je me sens superviseur plutôt que développeur ».
  - **Lien** : https://arxiv.org/pdf/2502.18658

## V) Journal IA (`journal/`)

Ces métriques sont déjà mesurées par le journal : une ligne par tâche dans `journal/ia.csv` ou `journal/dfs.csv` (membres DFS ; `ia.csv` désigne ci-dessous les deux fichiers), les trailers `IA:` et `Corrige:` des commits, `journal/tokens.py` et `journal/stats.py`. Mode d'emploi : `journal/README.md`. Les numéros `M1`–`M5` renvoient aux métriques du plan de projet.

| Métrique | Source | État |
| :--- | :--- | :--- |
| Temps réel par tâche (inclut les prompts, la relecture et les corrections) | `ia.csv` | ✅ |
| Nombre de tâches, réparties par personne et par module | `ia.csv` → `stats.py` | ✅ |
| Nombre de commits par personne et par origine (généré, retouché, manuel) | git → `stats.py` | ✅ |
| Interventions humaines par tâche, taux de réussite sans intervention (M1) | `ia.csv` | ✅ |
| Tours, tokens et coût (équivalent API) par tâche | `journal/tokens.py` | ✅ |
| Coût fixe de l'architecture agentique (module `infra-agent`) | `ia.csv` → `stats.py` | ✅ |
| Taux de retouche : lignes retouchées / lignes générées (M4) | trailers `IA:` | ✅ |
| Code IA modifié ou supprimé : part des lignes générées qui ne sont plus dans `HEAD` | `git blame` → `stats.py` | ✅ |
| Bugs par origine, pour 1000 lignes (M5) | trailer `Corrige:` | ✅ |

**Métriques abandonnées dans le journal `ia.csv` le 2026-12-15 : temps estimé (M2) et temps de relecture et de correction (M3).** Leurs colonnes (`estimation_min`, `temps_revue_min`) n'ont été renseignées sur aucune ligne (0 sur 37) : elles ont été retirées de `ia.csv` plutôt que de laisser croire qu'elles sont mesurées. `dfs.csv` les garde, facultatives. Le temps réel par tâche reste mesuré et inclut la relecture et les corrections.
