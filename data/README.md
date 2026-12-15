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
| `genere_teaching_assignments.csv` | 9926 | `teaching_assignments` (PR #52) | `session_type_code` au lieu de `session_type_id` |
| `genere_calendar_periods.csv` | 16 | `calendar_periods` (PR #52) | `source` en plus : texte de loi, MCCC ou hypothèse |
| `genere_controle_charge.csv` | 1506 | aucune | Contrôle : heures par semaine de chaque groupe feuille, par semestre |

Les colonnes en plus servent à relire les données ; le chargement les ignore. Les codes (`session_type_code`, `role_code`) sont remplacés au chargement par les id des données de référence de la migration `0002`.

### Charger les données en base

```bash
docker compose up -d --build                           # migre la base ; data/ est monté en lecture seule sur /data
docker compose exec backend python -m load_generated   # charge data/genere_*.csv
python data/generate.py                                # facultatif, avant le chargement : régénère les CSV (même graine, mêmes fichiers)
```

`backend/load_generated.py` :
- remplit chaque table depuis `genere_<table>.csv`, les tables parentes d'abord ;
- écrit tout en une seule transaction : si une ligne est refusée, rien n'est chargé ;
- ignore les colonnes de relecture et remplace les codes par les id ;
- recale les séquences des id, pour que les lignes créées ensuite par l'API ne prennent pas un id déjà chargé ;
- refuse de charger dans une base déjà remplie. Seules `users` et `user_roles` peuvent déjà contenir des lignes, celles du compte admin de démo. Pour recharger, il faut repartir d'une base vide : `docker compose down -v` supprime toutes les données de la base locale ;
- signale et ignore un fichier dont la table n'existe pas encore en base : `calendar_periods` et `teaching_assignments` arrivent avec la PR #52.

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
- **Calendrier 2026-2027** : jours fériés légaux (Code du travail, art. L3133-1) et 8 décembre, Festa di a Nazione (annexe 2 des MCCC). Les dates des semestres (7 septembre au 15 janvier, 18 janvier au 30 juin), des vacances et des examens sont des hypothèses calquées sur un calendrier universitaire courant, et non les dates officielles. Les dates des cours et des examens n'ont pas de table : elles restent dans `SEMESTERS`, dans `generator/calendar.py`.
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

Toutes les données réelles viennent de sources publiques. Les pages de l'université ont été consultées le 2026-12-04, et les jeux du ministère interrogés le même jour par l'API Opendatasoft `https://data.enseignementsup-recherche.gouv.fr/api/explore/v2.1/catalog/datasets/<jeu>/records`, filtrée sur l'Université de Corse.

### Università di Corsica

1. « Choisir une formation & candidater » : le catalogue des fiches diplômes (`formations.csv`). https://applisweb.universita.corsica/devu/fiches_diplomes/fiches_diplomes-front/index-front.php?id_site=1&acces=ok&id_art=389&id_rub=162&id_menu=2
   - Chaque fiche se lit à l'adresse `https://applisweb.universita.corsica/devu/fiches_diplomes/fiches_diplomes-front/fiche_integree-front.php?id_fiche_diplome=<fiche_id>&id_site=1`. L'adresse de chaque formation est dans la colonne `url_fiche` de `formations.csv`.
2. Modalités de contrôle des connaissances et des compétences (MCCC) 2026-2027, un PDF par formation : `https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=<fiche_id>&type=mccc&file=mccc.pdf`.
   - L'annexe « Les maquettes de formation » donne `maquettes.csv`. Les 75 PDF extraits sont listés ci-dessous, et l'adresse est aussi dans la colonne `url_mccc` de `formations.csv`.
   - L'annexe 2 (calendrier) donne le 8 décembre, Festa di a Nazione, comme jour non travaillé.

### Ministère de l'Enseignement supérieur (open data, Licence Ouverte)

3. « Effectifs d'étudiants inscrits dans les établissements publics sous tutelle du ministère en charge de l'Enseignement supérieur », jeu `fr-esr-sise-effectifs-d-etudiants-inscrits-esr-public` (`effectifs_sise_2024-25.csv`). https://data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-sise-effectifs-d-etudiants-inscrits-esr-public/
4. « Parcoursup 2025 - vœux de poursuite d'études et de réorientation dans l'enseignement supérieur et réponses des établissements », jeu `fr-esr-parcoursup` (`capacites_parcoursup_2025.csv`). https://data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-parcoursup/
5. « MonMaster 2024, 2025 & 2026 - vœux de poursuite d'études et de réorientation en master et réponses des établissements », jeu `fr-esr-mon_master` (`capacites_monmaster.csv`). https://data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-mon_master/

### Calendrier

6. Code du travail, article L3133-1 : liste des fêtes légales (`genere_calendar_periods.csv`, lignes `PUBLIC_HOLIDAY`). Fiche du ministère du Travail « Les jours fériés et les ponts » : https://code.travail.gouv.fr/fiche-ministere-travail/les-jours-feries-et-les-ponts

### Les 75 PDF de MCCC extraits

| PDF (`source_fiche_id`) | Composante | Formation | Année du PDF | Enseignements extraits |
| :--- | :--- | :--- | :--- | ---: |
| [541](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=541&type=mccc&file=mccc.pdf) | Service Commun de la Formation Continue | Diplôme d'Université Approche Osthéopatique en Santé de la Femme | non indiquée | 13 |
| [542](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=542&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Licence Information - Communication | 2026-2027 | 115 |
| [543](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=543&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Licence Histoire | 2026-2027 | 121 |
| [544](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=544&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Licence Sciences de l’Education et de la Formation | 2026-2027 | 181 |
| [545](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=545&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Licence Lettres | 2026-2027 | 125 |
| [546](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=546&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Licence Arts | 2026-2027 | 123 |
| [547](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=547&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Licence Arts | 2026-2027 | 109 |
| [548](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=548&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Licence Langues, Littératures et Civilisations Etrangères et Régionales | 2026-2027 | 119 |
| [549](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=549&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Licence Langues, Littératures et Civilisations Etrangères et Régionales | 2026-2027 | 161 |
| [550](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=550&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Licence Langues Etrangères Appliquées | 2026-2027 | 349 |
| [551](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=551&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Licence Langues, Littératures et Civilisations Etrangères et Régionales | 2026-2027 | 167 |
| [552](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=552&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Master Sciences de l’Education et de la Formation | 2026-2027 | 93 |
| [553](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=553&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Master Information, Communication | 2026-2027 | 100 |
| [554](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=554&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Master Lettres | 2026-2027 | 46 |
| [555](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=555&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Master Histoire | 2026-2027 | 47 |
| [556](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=556&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Master Langues Etrangères Appliquées | 2026-2027 | 212 |
| [557](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=557&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Master Langues, Littératures et Civilisations Etrangères et Régionales | 2026-2027 | 27 |
| [558](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=558&type=mccc&file=mccc.pdf) | Faculté des Lettres, Langues, Arts, Sciences Humaines et Sociales | Master Direction de Projets ou Etablissements Culturels | 2026-2027 | 68 |
| [560](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=560&type=mccc&file=mccc.pdf) | INSPÉ de Corse | Licence Professorat des écoles | 2026-2027 | 81 |
| [562](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=562&type=mccc&file=mccc.pdf) | IUT de Corse | Diplôme Spécialisation Professionnelle Assistance à la conception numérique et à la réalisation d’objets 3D | non indiquée | 19 |
| [564](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=564&type=mccc&file=mccc.pdf) | IAE Corse - École de management et d'économie | Master Management | 2026-2027 | 185 |
| [565](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=565&type=mccc&file=mccc.pdf) | IAE Corse - École de management et d'économie | Licence Professionnelle Métiers du Tourisme, Commercialisation des produits Touristiques | 2026-2027 | 45 |
| [566](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=566&type=mccc&file=mccc.pdf) | IAE Corse - École de management et d'économie | Master Tourisme | 2026-2027 | 162 |
| [567](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=567&type=mccc&file=mccc.pdf) | IAE Corse - École de management et d'économie | Master Management et Administration des Entreprises | 2026-2027 | 120 |
| [568](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=568&type=mccc&file=mccc.pdf) | IAE Corse - École de management et d'économie | Master Economie | 2026-2027 | 101 |
| [570](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=570&type=mccc&file=mccc.pdf) | IAE Corse - École de management et d'économie | Licence Economie et Gestion | 2026-2027 | 109 |
| [571](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=571&type=mccc&file=mccc.pdf) | IUT de Corse | Bachelor Métiers de la Transition et de l’Efficacité Energétiques | non indiquée | 44 |
| [573](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=573&type=mccc&file=mccc.pdf) | IUT de Corse | Bachelor Techniques de Commercialisation | non indiquée | 161 |
| [575](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=575&type=mccc&file=mccc.pdf) | IUT de Corse | Bachelor Gestion des Entreprises et des Administrations | non indiquée | 107 |
| [576](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=576&type=mccc&file=mccc.pdf) | IUT de Corse | Bachelor Génie Biologique | non indiquée | 89 |
| [577](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=577&type=mccc&file=mccc.pdf) | IUT de Corse | Bachelor Génie Biologique | non indiquée | 37 |
| [578](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=578&type=mccc&file=mccc.pdf) | IUT de Corse | Bachelor Génie Civil et Construction | non indiquée | 40 |
| [579](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=579&type=mccc&file=mccc.pdf) | IUT de Corse | Bachelor Métiers du Multimédia et de l'Internet | non indiquée | 36 |
| [580](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=580&type=mccc&file=mccc.pdf) | IUT de Corse | Licence Professionnelle Techniques du Son et de l'Image | non indiquée | 32 |
| [581](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=581&type=mccc&file=mccc.pdf) | IUT de Corse | Licence Professionnelle Assurance, Banque, Finance | non indiquée | 29 |
| [582](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=582&type=mccc&file=mccc.pdf) | IUT de Corse | Bachelor Hygiène Sécurité Environnement | non indiquée | 38 |
| [583](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=583&type=mccc&file=mccc.pdf) | IUT de Corse | Diplôme d'Université Créations et Techniques Audiovisuelles et Cinématographiques de Corse | non indiquée | 23 |
| [584](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=584&type=mccc&file=mccc.pdf) | IUT de Corse | Diplôme d'Etablissement Etudiant-Entrepreneur | non indiquée | 2 |
| [586](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=586&type=mccc&file=mccc.pdf) | Faculté de Droit et de Science Politique | Capacité Droit | 2026-2027 | 20 |
| [587](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=587&type=mccc&file=mccc.pdf) | Faculté de Droit et de Science Politique | Licence Droit | 2026-2027 | 144 |
| [588](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=588&type=mccc&file=mccc.pdf) | Faculté de Droit et de Science Politique | Licence Administration publique | 2026-2027 | 104 |
| [590](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=590&type=mccc&file=mccc.pdf) | Faculté de Droit et de Science Politique | Licence Professionnelle Métiers du Notariat | 2026-2027 | 156 |
| [592](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=592&type=mccc&file=mccc.pdf) | Faculté de Droit et de Science Politique | Master Droit du Numérique | 2026-2027 | 62 |
| [593](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=593&type=mccc&file=mccc.pdf) | Faculté de Droit et de Science Politique | Master Justice, Procès et Procédures | 2026-2027 | 66 |
| [594](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=594&type=mccc&file=mccc.pdf) | Faculté de Droit et de Science Politique | Master Droit des Affaires | 2026-2027 | 72 |
| [595](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=595&type=mccc&file=mccc.pdf) | Faculté de Droit et de Science Politique | Master Droit des Affaires | 2026-2027 | 45 |
| [597](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=597&type=mccc&file=mccc.pdf) | Faculté de Droit et de Science Politique | Master Droit Public | 2026-2027 | 134 |
| [598](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=598&type=mccc&file=mccc.pdf) | Faculté de Droit et de Science Politique | Préparation aux concours administratifs et Classe préparatoire intégrée à l'IRA | non indiquée | 19 |
| [603](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=603&type=mccc&file=mccc.pdf) | École d'ingénieurs Paoli Tech | Diplôme d'Université Habilitation à la Maîtrise d'Oeuvre en son Nom Propre | 2026-2027 | 18 |
| [605](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=605&type=mccc&file=mccc.pdf) | École d'ingénieurs Paoli Tech | Diplôme d'Ingénieur Ingénieur spécialité Énergétique | 2026-2027 | 109 |
| [606](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=606&type=mccc&file=mccc.pdf) | INSPÉ de Corse | Master Enseignement et Education - Professorat des écoles | 2026-2027 | 84 |
| [608](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=608&type=mccc&file=mccc.pdf) | École d'ingénieurs Paoli Tech | Diplôme d'Ingénieur Ingénieur spécialité Agronomie | 2026-2027 | 55 |
| [610](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=610&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Diplôme d'Etudes Universitaires Scientifiques et Techniques Analyses des milieux biologiques | 2026-2027 | 134 |
| [611](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=611&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Diplôme d'Université Danse | 2026-2027 | 83 |
| [612](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=612&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Diplôme de Formation Générale en Sciences Médicales Diplôme de Formation Générale en Sciences Médicales | 2026-2027 | 40 |
| [613](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=613&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Diplôme d'Etat Infirmier | 2026-2027 | 66 |
| [615](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=615&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Licence Sciences de la Vie option Accès Santé | 2026-2027 | 105 |
| [617](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=617&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Master Gestion de l'Environnement | 2026-2027 | 79 |
| [620](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=620&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Licence Sciences et Technologies | 2026-2027 | 156 |
| [621](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=621&type=mccc&file=mccc.pdf) | INSPÉ de Corse | Master Enseignement et Education - Conseiller Principal d'Education | 2026-2027 | 89 |
| [622](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=622&type=mccc&file=mccc.pdf) | INSPÉ de Corse | Master Enseignement et Education - Professorat du Second Degré | 2026-2027 | 75 |
| [627](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=627&type=mccc&file=mccc.pdf) | INSPÉ de Corse | Master Enseignement et Education - Professorat du Second Degré | 2026-2027 | 38 |
| [628](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=628&type=mccc&file=mccc.pdf) | INSPÉ de Corse | Master Enseignement et Education - Professorat du Second Degré | 2026-2027 | 34 |
| [630](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=630&type=mccc&file=mccc.pdf) | INSPÉ de Corse | Master Enseignement et Education - Professorat du Second Degré | 2026-2027 | 38 |
| [634](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=634&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Licence Sciences et Techniques des Activités Physiques et Sportives : Education et Motricité | 2026-2027 | 125 |
| [637](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=637&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Master Risques et Environnement | 2026-2027 | 98 |
| [641](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=641&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Master Informatique | 2026-2027 | 190 |
| [642](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=642&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Licence Sciences et Techniques des Activités Physiques et Sportives : Education et Motricité | 2026-2027 | 111 |
| [643](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=643&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Licence Sciences et Technologies | 2026-2027 | 1 |
| [644](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=644&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Master Gestion de l'Environnement | 2026-2027 | 90 |
| [646](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=646&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Licence Sciences de la Vie | 2026-2027 | 185 |
| [647](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=647&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Licence Professionnelle Electricité et électronique | 2026-2027 | 50 |
| [648](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=648&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Master Gestion de l'Environnement | 2026-2027 | 90 |
| [649](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=649&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Master Sciences et Technologie de l'Agriculture, de l'Alimentation et de l'Environnement | 2026-2027 | 88 |
| [650](https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=650&type=mccc&file=mccc.pdf) | Faculté des Sciences, Techniques et Santé | Diplôme d'Etat Infirmier de Bloc Opératoire | 2026-2027 | 17 |

Les autres fiches dont `maquettes_source_fiche_id` est rempli renvoient à l'un de ces PDF, qu'elles partagent avec un autre parcours de la même mention.
