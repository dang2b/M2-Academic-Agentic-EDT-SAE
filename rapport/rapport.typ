// Rapport principal : typst compile rapport/rapport.typ
// Une partie = un fichier. Chacun modifie le sien ; ce fichier ne fixe que l'ordre.
#import "template.typ": *

#show: rapport.with(
  title: "Rapport du groupe 3",
  subtitle: "Projet B (emplois du temps), approche agentique",
  authors: ("Clément", "Daniel", "Simon", "Thibaut", "Thomas"),
  date: "Janvier 2027",
  main: true,
  unbreakable-tables: false,  // each included document sets its own rule
)

#{
  set text(size: 10pt)
  set par(spacing: 0.5em, leading: 0.5em)
  outline(depth: 2)
}
#pagebreak()

#set heading(offset: 1)
#let partie(titre) = heading(level: 1, offset: 0, titre)

#partie[Introduction]
#include "parties/introduction.typ"

#partie[État de l'art]
#include "etat-de-l-art.typ"

#partie[Choix techniques]
#include "justification-choix.typ"

#partie[Architecture agentique]
#include "architecture-agentique.typ"

#partie[Application]
#include "parties/application.typ"

#partie[Algorithmes de génération]
#include "algorithme.typ"

#partie[Mesures]
#include "parties/mesures.typ"

#partie[Comparaison avec le groupe 2]
#include "parties/comparaison.typ"

#partie[Confidentialité, écologie, éthique]
#include "parties/enjeux.typ"

#partie[Limites]
#include "parties/limites.typ"

#partie[Conclusion]
#include "parties/conclusion.typ"

#set heading(offset: 0)
#bibliography("refs.bib", title: "Références", style: "ieee")
