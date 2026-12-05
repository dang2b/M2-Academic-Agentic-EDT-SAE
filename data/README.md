# Données publiques de l'Università di Corsica

Données collectées le 2026-12-04 pour alimenter la génération d'emplois du temps (issue #35). Elles décrivent l'offre de formation réelle de l'Université de Corse : maquettes (matières, volumes CM/TD/TP par semestre), effectifs et capacités d'accueil. Toutes les sources sont publiques.

Ces fichiers ne suffisent pas à eux seuls à construire une instance de `backend/scheduling/` : enseignants, salles et découpage en groupes de TD/TP ne sont pas publiés (voir « Limites »).

## Fichiers

| Fichier | Lignes | Contenu | Source |
| :--- | ---: | :--- | :--- |
| `formations.csv` | 174 | Catalogue des formations : type, mention, parcours, niveau, ECTS, durée, composante, liens | Fiches diplômes [1] |
| `maquettes.csv` | 6706 | Une ligne par enseignement : maquette (année, régime), semestre, bloc, UE, intitulé, coefficient, crédits, heures CM/TD/TP, total, mode d'évaluation | MCCC 2026-2027 [2] |
| `maquettes_controle.csv` | 203 | Par maquette : total d'heures annoncé dans le PDF et total extrait | Calculé |
| `effectifs_sise_2024-25.csv` | 134 | Étudiants inscrits en 2024-25, par diplôme, année d'études et discipline (4019 au total) | SISE [3] |
| `capacites_parcoursup_2025.csv` | 35 | Capacité, candidats et admis par formation de première année (université, IUT, IFSI) | Parcoursup 2025 [4] |
| `capacites_monmaster.csv` | 127 | Capacité, candidats et admis en M1, sessions 2024 à 2026 | Mon Master [5] |

Encodage UTF-8, séparateur virgule, décimales avec un point.

## Liens entre fichiers

- `maquettes.csv` → `formations.csv` : `source_fiche_id` est le `fiche_id` du PDF de MCCC dont la ligne est extraite. Plusieurs parcours partagent souvent le même PDF (par exemple les deux parcours du master Informatique) : dans `formations.csv`, `maquettes_source_fiche_id` indique quel PDF contient les maquettes de chaque formation.
- Une maquette (`maquette`) correspond à une année d'une formation dans un régime donné, par exemple « MASTER 2 MENTION INFORMATIQUE PARCOURS DATA ENGINEER – FORMATION INITIALE ». C'est l'unité qui correspond à une promotion (`groups.group_type = PROMO`).
- Effectifs et capacités se rapprochent des formations par leur libellé (mention, discipline) : les nomenclatures nationales n'ont pas d'identifiant commun avec les fiches de l'université.

## Colonnes de `maquettes.csv`

| Colonne | Sens |
| :--- | :--- |
| `annee_universitaire` | Année du PDF de MCCC (vide si le PDF ne l'indique pas, cas des BUT de l'IUT) |
| `annee_etude` | 1, 2 ou 3 : lu dans le titre de la maquette, sinon déduit du semestre |
| `regime` | `FI` (formation initiale), `FA` (alternance), `FC` (formation continue), vide si non précisé |
| `semestre` | Numéro du semestre dans le cursus (1 à 6 en licence, 3-4 en M2, 5 à 10 en cycle ingénieur) |
| `bloc`, `ue` | Bloc de compétences et unité d'enseignement englobants |
| `groupe_choix` | Rempli quand l'enseignement fait partie d'un choix (« LVE, choix 1 sur 3 ») : l'étudiant n'en suit qu'un |
| `cm_h`, `td_h`, `tp_h` | Heures par étudiant ; vides quand la maquette ne donne que le total (lettres, langues, INSPÉ) |
| `projet_h` | Heures de projet tutoré (BUT), non comptées dans `total_h` |
| `controle` | `ok` : CM + TD + TP = total ; `total_seul` : pas de détail par type ; `sans_total` : total absent du PDF ; `ecart` : la somme ne correspond pas au total |

## Méthode

1. Les 510 fiches diplômes publiées ont été parcourues (`fiche_integree-front.php?id_fiche_diplome=1..700`). Chaque formation a plusieurs fiches, une par millésime : `formations.csv` garde la plus récente.
2. Pour les fiches qui en proposent un, le PDF de MCCC (« Voir la maquette ») a été téléchargé. 80 PDF distincts, dont 71 pour 2026-2027.
3. Les tableaux de l'annexe « Les maquettes de formation » ont été lus avec pdfplumber. Chaque colonne est identifiée par son en-tête (Coefficient, Crédits, CM, TD, TP, Volume horaire effectif). Les lignes BCC, UE et Semestre servent de contexte ; une UE sans sous-élément est gardée comme enseignement.
4. Contrôle : la somme des heures extraites est comparée à la ligne « Totaux » du PDF, en ne comptant qu'une option par groupe de choix. Sur 163 maquettes qui ont une ligne de total, 78 sont exactes et 48 à moins de 5 % ; les 37 autres sont marquées `a_verifier` dans `maquettes_controle.csv`.
5. Effectifs et capacités : API Opendatasoft de data.enseignementsup-recherche.gouv.fr, filtrée sur l'Université de Corse.

Les noms des responsables et des secrétariats, présents dans les fiches et les PDF, n'ont volontairement pas été repris.

## Limites

- **Maquettes `a_verifier`** : surtout des L1 de lettres et de langues où plusieurs options ne sont pas signalées comme « au choix » dans le PDF, si bien que toutes sont comptées. À relire avant de s'en servir comme données de test exactes.
- **Non repris** : 4 PDF dans un format non standard (`393`, `416`, `536`, `537`), et le PDF 2025-2026 de l'ingénieur Agronomie (`471`), remplacé par celui de 2026-2027 (`608`).
- **Pas de détail CM/TD/TP** pour la Faculté des Lettres et l'INSPÉ : seul le volume total est publié. Il faudra une hypothèse de répartition pour générer des séances.
- **Absent des sources publiques**, et donc généré (voir « Données générées ») : enseignants et affectations, salles et capacités, taille et découpage des groupes de TD/TP, calendrier des semaines (l'annexe 2 des MCCC le donne en couleurs, ce qui ne s'extrait pas de façon fiable).
- `formations.csv` contient aussi des formations sans MCCC 2026-2027 (`mccc_annee` vide) : leur dernière fiche est en ligne, mais rien ne garantit qu'elles ouvrent cette année.
- Effectifs SISE de 2024-25 et capacités Parcoursup / Mon Master : ce sont des ordres de grandeur pour dimensionner les promotions, pas les effectifs de 2026-2027.

## Données générées (`genere_*.csv`)

`python data/generate.py`, lancé depuis la racine (Python 3.12, sans dépendance), complète les données publiques par des données fictives : on obtient ainsi toutes les tables dont la génération d'emplois du temps a besoin. La graine est fixe (2026), donc le même code produit les mêmes fichiers. Le code est dans `data/generator/`, un module par table ou par règle.

| Fichier | Lignes | Table | Écarts avec la table |
| :--- | ---: | :--- | :--- |
| `genere_academic_years.csv` | 1 | `academic_years` | |
| `genere_semesters.csv` | 2 | `semesters` | |
| `genere_programs.csv` | 114 | `programs` | `composante` en plus |
| `genere_subjects.csv` | 5490 | `subjects` | `semestre_cursus` (1 à 10) en plus |
| `genere_subject_volumes.csv` | 8529 | `subject_volumes` | `session_type_code` (CM, TD, TP) au lieu de `session_type_id` |
| `genere_groups.csv` | 888 | `groups` | `effectif` en plus |
| `genere_users.csv` | 5570 | `users` | 867 enseignants, 4703 étudiants |
| `genere_user_roles.csv` | 5570 | `user_roles` | `role_code` (TEACHER, STUDENT) au lieu de `role_id` |
| `genere_student_groups.csv` | 13029 | `student_groups` | |
| `genere_rooms.csv` | 207 | `rooms` | |
| `genere_equipments.csv` | 7 | `equipments` | |
| `genere_room_equipments.csv` | 426 | `room_equipments` | |
| `genere_room_unavailabilities.csv` | 10 | `room_unavailabilities` | |
| `genere_user_unavailabilities.csv` | 15413 | `user_unavailabilities` | |
| `genere_teacher_preferences.csv` | 519 | `teacher_preferences` | |
| `genere_teaching_assignments.csv` | 9926 | aucune | Affectations (enseignant, matière, type de séance, groupe, heures, type de salle) : la table reste à créer (`docs/todo.md`) |
| `genere_calendrier.csv` | 20 | aucune | Jours fériés, vacances, examens : la table des jours fériés reste à créer |
| `genere_controle_charge.csv` | 1506 | aucune | Contrôle : heures par semaine de chaque groupe feuille, par semestre |

Les colonnes en plus servent à relire les données ou à les importer. Les codes (`session_type_code`, `role_code`) se résolvent à l'import d'après les données de référence de la migration `0002`.

### Règles

- **Formations et matières** : maquettes de `maquettes.csv` en formation initiale ou sans régime précisé. L'alternance (FA) est exclue, car elle suit un autre calendrier. Une maquette donne une promotion, un enseignement donne une matière. Une ligne sans semestre est répartie entre les deux semestres de son année. `semester_id` vaut 1 pour les semestres impairs du cursus et 2 pour les pairs.
- **Maquettes sans détail CM/TD/TP** (lettres, INSPÉ) : jusqu'à 12 h, tout en TD ; au-delà, 40 % en CM (arrondi à la demi-heure) et le reste en TD.
- **Effectifs des promotions**, dans cet ordre :
  1. admis Mon Master 2026 pour un M1, × 0,9 pour un M2 ;
  2. admis Parcoursup 2025 pour une première année de licence, BUT ou DEUST ;
  3. le rapprochement se fait par les mots de l'intitulé (Jaccard ≥ 0,5) ; à défaut, médiane SISE 2024-25 du niveau et de l'année ;
  4. à défaut, valeur fixe par type de diplôme (DU 20, ingénieur 16…). Une promotion compte au moins 8 étudiants.
- **Groupes** : un groupe PROMO par promotion. Les groupes TD comptent au plus 35 étudiants, les TP au plus 18, et chaque TP est enfant d'un TD quand la promotion en a. Un enseignement « au choix 1 sur N » donne un groupe OPTION par alternative, enfant de la promotion, avec une répartition égale des étudiants. Chaque étudiant fictif est inscrit dans sa promotion, un TD et un TP quand ils existent, et une option par choix.
- **Enseignants** : ils sont recrutés par composante selon la charge, en heures équivalent TD (1 h de CM = 1,5 h). Un titulaire assure 192 h, un vacataire 64 h, et une recrue sur quatre est vacataire. Chaque affectation (matière, type de séance, groupe) va au premier enseignant de la composante qui a encore de la place, de préférence un enseignant qui a déjà la matière.
- **Cibles des séances** : un CM s'adresse à la promotion, un TD aux groupes TD et un TP aux groupes TP. À défaut de groupe TP, le TP va aux groupes TD, puis à la promotion. Une matière à choix s'adresse à son groupe OPTION.
- **Salles** : un TP demande une salle spécialisée quand l'intitulé de la matière le désigne (expressions régulières de `generator/rooms.py`). Les types sont TP_INFO (informatique, données, programmation…), GYMNASE (sport, APS) et TP_LABO (chimie, biologie, physique…). Les autres séances vont en SALLE, ou en AMPHI au-delà de 48 étudiants. Le nombre de salles de chaque type est la charge hebdomadaire du semestre le plus chargé divisée par 42,5 h × 60 % d'occupation, sur 12 semaines d'enseignement. Les capacités suivent les quantiles de la taille des groupes qui utilisent ces salles. Chaque type a ses équipements.
- **Calendrier 2026-2027** : jours fériés légaux (Code du travail, art. L3133-1) et 8 décembre, Festa di a Nazione (annexe 2 des MCCC). Les dates des semestres (7 septembre au 15 janvier, 18 janvier au 30 juin), des vacances et des examens sont des hypothèses calquées sur un calendrier universitaire courant, et non les dates officielles.
- **Indisponibilités et préférences** :
  - chaque vacataire est indisponible deux jours par semaine ;
  - un titulaire sur quatre a une demi-journée de recherche par semaine ;
  - un enseignant sur dix part deux jours en colloque ;
  - 5 % des salles sont fermées une semaine pour maintenance ;
  - 40 % des enseignants ont une ou deux préférences (jour, demi-journée, priorité), sans matière.

  Les horaires sont à l'heure de Paris, avec le fuseau.
- **Comptes** : noms et prénoms fictifs, adresses en `exemple.test` (domaine réservé, RFC 2606). Le `password_hash` vaut `!`, ce qui ne correspond à aucun mot de passe bcrypt : aucun de ces comptes ne peut se connecter.

### Contrôles

- `generate.py` échoue si un groupe ne tient dans aucune salle du type demandé.
- `genere_controle_charge.csv` : 87 couples (groupe, semestre) sur 1506 dépassent 37,5 h par semaine, le maximum avec des séances de 1 h 30. Ils viennent des maquettes elles-mêmes : L1 LEA aux nombreuses options, BUT 1 GEA, DU de préparation aux concours, LP Banque. Ce sont des maquettes `a_verifier` ou des volumes que l'université étale sur plus de semaines. Le plus chargé des enseignants a 21,6 h par semaine.
- Test de faisabilité avec `dsatur@1`, composante par composante, sur la semaine 5 du semestre impair. Les heures de chaque affectation sont découpées en séances de 1 h 30, réparties également sur 14 semaines, avec une semaine de départ décalée d'une affectation à l'autre. Sans ce décalage, les arrondis tombent sur les mêmes semaines : la Faculté des Lettres passe de 934 à 1541 séances en semaine 5, et 272 restent non placées. Avec le décalage, 2995 séances sur 3004 sont placées :

  | Composante | Séances | Placées | Temps |
  | :--- | ---: | ---: | ---: |
  | Faculté des Sciences, Techniques et Santé | 939 | 939 | 303 s |
  | Faculté des Lettres, Langues, Arts, SHS | 934 | 926 | 354 s |
  | Faculté de Droit et de Science Politique | 363 | 362 | 62 s |
  | IUT de Corse | 297 | 297 | 39 s |
  | IAE Corse | 202 | 202 | 19 s |
  | INSPÉ de Corse | 142 | 142 | 11 s |
  | École d'ingénieurs Paoli Tech | 122 | 122 | 9 s |
  | Service Commun de la Formation Continue | 5 | 5 | 0 s |

  Les 8 séances non placées en Lettres correspondent aux 8 groupes d'options de la L1 LLCER, à qui il faut 26 séances dans une semaine qui n'a que 25 créneaux de 1 h 30.

## Sources

1. Università di Corsica, « Choisir une formation & candidater » (fiches diplômes). https://applisweb.universita.corsica/devu/fiches_diplomes/fiches_diplomes-front/index-front.php?id_site=1&acces=ok&id_art=389&id_rub=162&id_menu=2 (consulté le 2026-12-04).
2. Università di Corsica, Modalités de contrôle des connaissances et des compétences 2026-2027, PDF par formation : `https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=<fiche_id>&type=mccc&file=mccc.pdf` (consulté le 2026-12-04).
3. MESR, « Effectifs d'étudiants inscrits dans les établissements publics sous tutelle du ministère en charge de l'Enseignement supérieur », jeu `fr-esr-sise-effectifs-d-etudiants-inscrits-esr-public`, Licence Ouverte. https://data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-sise-effectifs-d-etudiants-inscrits-esr-public/
4. MESR, « Parcoursup 2025 - vœux de poursuite d'études et de réorientation dans l'enseignement supérieur et réponses des établissements », jeu `fr-esr-parcoursup`, Licence Ouverte. https://data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-parcoursup/
5. MESR, « MonMaster 2024, 2025 & 2026 - vœux de poursuite d'études et de réorientation en master et réponses des établissements », jeu `fr-esr-mon_master`, Licence Ouverte. https://data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-mon_master/
