#import "template.typ": *

#show: rapport.with(
  title: "Notre architecture agentique",
  subtitle: "Groupe 3 — Projet B (emplois du temps), approche agentique",
  date: "Version de travail — décembre 2026",
  unbreakable-tables: false,
)

L'équipe n'a pas un outillage homogène : une partie utilise Claude Code, une autre d'autres outils. Ce document décrit d'abord ce qui est commun à tous, puis chaque configuration individuelle.

= Socle commun à l'équipe

#table(
  columns: (auto, 1fr),
  [Élément], [Rôle],
  [`AGENTS.md` (versionné)], [Contexte lu par l'agent à chaque session : stack, conventions de code, règles de sécurité, ce qu'il faut demander avant de faire.],
  [Branches et PR], [`feature/*` → `dev` → `main`. Tout passe par une PR relue par un humain.],
  [Trailers de commit], [`IA: genere` / `IA: retouche` / rien : origine de chaque ligne de code, pour mesurer les retouches et les bugs.],
  [Journal `ia.csv` et `dfs.csv`], [Une ligne par tâche : temps, interventions humaines, tokens, coût. Écrite par l'agent en fin de tâche, dans `dfs.csv` pour les membres DFS.],
  [Tests], [pytest sur le vrai PostgreSQL. CI à venir.],
)

= Daniel : Claude Code

== Composants

#table(
  columns: (auto, 1fr, auto),
  [Composant], [Configuration], [Utilisé ?],
  [Agent principal], [Claude Code, extension VS Code], [oui],
  [Modèle], [Claude Opus 5.5, effort moyen, fixé pour le projet : adapté à un gros projet, avec des tâches longues et beaucoup de composants à prendre en compte. Sonnet 5.5 pour les questions hors code.], [oui],
  [Autonomie], [L'agent modifie les fichiers et lance les commandes sans demander de confirmation. Seuls le commit et le push attendent l'accord de l'humain.], [oui],
  [Contexte projet], [`AGENTS.md` (commun)], [oui],
  [Contexte personnel], [Fichier global : langue, réponses courtes, environnement (Ubuntu, GPU), commandes à donner sur une ligne], [oui],
  [Outils web], [Recherche et lecture de pages, pour vérifier les sources du rapport], [oui],
  [Skills], [`claude-api` (tarifs des modèles pour le calcul du coût) ; 25 skills d'ingénierie du plugin agent-skills @osmani2026agentskills (spec, plan, tests, revue…). Seule `claude-api` a été appelée : aucune skill du plugin n'a servi], [1 sur 26],
  [Sous-agents], [Intégrés : exploration, planification, usage général. Plugin agent-skills : relecteur de code, auditeur sécurité, ingénieur test, auditeur performance web @claudecode2026subagents. *Jusqu'à la tâche « mesure de scalabilité » : aucun lancé*, dans toutes les sessions du projet (vérifié dans les transcripts). *À partir de cette tâche : délégation* chaque fois qu'elle sert (gros parcours de fichiers, grosses modifications, relecture indépendante, tests), sans demander d'accord préalable ; une simple question reste traitée par l'agent seul], [non, puis oui],
  [Hooks], [Un hook personnel au démarrage (réseau utilisé) ; aucun hook propre au projet], [non (projet)],
  [Mémoire persistante], [Disponible, vide pour ce projet], [non],
)

== Boucle de travail

#align(center, block(inset: 8pt, stroke: 0.4pt + luma(160), radius: 3pt)[
  *mise en contexte* (documents, décisions, contraintes) → pour chaque tâche, une par une : l'agent exécute → *vérification et validation humaines* → commit et push *après accord* → PR relue → fusion dans `dev` → ligne de journal
])

Les tâches sont confiées une à la fois plutôt qu'en un seul gros prompt : chaque résultat est vérifié avant de passer à la suite. Les actions sensibles (suppression de données, ajout de dépendance, modification du socle commun) demandent une confirmation, comme le prévoit `AGENTS.md`. L'agent ne pousse jamais directement sur `main` ou `dev`.

À partir de la tâche « mesure de scalabilité », la boucle change : l'agent principal garde la conception et l'intégration, et délègue à des sous-agents, chacun avec son propre contexte, ce qui se mène à part : un parcours large du code, une relecture indépendante avant la PR (relecteur du plugin), l'écriture de tests, une vérification de sécurité. Ils peuvent travailler pendant que l'agent principal poursuit autre chose. L'humain valide toujours chaque tâche. Le journal enregistre le nombre de sous-agents, leur modèle, leurs tokens et leur coût (`sous_agents`, `modele_sous_agents`), ce qui permet de comparer les tâches avec et sans délégation.

== Ce qui est délégué, ce qui reste humain

#table(
  columns: (1fr, 1fr),
  [Délégué à l'agent], [Fait ou décidé par l'humain],
  [Schéma de base et migrations], [Relecture des migrations (perte de données, contraintes)],
  [Générateur de jeux de données], [Validation de la cohérence des données générées],
  [Implémentation de l'algorithme de génération], [Conception de l'algorithme : modélisation, heuristiques, complexité],
  [Tests, scripts de mesure, documentation], [Choix d'architecture, priorités, validation de chaque tâche],
)

== À évaluer ensuite

- *Délégation à des sous-agents* (depuis la mesure de scalabilité) : est-ce qu'elle réduit le nombre d'interventions humaines, le taux de retouche et les bugs, et à quel coût en tokens ? Comparaison des tâches sans sous-agent (toutes les précédentes) et avec sous-agents, dans `stats.py`.
- *Sous-agent relecteur* avant chaque PR : est-ce qu'il réduit le taux de retouche et les bugs ?
- *Sous-agent ingénieur test* sur le backend : est-ce qu'il améliore la couverture et le taux de mutation ?
- *Hook projet* lançant les tests avant un commit : moins de corrections après coup ?
- Chaque ajout est noté `infra-agent` dans le journal, pour mesurer son coût de mise en place.

= Thomas : Claude Code

#let todo = text(fill: luma(100))[à compléter]

== Composants

#table(
  columns: (auto, 1fr, auto),
  [Composant], [Configuration], [Utilisé ?],
  [Agent principal], [Claude Code et parfois Opencode sous Windows 11 (interface : Terminal Powershell/TUI)], [oui],
  [Modèle], [Claude Opus 5.5 par défaut, effort élevé. Raison du choix : Modèle le plus performant aujourd'hui (Nov. 2026)], [oui],
  [Autonomie], [Mode `auto` : l'agent modifie les fichiers et lance les commandes sans demander, les actions risquées restent soumises à confirmation. Le commit n'est fait que sur demande explicite (fichier global).], [oui],
  [Contexte projet], [`AGENTS.md` (commun)], [oui],
  [Contexte personnel], [Fichier global : priorités (exactitude, preuves, sécurité, changements minimaux), interdits (inventer un chemin ou un résultat de test, affaiblir un test, exposer un secret), discipline de code (pas de code mort, pas d'abstraction spéculative), tests sans mocks, commits en Conventional Commits. Réponses en français.], [oui],
  [Outils web], [Recherche web ; extension Claude in Chrome/Browser Use (pilotage du navigateur)], [oui],
  [Serveurs MCP], [`codegraph` (graphe de symboles du code) / connecteurs Claude.ai], [oui],
  [Skills], [`karpathy-guidelines` (garde-fous contre les erreurs courantes des LLM) ; plugin superpowers (obra/superpowers, v6.4.2) : brainstorming, plans, TDD, débogage systématique, vérification avant de conclure, revue de code, développement par sous-agents…], [oui],
  [Sous-agents], [Orchestrator qui appelle des sous agents : explorer, librarian, oracle, designer et fixer.], [parfois, selon la tâche],
)

== Boucle de travail

Dans le prompt : Idée de feature/correction d'un bug provenant d'une issue ou autre source → l'agent propose un brainstorm puis specs puis plan → je valide le plan → l'agent exécute le plan → l'agent test ses implémentations → relecture du code rapide -> commit et push *après accord* → PR relue → fusion dans `dev` → ligne de journal

== Ce qui est délégué, ce qui reste humain

#table(
  columns: (1fr, 1fr),
  [Délégué à l'agent], [Fait ou décidé par l'humain],
  [Ecriture de code], [Relécture du code et validation de la cohérence des choix],
)

== À évaluer ensuite

Qu'est ce qui est le plus efficace/le plus cher : sous agent ou pas ?

= Clément : Claude Code avec Opus 5.5

== Composants

#table(
  columns: (auto, 1fr, auto),
  [Composant], [Configuration], [Utilisé ?],
  [Agent principal], [Claude Code dans l'application de bureau Claude (onglet Code), sous Windows 11], [oui],
  [Modèle], [Claude Opus 5.5, effort moyen, pour le développement ; Claude Sonnet 5.5 pour les petites tâches (journal, documentation).], [oui],
  [Autonomie], [Mode `auto` : l'agent modifie les fichiers et lance les commandes sans demander de confirmation à chaque action.], [oui],
  [Contexte projet], [`AGENTS.md` (commun)], [oui],
  [Contexte personnel], [Aucun fichier global (`CLAUDE.md`)], [non],
  [Outils web], [Navigateur intégré à l'application et extension Claude in Chrome. `gh` n'est pas installé sur ce poste.], [oui],
  [Serveurs MCP], [Aucun serveur déclaré dans la configuration globale ou du projet], [—],
  [Sous-agents], [Intégrés à Claude Code @claudecode2026subagents], [non],
  [Sessions liées], [Une session peut en ouvrir une autre dans l'application pour une tâche à part, par exemple la rédaction de cette partie.], [oui],
  [Hooks], [Aucun, ni personnel ni propre au projet], [non],
  [Mémoire persistante], [Disponible, vide pour ce projet], [non],
)

Ce tableau décrit le poste au 4 décembre 2026. La colonne « Utilisé ? » porte sur le projet. La première tâche de Clément inscrite au journal (la création du journal DFS) a été menée avec Sonnet 5.5 : l'usage d'Opus 5.5 sur le développement reste à mesurer.

== Boucle de travail

#align(center, block(inset: 8pt, stroke: 0.4pt + luma(160), radius: 3pt)[
  *demande* → l'agent propose un *plan* → *validation humaine du plan* → l'agent exécute → *vérification humaine* → PR vers `dev` → *relecture de la PR* → fusion → ligne de journal
])

La validation se place avant l'écriture du code, pour corriger l'approche quand cela coûte encore peu, puis avant et pendant la PR, pour contrôler le résultat. La ligne de journal de Clément, membre DFS, va dans `journal/dfs.csv`.

== Ce qui est délégué, ce qui reste humain

#table(
  columns: (1fr, 1fr),
  [Délégué à l'agent], [Fait ou décidé par l'humain],
  [Proposition du plan], [Validation du plan avant exécution],
  [Exécution : code, documentation, journal], [Vérification du résultat et relecture de la PR],
)

== À évaluer ensuite

- *Opus 5.5 ou Sonnet 5.5* : sur des tâches comparables, quel écart de coût, d'interventions et de temps de revue ?
- *Plan validé d'abord* : réduit-il les corrections après coup et le taux de retouche ?
- *Sessions liées* : que coûte une tâche confiée à une session à part, qui repart avec un contexte neuf ?

= Autres membres

#text(fill: luma(100))[À compléter par chaque membre, une sous-section par personne : outil, modèle, contexte, ce qui est délégué à l'IA et ce qui reste manuel.]

#bibliography("refs.bib", title: "Références", style: "ieee")
