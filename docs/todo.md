# Reste à faire — Groupe 3

Échéances : soutenance en janvier 2027, rapport une semaine avant (dates exactes à confirmer).

## Décisions à prendre

- [ ] Contrat d'API EDT avec le groupe 2 : séances, génération, disponibilités, vues. Rien n'est défini au-delà du socle (`docs/infos.md`).
- [ ] Base partagée et déploiement final : où, qui héberge (« décidé avant la phase de dev » selon le cadrage).
- [ ] Données manquantes pour le MVP : jours fériés, salles spécialisées TP (`rooms.room_type` existe, mais rien n'indique quel type de séance ou quelle matière l'exige). Les créneaux horaires sont tranchés (voir Génération).
- [ ] Écarts de schéma déjà listés dans `CHANGELOG-schema-api.md`.
- [ ] Quel schéma commun fait foi ? `Plan_Projet_M2.md` en contient deux. Le groupe 3 suit l'ancien (`docs/infos.md`, nos migrations, et aussi la PR #50 de Clément, qui ne change aucune colonne). Le nouveau ajoute `departments`, `teacher_profiles` (`reference_hours`), `programs.department_id`, `session_types.hetd_coefficient`, `group_members` (au lieu de `student_groups`), `rooms.latitude/longitude`, `PATCH` et `GET /users/{id}`, un `DELETE` qui désactive le compte, `x-required-roles` dans la spec, et un access token de 15 min. À demander aux 3 autres référents data (Daniel). S'il a été adopté, tout le groupe 3 est en écart : migration et lignes `commun` au changelog.
- [ ] Lien avec le projet A : d'après le plan, la génération part des affectations validées par le projet A (enseignant, UE, type de séance, heures). Notre `teaching_assignments` est remplie par le générateur. Vérifier avec le projet A si sa table a la même forme, sinon dire dans le rapport que ces données sont simulées.
- [x] Valider les 2 lignes du changelog (passage à Alembic, pagination de `GET /roles`) : acceptées par Daniel le 2026-11-13.
- [ ] Valider les lignes `proposé` du changelog (métrique M10, délai de validation) : `calendar_periods` (0003) et `teaching_assignments` (0004) depuis le 2026-12-05, déjà en production (Daniel). Les 5 lignes de la PR #50 (2026-12-04) seront à valider avec elle.
- [ ] Quand utiliser l'ORM, quand utiliser du SQL brut (#9).
- [ ] Organisation : sprints, tableau GitHub Projects, rétros dans `docs/retros/`.

## Backend (MVP)

La PR #50 de Clément (ouverte le 2026-12-04, sans activité depuis) contient la plupart des points ci-dessous : auth JWT, users, socle, salles, indisponibilités, préférences, séances avec conflits, créneaux libres, notes, iCal, notifications, audit. Elle est sans doute en conflit avec les migrations 0003 et 0004 : à mettre à jour, relire et fusionner avec Clément.

- [ ] Auth JWT (login, refresh, logout), `get_current_user`, RBAC.
- [ ] Erreurs communes 403 / 404 / 409.
- [ ] CRUD du socle : users, rôles, années, semestres, filières, matières, volumes, groupes, inscriptions.
- [ ] Salles et indisponibilités, disponibilités et préférences des profs.
- [ ] Séances : création, modification, suppression avec détection de conflits (salle, prof, groupe, capacité), en une transaction.
- [ ] Import CSV (salles, groupes, matières, profs).
- [ ] Vues filtrées : groupe, prof, salle ; semaine, jour.
- Hors MVP : notes perso, export iCal, notifications, historique des modifications, recherche.

## Génération (DE)

Décisions prises (détail dans `rapport/algorithme.typ`) : du lundi au vendredi, 8 h 30–12 h et 13 h 30–18 h 30, pas de 30 min, cours de 1 h ou 1 h 30 ; génération semaine par semaine ; trous pénalisés en priorité (1 point si moins d'une heure, 3 par heure sinon) ; pas de solveur externe (OR-Tools) pour l'instant.

Données :
- [x] Table des **affectations d'enseignement** `teaching_assignments` (prof, matière, type de séance, groupe, heures, type de salle demandé), avec sa migration et sa ligne de changelog (`proposé`, à valider par Daniel) : entrée principale de la génération.
- [x] Table des jours fériés et des vacances, `calendar_periods`, avec sa migration (ligne `proposé` du changelog, à valider par Daniel).
- [x] Répartition des volumes horaires du semestre en séances à placer, semaine par semaine, jours fériés exclus (`scheduling/weeks.py`). Décaler la semaine de départ d'une affectation à l'autre : sinon les arrondis s'additionnent sur les mêmes semaines (+65 % de séances en Lettres sur `data/genere_*.csv`).
- [x] Données de test réalistes (#44) : maquettes publiques de l'Università di Corsica, et données générées pour toutes les autres tables (`data/genere_*.csv`, `python data/generate.py`). Elles comprennent les affectations, les salles typées et le calendrier 2026-2027. Chargement en base : `python -m load_generated`. Chargées en production sur sae.wadd.fr le 2026-12-15 (procédure dans `docs/deploiement.md`).
- [ ] Générateur de jeux de données (petit, moyen, grand), écrits en instances JSON dans `backend/scheduling/instances/` : à tirer de `data/genere_*.csv`.
- [x] Passerelle base ↔ modèle (`repositories/timetable.py`) : `load_week` charge une semaine, `save_week` la revérifie sous verrou puis écrit les séances en une transaction. Utilisable sans l'API : `python -m generate_timetable`.
- [ ] Limites de la passerelle : préférences liées à une matière ignorées ; une séance d'une autre filière qui partage un groupe est refusée ; `--replace` supprime aussi les séances corrigées à la main, avec les notes personnelles et les notifications liées ; le verrou ne protège pas d'une indisponibilité ou d'une affectation modifiée pendant l'écriture elle-même.
- [ ] Après la fusion de la PR #50 : une seule définition du verrou `PLANNING_LOCK` (`repositories/sessions.py` et `repositories/timetable.py`).
- [ ] Brancher la génération sur `POST /schedules/generate` (PR #50) : le contrat existe et répond 501. Entrée : `semester_id`, `algorithm`, `program_id`, dates, `dry_run`, `params`. Sortie : séances proposées, `score`, `execution_time_ms`, métriques. Écarts à régler avec Clément :
  - noms des algorithmes : `greedy`, `dsatur`, `simulated_annealing` dans le contrat, contre `greedy@1`, `dsatur@1`, `annealing@1`, et `genetic@1` absent ;
  - `preference_satisfaction_rate` n'existe pas dans notre évaluateur, qui calcule des points de pénalité.
- [ ] Contraintes dures codées deux fois : `services/conflicts.py` (PR #50, en base, avant chaque écriture) et `scheduling/evaluation.py` (en mémoire). Choisir une source de vérité ou ajouter un test croisé (exemple : un CM de promo qui bloque ses TD et TP). `evaluation.py` pourrait aussi servir à valider une correction manuelle.
- [ ] Jours fériés et vacances (`calendar_periods`) : la génération en tient compte, mais ni les séances ni `GET /sessions/{id}/available-slots` de la PR #50.
- [ ] Fermer l'issue #35 (génération de données) : réglée par la PR #44.

Algorithmes (`backend/scheduling/`, Python pur) :
- [x] Modèle du problème en mémoire, graphe des conflits (#17).
- [x] Évaluateur commun : contraintes dures par type, séances non placées, score souple (#17).
- [x] Banc de comparaison : interface commune, `random@1` comme référence, résultats en CSV (#17).
- [x] V1 glouton `greedy@1` (#23).
- [x] V2 coloration de graphe `dsatur@1`, instance `tight`, onglets de comparaison dans la vue HTML (#30).
- [x] V3 recuit simulé `annealing@1` (score souple divisé par plus de 10 par rapport à DSatur).
- [x] Définition d'un trou revue : l'attente entre le matin et l'après-midi compte, pause de midi exclue (le recuit exploitait l'ancienne définition).
- [x] V4 algorithme génétique `genetic@1`, comparé au recuit au même budget d'évaluations : le recuit l'emporte (12,6 contre 21,8 sur `demo`) en deux fois moins de temps.
- [ ] Piste : `greedy@2` et `dsatur@2`, créneau le moins chargé plutôt que le premier (corrige l'entassement en début de semaine).
- [x] Passage à l'échelle sur des instances répliquées (`scheduling/scaling.py`, jusqu'à 1 088 séances) : exposants de temps et qualité dans `rapport/algorithme.typ`.
- [x] Benchmark des algorithmes sur les données générées (PR #44) : 52, 835 et 2 615 séances, `scheduling/real_data.py`, résultats dans `rapport/algorithme.typ`. Le recuit n'est pas mesuré sur 2 615 séances (voir `dsatur@2`).
- [ ] `dsatur@2` : mise à jour incrémentale des placements possibles (DSatur met 975 s sur 2 615 séances), puis recuit sur l'instance complète.
- Questions restantes :
  - Examens, rattrapages, changements en cours de semestre : générés ou saisis à la main ?
  - Correction manuelle après génération : comment garantir qu'elle ne casse pas les contraintes ?
  - Équipements des salles (`room_equipments`) : le cahier des charges parle de salles spécialisées, on ne gère que `room_type`. À écrire comme limite.

## Front (DFS)

- [ ] Choix du framework, justifié.
- [ ] Types TypeScript générés depuis `/openapi.json`.
- [ ] Écrans :
  - login ;
  - calendrier semaine/jour avec couleurs par type ;
  - multi-vues ;
  - détail d'un créneau ;
  - écrans admin : séances, import, génération.

## Qualité, CI, déploiement

- [x] CI GitHub Actions (`.github/workflows/ci.yml`) : pytest et couverture (98 %), complexité radon bloquante, SonarQube Cloud.
- [x] Rapports de sécurité en CI, non bloquants (artefact `reports`) : bandit, pip-audit, gitleaks. Au 2026-12-04 : aucune faille dans les dépendances, aucun secret dans les 113 commits, 9 alertes bandit de gravité faible, toutes relues comme faux positifs (module `random` utilisé pour les heuristiques, appel fixe à `git` dans le banc).
- [ ] Rendre bandit, pip-audit et gitleaks bloquants une fois les faux positifs traités.
- [x] CI obligatoire avant fusion : contrôle `backend` requis dans le ruleset de `main` et `dev` (2026-12-04).
- [x] SonarQube Cloud branché en CI sur chaque PR (secret `SONAR_TOKEN`, analyse automatique désactivée, action v6), avec la couverture de pytest (#34).
- [x] Premier relevé SonarQube (2026-12-04), outillé par `journal/sonar_stats.py` : dette 0 min (note A), duplication 0 %, couverture 97,7 %, sécurité D (4 alertes sur le `Dockerfile`). Détail dans `docs/metriques.md` et `rapport/donnees/`.
- [x] Second relevé SonarQube (2026-12-15) : dette 0 min (A), duplication 0 %, couverture 96,3 %, sécurité revenue à A après la correction du Dockerfile. `docs/metriques.md` et la ligne CI d'`AGENTS.md` sont à jour.
- [ ] Confirmer avec le groupe 2 qu'il garde aussi « Sonar way » (comparaison de la dette entre approches).
- [x] Dans SonarQube Cloud, renommer la branche principale `main` en `dev` (fait le 2026-12-15) (Administration → Branches and Pull Requests) : l'offre gratuite n'analyse que la branche principale et les PR, et le tableau de bord doit suivre `dev` (admin : Daniel).
- [x] Corriger les 4 alertes de sécurité du `Dockerfile` avant le déploiement : utilisateur non `root`, copie explicite des fichiers utiles, dépendances verrouillées avec hachages (`requirements*.lock`), `--only-binary` (à confirmer par la prochaine analyse Sonar).
- [x] Quality gate SonarQube : on garde celle par défaut (« Sonar way », nouveau code) pour l'instant, non bloquante (décidé par Daniel le 2026-12-15). À revoir avec le groupe 2 si l'on veut une gate commune, ou avant de la rendre bloquante.
- [ ] Déploiement (CD sur push `main`, #27), détail dans `docs/deploiement.md` :
  - [x] Secrets du dépôt : `GHCR_USERNAME`, `GHCR_PAT`, `SERVER_IP`, `SERVER_USER`, `SSH_PRIVATE_KEY`, `SSH_KNOWN_HOSTS`. Testés le 2026-11-05 par un workflow temporaire (connexion ghcr et SSH en vérification stricte).
  - [x] Workflow `.github/workflows/deploy.yml` : build, push sur ghcr, puis en SSH `docker compose pull` et `up -d --wait`, puis appel de `/health` en public.
  - [x] Image construite pour `linux/arm64` sur le runner `ubuntu-24.04-arm` : le VPS est en `aarch64` (Oracle Ampere A1). Verrou des dépendances vérifié en arm64 par un build sur le VPS.
  - [x] `docker-compose.prod.yml` : image ghcr, Postgres sur un réseau interne sans port publié, pas de seed ni de compte de démo, pas de `--reload` ni de code monté, backend en lecture seule et sans capacités.
  - [x] VPS préparé le 2026-12-15 : `/mnt/stockage/www/sae/`, `.env` hors GitHub (mode 600, `POSTGRES_PASSWORD` aléatoire). Identifiants ghcr isolés dans le dossier du projet et effacés après chaque `pull`.
  - [ ] Package ghcr lié au dépôt (label `org.opencontainers.image.source`) : vérifier après le premier déploiement que le `GHCR_PAT` peut le télécharger, sinon le rendre public.
  - [x] Exposition via le Traefik du VPS (plus de nginx sur l'hôte) : `https://sae.wadd.fr`, certificat Cloudflare, accès direct à l'origine refusé.
  - [x] Protection de `main` et `dev` (ruleset GitHub : PR obligatoire, pas de force push ni de suppression), mise en place le 2026-11-06.
  - [x] Tests obligatoires avant le déploiement : le workflow ne part qu'après la réussite de la CI sur le push vers `main`.
  - [ ] Sauvegardes de la base (`pg_dump` planifié).
  - [ ] Secret JWT dans le `.env` du serveur quand l'authentification sera en place.
  - [ ] Épingler les actions GitHub par SHA de commit et non par tag (`@v4`, `@v3`, `@v6`) dans `ci.yml` et `deploy.yml` : risque mineur de chaîne d'approvisionnement.
  - [ ] `FORWARDED_ALLOW_IPS: "*"` (`docker-compose.prod.yml`) : le backend fait confiance aux en-têtes de tout conteneur du réseau partagé `proxy`. Acceptable si seul Traefik le joint, mais d'autres applications du VPS sont sur ce réseau : restreindre à l'IP de Traefik.
  - [ ] Révocation des tokens en mémoire (PR #50) : perdue au redémarrage, valable pour un seul processus. Ça passe avec un seul conteneur. L'écrire comme limite ou prévoir une table.
- [ ] Tests e2e.

## Mesure et architecture agentique

- [x] Colonnes `estimation_min` et `temps_revue_min` retirées de `journal/ia.csv` le 2026-12-15 : jamais renseignées (0 ligne sur 37). `dfs.csv` les garde, facultatives (décision des DFS). Pour le journal du groupe DE, les métriques « temps réel contre estimé » (M2) et « temps de relecture et de correction » (M3) ne seront donc pas mesurées ; à dire dans les limites du rapport.
- [ ] Une ligne de journal par tâche, à chaque tâche terminée.
- [ ] Questionnaire de la partie IV de `metriques.md` (plaisir, apprentissage, collaboration, relation à l'IA), échelle à 7 points : le rédiger, décider quand le faire passer, et le faire remplir aussi au groupe 2.
- [x] Script des métriques de la partie II, lancé à chaque CI : `journal/repo_stats.py` (#45). Lignes, fichiers par module, orphelins, tests unitaires et d'intégration, PR fusionnées par semaine, taille des PR, taux de rejet, première soumission acceptée.
- [ ] Regrouper les PR par sprint plutôt que par semaine, une fois les sprints définis.
- [ ] Sprints : il n'y en a jamais eu. Décider : les découper a posteriori (par exemple tous les 15 jours depuis mi-octobre), ou l'écrire comme limite. Plusieurs points en dépendent : PR par sprint, rétros (`docs/retros/` n'existe pas), métriques par sprint.
- [ ] Tests qui passent du premier coup : la CI est en place, à lire dans le premier passage de la CI de chaque PR.
- [ ] Métriques du plan (groupe 3 et socle commun) absentes de `metriques.md` : les mesurer ou les écarter en le justifiant dans le rapport :
  - taux de mutation (M7) : mutmut sur `scheduling/` ;
  - défauts et dette par module et par sprint (M5, M6) : on n'a que le global ;
  - livraison (fréquence, délai commit → production, taux d'échec, temps de réparation) : lisible dans les runs de `ci.yml` et `deploy.yml` ;
  - indice de maintenabilité : `radon mi` ;
  - prompts par fonctionnalité : colonne `tours` du journal ;
  - délai de validation et taux d'acceptation du changelog (M10).
- [ ] Branche `origin/docs/common-metrics` (Thibaut, 2026-11-19) jamais fusionnée, antérieure à la version actuelle de `metriques.md` : la fusionner ou la supprimer avec lui.
- [ ] Section de Simon dans l'architecture agentique : sur la branche `origin/docs/agentic-architecture-sim` (2026-12-04), jamais proposée en PR.
- [ ] `tokens.py` pour les autres outils, dont OpenCode (#8).
- [ ] Formaliser l'architecture agentique (`rapport/architecture-agentique.typ`) :
  - [x] socle commun, configurations de Daniel (#16) et de Thomas (#20) ;
  - [ ] sections de Clément, Simon et Thibaut ;
  - [ ] mesurer ce qu'apportent sous-agents, skills et hooks (coût fixe `infra-agent`).
- [ ] Une rétro par sprint.

## Rapport et soutenance

- [x] État de l'art (#3), justification des choix (#18), modélisation et historique des algorithmes commencés (#24), dans `rapport/`.
- [x] `rapport/etat-de-l-art.typ` cite `AGENTS.md` (et non plus `CLAUDE.md`).
- [x] Document qui assemble le rapport : `rapport/rapport.typ` inclut les 4 documents existants et `rapport/parties/*.typ`, une partie par fichier.
- [ ] Rapport principal : répartir puis rédiger les parties « À écrire » (introduction, application, mesures, comparaison, enjeux, limites, conclusion). Les noms proposés dans les encadrés sont à confirmer avec l'équipe. À couvrir dans les limites : M2 et M3 abandonnées, une seule semaine benchmarkée, affectations du projet A simulées, pas de sprints. Rendu vers le 2027-01-22, une semaine avant la soutenance.
- [ ] Soutenance du 2027-01-29 : slides et répétition.
- [ ] Comparaison avec le groupe 2 : quelles métriques communes, et leurs données sont-elles comparables (même format de journal) ? Aucune donnée du groupe 2 récupérée pour l'instant. Points en attente avec lui, à régler en un seul échange : quality gate Sonar, format du journal, questionnaire, métriques communes, schéma commun.
- [ ] Sujets proposés dans l'issue #5 :
  - confidentialité et rétention des données envoyées aux IA ;
  - écologie de l'usage de l'IA ;
  - éthique de l'application.
- [ ] Partie algorithmique : compléter `rapport/algorithme.typ` à chaque version, avec les résultats du benchmark sur les instances générées.
