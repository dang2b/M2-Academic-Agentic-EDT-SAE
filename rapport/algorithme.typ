#import "template.typ": *

#show: rapport.with(
  title: "Génération des emplois du temps",
  subtitle: "Groupe 3 — Projet B, modélisation et historique des algorithmes",
  date: "Version de travail — novembre 2026",
  unbreakable-tables: false,
)

= Le problème

*Entrée*, pour une semaine : les séances à placer (matière, type CM/TD/TP, profs, groupes, durée de 1 h ou 1 h 30, type de salle requis), les salles (capacité, type), la hiérarchie des groupes (promo → TD → TP), les indisponibilités des profs et des salles, les préférences des profs.

*Sortie* : pour chaque séance, un jour, une heure de début et une salle. Une séance impossible à placer est laissée de côté plutôt que de casser une règle.

*Grille* : du lundi au vendredi, 8 h 30–12 h et 13 h 30–18 h 30, au pas de 30 min. Un cours tient entièrement dans une demi-journée, soit 15 débuts possibles par jour pour 1 h et 13 pour 1 h 30. Le semestre est généré semaine par semaine.

= Contraintes et score

#table(
  columns: (1fr, 1.6fr, auto),
  [Contrainte], [Définition], [Coût],
  table.cell(colspan: 3)[*Dures* : une seule violation rend la solution invalide],
  [Prof], [un prof n'a jamais deux cours en même temps], [—],
  [Groupe], [deux cours simultanés n'ont pas d'étudiants en commun : un CM de promo bloque tous ses TD et TP, mais TD2 et un TP du TD1 peuvent avoir lieu en même temps], [—],
  [Salle], [une salle n'accueille qu'un cours à la fois, assez grande et du bon type (salle de TP)], [—],
  [Indisponibilités], [prof ou salle indisponible], [—],
  table.cell(colspan: 3)[*Souples* : mesurées par un score, à minimiser],
  [Trou], [attente entre deux cours d'une même journée, vue par chaque groupe le plus fin avec les cours de ses groupes parents. L'attente entre le matin et l'après-midi compte, mais pas la pause de midi, qu'aucun cours ne peut remplir : fin à 10 h puis reprise à 15 h 30 = 4 h de trou], [1 si < 1 h, sinon 3 / h],
  [Préférence], [cours d'un prof en dehors de ses jours ou demi-journées préférés], [1],
  [Équilibre], [écart entre les heures de cours d'un jour et la moyenne de la semaine], [1 / h],
)

Les trous ont le poids le plus fort : c'est le critère de confort le plus visible pour les étudiants.

*Complexité.* Si l'on ne garde que les conflits entre séances, placer $n$ séances sur $k$ créneaux revient à colorier un graphe avec $k$ couleurs, problème NP-complet. L'optimum est donc hors d'atteinte sur de grandes instances : on utilise des heuristiques et on les compare.

= Méthode de comparaison

- *Mêmes données* : chaque instance est stockée en JSON (`backend/scheduling/instances/`) ; tous les algorithmes tournent sur les mêmes fichiers.
- *Même juge* : un évaluateur unique compte les violations par type, les séances non placées et le score souple.
- *Classement* : d'abord le nombre de violations, puis les séances non placées, puis le score souple. Comparer les scores souples n'a de sens qu'entre solutions valides.
- *Hasard* : les algorithmes aléatoires tournent avec plusieurs graines (moyenne et écart-type) ; chaque résultat garde le commit qui l'a produit.
- *Historique* : une nouvelle version s'ajoute à côté de l'ancienne (`greedy@1`, `greedy@2`…), qui reste mesurée.

Commande : `python -m scheduling.benchmark` (depuis `backend/`).

= Historique des versions

#table(
  columns: (auto, 1.7fr, 1fr, 1fr),
  [Version], [Principe], [Complexité], [Limites],
  [`random@1` \ (référence)], [Heure et salle tirées au hasard pour chaque séance, sans aucune contrainte. Sert de plancher à battre.], [$O(n)$], [Presque jamais valide.],
  [`greedy@1`], [Séances les plus contraintes d'abord (moins de salles possibles, puis plus de conflits, puis plus longues) ; chacune prend le premier créneau libre de la semaine et la plus petite salle qui convient ; aucun retour arrière.], [$O(n log n)$ pour le tri, puis $O(n dot S dot (R + n))$ au pire ($S$ débuts possibles, $R$ salles)], [Ne revient jamais sur un choix : peut laisser des séances non placées alors qu'une solution existe. Remplit le début de semaine en premier.],
  [`dsatur@1`], [Coloration de graphe DSatur adaptée : la séance qui a le *moins de placements encore possibles* (créneau + salle libre) passe en premier, et ce classement est *recalculé après chaque placement*. Elle prend ensuite le premier créneau libre, comme le glouton : seule la règle d'ordre change.], [$O(n^2 dot S dot (R + n))$ au pire, soit environ $n$ fois le glouton], [Plus lent (≈ 100 fois sur 34 séances). Remplit toujours le début de semaine en premier.],
  [`annealing@1`], [Recuit simulé à partir de la solution DSatur. *Mouvement* : une séance tirée au hasard est déplacée vers un autre créneau où elle tient (profs, groupes, salle libres), donc aucune contrainte dure n'est jamais cassée. *Coût* : score souple + 100 par séance non placée. *Acceptation* (Metropolis) : un mouvement qui améliore est gardé ; un mouvement qui dégrade de $Delta$ est gardé avec la probabilité $e^(-Delta \/ T)$. *Refroidissement* géométrique de $T_0$ à $T_0 dot 10^(-3)$ en 10 000 itérations, $T_0$ calibré pour accepter une dégradation moyenne une fois sur deux au départ. La meilleure solution vue est rendue.], [$O("itérations" times (S dot (R + n) + G dot n))$], [Résultat aléatoire (dépend de la graine). Environ 2 s par exécution. Exploite les failles du score (voir ci-dessous).],
  [`genetic@1`], [Algorithme génétique. *Population* : 30 emplois du temps valides (DSatur, et 29 copies brouillées par 30 déplacements aléatoires). *Sélection* par tournoi de 3. *Croisement* : chaque séance, dans un ordre aléatoire, prend le créneau et la salle du parent A ou du parent B (pile ou face) ; si la place est déjà prise dans l'enfant, celle de l'autre parent ; sinon une place libre au hasard. L'enfant est donc toujours valide. *Mutation* : 2 déplacements aléatoires, comme le recuit. *Élitisme* : les 2 meilleurs sont gardés. Budget : 30 × 300 générations ≈ 9 000 évaluations, comparable au recuit.], [$O("générations" times "population" times (n dot S dot (R + n) + G dot n))$], [Environ 2 fois plus lent que le recuit (croisements et réparations). Résultat plus dispersé selon la graine.],
)

== Exemple : le glouton sur la petite instance

Instance de test `tiny` : une promo (60 étudiants) avec TD1, TD2 et un groupe de TP sous TD1 ; deux profs, dont Bob indisponible le lundi matin ; un amphi, une salle de 35 places, une salle de TP.

#block(breakable: false)[
#table(
  columns: (auto, 1fr, 1fr),
  [Lundi], [Cours], [Salle],
  [8 h 30 – 10 h], [CM promo (Alice)], [amphi],
  [10 h – 11 h 30], [TP du TD1 (Alice)], [salle de TP],
  [13 h 30 – 15 h], [TD1 (Bob)], [salle 35 places],
  [15 h – 16 h], [TD2 (Bob)], [salle 35 places],
)
]

Toutes les contraintes dures sont respectées et il n'y a aucun trou, mais *tout est placé le lundi* : le glouton prend toujours le premier créneau libre. C'est la faiblesse que les versions suivantes devront corriger.

= Résultats

#table(
  columns: (auto, auto, auto, auto, auto, auto, auto),
  [Instance], [Algorithme], [Exécutions], [Valides], [Violations], [Non placées], [Score souple],
  [`tiny`], [`random@1`], [5], [0 %], [2,8], [0], [11,18 ± 3,52],
  [`tiny`], [`greedy@1`], [1], [100 %], [0], [0], [22,70],
  [`tiny`], [`dsatur@1`], [1], [100 %], [0], [0], [18,20],
  [`tiny`], [`annealing@1`], [5], [100 %], [0], [0], [6,60 ± 0],
  [`tiny`], [`genetic@1`], [5], [100 %], [0], [0], [6,60 ± 0],
  [`demo`], [`random@1`], [5], [0 %], [46,6], [0], [153,10 ± 48,86],
  [`demo`], [`greedy@1`], [1], [100 %], [0], [0], [132,60],
  [`demo`], [`dsatur@1`], [1], [100 %], [0], [0], [140,20],
  [`demo`], [`annealing@1`], [5], [100 %], [0], [0], [*12,60 ± 1,30*],
  [`demo`], [`genetic@1`], [5], [100 %], [0], [0], [21,76 ± 4,90],
  [`tight`], [`random@1`], [5], [0 %], [56,8], [0], [153,10 ± 48,86],
  [`tight`], [`greedy@1`], [1], [0 %], [0], [*7*], [127,00],
  [`tight`], [`dsatur@1`], [1], [100 %], [0], [*0*], [124,90],
  [`tight`], [`annealing@1`], [5], [100 %], [0], [0], [*26,66 ± 3,99*],
  [`tight`], [`genetic@1`], [5], [100 %], [0], [0], [34,26 ± 4,65],
)

Instances : `demo` est une semaine réaliste d'une promo de L3 (34 séances, 7 profs, 6 salles) ; `tight` est la même semaine avec moins de ressources (une seule salle de TD et un seul labo, Robert disponible seulement le lundi et le vendredi, Petit, Bernard et Leroy absents un ou deux jours).

- Sur les instances faciles, glouton et DSatur placent tout ; le hasard obtient un meilleur score souple parce qu'il étale les cours, mais ses solutions sont invalides.
- Sur `tight`, *le glouton laisse 7 séances de côté* (les 6 TP Réseaux de Robert et un TP de bases de données) : son ordre, fixé au départ, ne voit pas que Robert ne vient que deux jours, et le labo est déjà pris quand vient le tour de ses TP. *DSatur les place toutes*, parce qu'il traite toujours d'abord la séance qui a le moins d'options.
- Ce gain se paie en temps de calcul (0,35 s contre 0,003 s), négligeable ici mais à surveiller sur de grandes instances.
- *Le recuit divise le score souple par 5 à 10* (140,2 → 12,6 sur `demo`, 124,9 → 26,7 sur `tight`) en restant valide : il répartit les cours sur la semaine et ne laisse *aucun trou*, en collant les cours de part et d'autre de la pause de midi. Il coûte environ 2 s par exécution, et son résultat varie selon la graine (écart-type de 1,3 à 4,0 points).
- *Une limite révélée puis corrigée* : avec la première définition, un trou n'était compté qu'à l'intérieur d'une demi-journée. Le recuit, qui optimise exactement le score qu'on lui donne, produisait alors des journées « cours à 8 h 30, puis rien jusqu'à 15 h 30 » non pénalisées. L'attente entre le matin et l'après-midi compte désormais (pause de midi exclue). Avant la correction, le recuit obtenait 8,0 sur `demo` ; après, 12,6 : il garde 0 trou mais doit accepter un peu plus de déséquilibre.
- La nouvelle définition pèse surtout sur le glouton et DSatur (environ +40 points), qui ne cherchent pas à éviter les trous. Sur `demo`, le glouton passe même devant DSatur (132,6 contre 140,2) : leur ordre sur le score souple est un effet de bord, ni l'un ni l'autre ne l'optimisant.
- *Recuit contre génétique* (même solution de départ, budget d'environ 10 000 évaluations chacun, 5 graines) : le recuit l'emporte sur `demo` (12,6 contre 21,8) et sur `tight` (26,7 contre 34,3), en deux fois moins de temps (environ 2 s contre 4,5 s), avec moins de dispersion. Sur `tiny`, les deux trouvent la même solution. Explication probable : le croisement mélange deux emplois du temps place par place, et une séance déplacée vers le créneau de l'autre parent casse souvent l'organisation des journées qui donnait un bon score ; une bonne partie de chaque génération sert donc à réparer plutôt qu'à améliorer. Le recuit, lui, consacre chaque évaluation à un petit ajustement d'une seule solution.

Les jeux de données de tailles croissantes viendront du générateur.

== Passage à l'échelle

Pour mesurer la croissance sans attendre les données réelles, `scheduling/scaling.py` réplique l'instance `demo` $k$ fois (chaque copie a ses groupes, profs et séances). Deux variantes : *salles propres* (chaque copie a ses salles, la difficulté par copie reste celle de `demo`) et *salles partagées* (les copies se disputent les mêmes salles, le problème durcit en grandissant). Un seul cœur, exécutions en série, 3 graines pour les algorithmes aléatoires ; données dans `rapport/donnees/scalabilite-*.csv`.

*Salles propres* (temps en secondes, score souple entre parenthèses ; toutes les séances placées, aucune violation) :

#table(
  columns: (auto, auto, auto, auto, auto),
  [Séances], [`greedy@1`], [`dsatur@1`], [`annealing@1`], [`genetic@1`],
  [34], [0,001 (132,6)], [0,09 (140,2)], [2,1 (12,1)], [4,3 (18,7)],
  [136], [0,005 (549,9)], [1,7 (553,6)], [7,8 (76,1)], [13,5 (161,7)],
  [544], [0,03 (2196)], [37,8 (2124)], [104,8 (515)], [120,3 (970)],
  [*Exposant*], [1,25], [*2,18*], [1,41], [1,20],
)

L'exposant est celui de $"temps" tilde "séances"^a$, ajusté sur 5 tailles. Le glouton jusqu'à 1 088 séances reste sous 0,11 s ; *DSatur est quadratique* (204 s pour 1 088 séances) : il recalcule le degré de saturation de toutes les séances restantes à chaque placement. Recuit et génétique croissent moins vite que DSatur, mais coûtent de 100 à 120 s dès 544 séances, car chaque évaluation recalcule le score entier. Le recuit garde son avantage de qualité (515 contre 970 pour le génétique, 2 124 pour DSatur).

*Salles partagées* : à 136 séances, *environ 25 séances restent non placées, quel que soit l'algorithme* (environ 115 à 272 séances) : c'est la capacité des salles qui est saturée, pas une faiblesse d'un algorithme. Le génétique devient très lent (245 s à 272 séances, exposant 2,1 contre 1,2 avec salles propres) parce que ses réparations échouent plus souvent.

Limites : les copies sont indépendantes (les vraies promos partagent des profs et des cours), une seule machine (un portable avec d'autres programmes ouverts), peu de graines, et l'exposant d'une mesure sur 4 à 6 tailles reste indicatif. Les données générées de Thomas sont mesurées dans la section suivante.

== Sur les données générées de l'Université de Corse

`scheduling/real_data.py` construit la semaine du 2 au 6 novembre 2026 (8#super[e] semaine d'enseignement du semestre 1, sans jour férié) à partir de `data/genere_*.csv`, sans base de données : 207 salles, et pour chaque affectation, un nombre de séances de 1 h 30 qui répartit ses heures sur les semaines du semestre (arrondi cumulé, décalé d'une affectation à l'autre). Trois périmètres : le *Master Informatique* (52 séances, 4 groupes), la *Faculté des Sciences, Techniques et Santé* (835 séances, 168 groupes) et *toute l'université* (2 615 séances, 643 groupes, 691 enseignants). Aucune séance n'est sans salle possible (capacité ou type). Les indisponibilités des enseignants et des salles de la semaine sont reprises.

#table(
  columns: (auto, auto, auto, auto, auto),
  [Instance], [`greedy@1`], [`dsatur@1`], [`annealing@1`], [`genetic@1`],
  [Master Informatique (52)], [0,003 s ; 94,8], [0,19 s ; 97,8], [2,2 s ; *23,2*], [4,6 s ; 38,4],
  [Sciences (835)], [0,04 s ; *1 non placée*], [68 s ; 2 560], [176 s ; *935*], [189 s ; 1 476],
  [Université (2 615)], [0,15 s ; *4 non placées*], [975 s ; 9 924], [non mesuré], [non mesuré],
)

Temps de calcul, puis score souple. Le hasard est invalide partout (60 violations dures sur 52 séances, 1 159 sur 835). Moyennes sur 5 graines pour l'instance de 52 séances, 3 pour le recuit et le génétique sur 835 séances (limite de 300 s), une exécution pour les algorithmes déterministes.

- *Le glouton est quasi instantané mais laisse des séances de côté* dès que les indisponibilités pèsent : les 4 séances non placées de l'université appartiennent à 3 enseignants qui n'ont que 2 ou 3 séances, mais sont indisponibles 1 200 minutes sur 2 850. Son ordre fixe les traite trop tard. Les scores souples du glouton ne sont pas comparables à ceux des autres, puisque des séances manquent.
- *DSatur place tout, mais il ne passe pas à l'échelle* : 68 s pour 835 séances et 975 s (16 min) pour 2 615, soit un exposant d'environ 2,3 (le même ordre que l'exposant de 2,18 mesuré sur les instances répliquées). Il recalcule les placements possibles de toutes les séances restantes à chaque pas, sur 207 salles. Une version `dsatur@2` qui ne met à jour que les séances touchées par le dernier placement est la première amélioration à faire.
- *Le recuit reste le meilleur* : il divise le score de DSatur par 2,7 sur 835 séances (935 contre 2 560) et par 4,2 sur 52 séances, au prix de 176 s. Le génétique est moins bon (1 476) et plus lent, comme sur les instances de test.
- *Le recuit n'a pas été mesuré sur l'université* : il part de DSatur (16 min) et ses 10 000 itérations coûteraient plus encore. Il faudrait d'abord `dsatur@2`.

Limites : une seule semaine (la 8#super[e]) et un seul état de la répartition des volumes ; les heures arrondies à 1 h 30 (11 h donnent 7 séances, soit 10,5 h) ; les salles spécialisées sont aussi utilisables par les séances sans type demandé, ce qui facilite un peu le problème ; la signification de la priorité des préférences (1 à 3) n'est pas documentée, elle est lue comme « plus grand = plus important » ; une seule machine, avec d'autres programmes ouverts. Les mesures sont dans `rapport/donnees/benchmark-donnees-generees.csv` (commit `835c4c4-dirty` : le chargeur n'était pas encore commité), reproductibles par `python -m scheduling.real_data --export` puis `python -m scheduling.benchmark -i real_small real_medium real_large`.

= Questions ouvertes

- Le poids de l'équilibre (8,4 points pour le glouton sur `tiny`) risque d'écraser celui des trous sur de petites semaines : à revoir avec les résultats sur les grandes instances.
- Le génétique ferait-il mieux avec un croisement qui respecte la structure (échanger des journées entières, ou tout l'emploi du temps d'un groupe, plutôt que des séances isolées), une population plus grande ou plus de générations ? Ce serait `genetic@2`, à comparer au même budget.
- Glouton et DSatur entassent les cours en début de semaine. Choisir le créneau le moins chargé plutôt que le premier corrigerait-il le déséquilibre ? Ce serait `greedy@2` et `dsatur@2`.
- Écart avec le plan initial : DSatur devait attribuer les salles après coup, créneau par créneau. Avec des cours de 1 h et 1 h 30 qui se chevauchent partiellement, la salle est choisie en même temps que le créneau.
