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
- **Absent des sources publiques**, et donc à générer : enseignants et affectations, salles et capacités, taille et découpage des groupes de TD/TP, calendrier des semaines (l'annexe 2 des MCCC le donne en couleurs, ce qui ne s'extrait pas de façon fiable).
- `formations.csv` contient aussi des formations sans MCCC 2026-2027 (`mccc_annee` vide) : leur dernière fiche est en ligne, mais rien ne garantit qu'elles ouvrent cette année.
- Effectifs SISE de 2024-25 et capacités Parcoursup / Mon Master : ce sont des ordres de grandeur pour dimensionner les promotions, pas les effectifs de 2026-2027.

## Sources

1. Università di Corsica, « Choisir une formation & candidater » (fiches diplômes). https://applisweb.universita.corsica/devu/fiches_diplomes/fiches_diplomes-front/index-front.php?id_site=1&acces=ok&id_art=389&id_rub=162&id_menu=2 (consulté le 2026-12-04).
2. Università di Corsica, Modalités de contrôle des connaissances et des compétences 2026-2027, PDF par formation : `https://applisweb.universita.corsica/devu/fiches_diplomes/include/telecharger.php?id=<fiche_id>&type=mccc&file=mccc.pdf` (consulté le 2026-12-04).
3. MESR, « Effectifs d'étudiants inscrits dans les établissements publics sous tutelle du ministère en charge de l'Enseignement supérieur », jeu `fr-esr-sise-effectifs-d-etudiants-inscrits-esr-public`, Licence Ouverte. https://data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-sise-effectifs-d-etudiants-inscrits-esr-public/
4. MESR, « Parcoursup 2025 - vœux de poursuite d'études et de réorientation dans l'enseignement supérieur et réponses des établissements », jeu `fr-esr-parcoursup`, Licence Ouverte. https://data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-parcoursup/
5. MESR, « MonMaster 2024, 2025 & 2026 - vœux de poursuite d'études et de réorientation en master et réponses des établissements », jeu `fr-esr-mon_master`, Licence Ouverte. https://data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-mon_master/
