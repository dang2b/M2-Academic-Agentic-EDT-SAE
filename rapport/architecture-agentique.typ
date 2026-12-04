#import "template.typ": *

#show: rapport.with(
  title: "Notre architecture agentique",
  subtitle: "Groupe 3 — Projet B (emplois du temps), approche agentique",
  date: "Version de travail — décembre 2026",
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
  [Skills], [`claude-api` (tarifs des modèles pour le calcul du coût) ; 25 skills d'ingénierie du plugin agent-skills @osmani2026agentskills (spec, plan, tests, revue…)], [1 sur 26],
  [Sous-agents], [Intégrés : exploration, planification. Plugin : relecteur de code, auditeur sécurité, ingénieur test, auditeur performance web @claudecode2026subagents], [non],
  [Hooks], [Un hook personnel au démarrage (réseau utilisé) ; aucun hook propre au projet], [non (projet)],
  [Mémoire persistante], [Disponible, vide pour ce projet], [non],
)

== Boucle de travail

#align(center, block(inset: 8pt, stroke: 0.4pt + luma(160), radius: 3pt)[
  *mise en contexte* (documents, décisions, contraintes) → pour chaque tâche, une par une : l'agent exécute → *vérification et validation humaines* → commit et push *après accord* → PR relue → fusion dans `dev` → ligne de journal
])

Les tâches sont confiées une à la fois plutôt qu'en un seul gros prompt : chaque résultat est vérifié avant de passer à la suite. Les actions sensibles (suppression de données, ajout de dépendance, modification du socle commun) demandent une confirmation, comme le prévoit `AGENTS.md`. L'agent ne pousse jamais directement sur `main` ou `dev`.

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

= Simon : Google Antigravity

== Composants

#table(
  columns: (auto, 1fr, auto),
  [Composant], [Configuration], [Utilisé ?],
  [Agent principal], [Google Antigravity (application de bureau Antigravity + agent intégré dans l'IDE), sous Ubuntu 26.04 LTS], [oui],
  [Modèle], [Gemini 4 (Carbon, Hydrogen ou Neon selon la tâche). Architecture native en deux phases : un modèle de planification produit le plan en lecture seule (mode Plan), puis passe la main à un modèle d'exécution plus rapide et moins coûteux.], [oui],
  [Autonomie], [Profil `request-review` (`autoExecutionPolicy` désactivé, sans sandbox terminal) : l'agent modifie les fichiers de l'espace de travail mais demande confirmation avant les commandes shell hors liste blanche (`ls`, `git config`, `head`). Commit sur demande, aucun push sans confirmation explicite.], [oui],
  [Contexte projet], [`AGENTS.md` (commun, chargé automatiquement comme règle de l'espace de travail)], [oui],
  [Contexte personnel], [Fichier global `~/.gemini/GEMINI.md` présent mais vide], [non],
  [Outils web], [Recherche web intégrée (`search_web`) et sous-agent `browser` (webview intégré, exécution JS navigateur désactivée par défaut). `gh` et `typst` ne sont pas installés sur ce poste.], [oui],
  [Serveurs MCP], [Aucun serveur déclaré (`mcp_config.json` vide)], [—],
  [Plugins et skills], [Aucun plugin externe installé ; 13 skills intégrées à Antigravity (`antigravity-guide`, `generative_ui`, `run-workflow`, `automation`…), aucune skill propre au projet], [non],
  [Sous-agents], [Intégrés à Antigravity : `research` (lecture seule), `browser`, `image-generator`, `self`, ainsi que le mode multi-agents `/swarm`], [non],
  [Hooks], [Aucun, ni personnel ni propre au projet], [non],
  [Mémoire persistante], [Base `knowledge` disponible dans Antigravity, vide pour ce projet], [non],
)

Ce tableau décrit le poste au 4 décembre 2026. Premier écart d'outillage dans l'équipe : le script `journal/tokens.py` ne lit que les transcripts Claude Code (`~/.claude/projects/`), alors qu'Antigravity enregistre ses propres journaux (`transcript.jsonl`) avec les compteurs de tokens mais sans grille tarifaire API publique pour les modèles utilisés.

== Boucle de travail

#align(center, block(inset: 8pt, stroke: 0.4pt + luma(160), radius: 3pt)[
  *demande* → phase *Plan* (exploration en lecture seule, questions de cadrage) → *validation humaine du plan* → phase *Exécution* (modèle d'exécution + validation des commandes) → *vérification humaine* → commit → push *après confirmation* → PR vers `dev` → ligne dans `journal/dfs.csv`
])

La séparation entre planification et exécution s'appuie sur le mode Plan → Exécution d'Antigravity : tant que le mode Plan est actif, les outils d'édition sont bloqués et l'agent ne peut qu'observer le dépôt et clarifier les choix avant exécution. Une fois le plan validé, l'exécution bascule sur un modèle dédié, chaque commande shell non autorisée restant soumise à approbation. Membre du pôle DFS (authentification, API, front), Simon inscrit ses tâches dans `journal/dfs.csv`.

== Ce qui est délégué, ce qui reste humain

#table(
  columns: (1fr, 1fr),
  [Délégué à l'agent], [Fait ou décidé par l'humain],
  [Exploration du dépôt et proposition du plan], [Cadrage du besoin et validation systématique du plan avant exécution],
  [Exécution : code (auth, API, front), tests, documentation, journal], [Approbation des commandes shell, relecture des diffs, confirmation avant tout push et revue de PR],
)

== À évaluer ensuite

- *Mode Plan → Exécution sur deux modèles* : quel gain de coût et de vitesse par rapport à un modèle fort unique sur toute la tâche, sans dégrader le taux de retouche ?
- *Mesure des tokens sous Antigravity* : étendre `journal/tokens.py` pour lire les fichiers `transcript.jsonl` d'Antigravity afin d'automatiser le suivi des tours et des tokens hors Claude Code.
- *Profil de permissions `request-review`* : le filtrage des commandes shell ralentit-il la boucle de travail par rapport au mode `auto` utilisé par le reste de l'équipe, ou évite-t-il des erreurs tôt ?

= Autres membres

#text(fill: luma(100))[À compléter par chaque membre, une sous-section par personne : outil, modèle, contexte, ce qui est délégué à l'IA et ce qui reste manuel.]

#bibliography("refs.bib", title: "Références", style: "ieee")
