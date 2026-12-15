"""Fictitious people: names drawn from common lists, never real staff or students."""
import random

from generator.text import slug

FIRST_NAMES = (
    "Antoine", "Marie", "Jean", "Julie", "Pierre", "Laura", "Paul", "Camille", "Lucas", "Emma", "Thomas", "Léa",
    "Nicolas", "Chloé", "Hugo", "Manon", "Louis", "Sarah", "Matteu", "Ghjulia", "Petru", "Maria", "Santu", "Anna",
    "François", "Sophie", "Alexandre", "Clara", "Mathieu", "Inès", "Julien", "Lisa", "Dumenicu", "Lucia", "Ange",
    "Élise", "Théo", "Zoé", "Raphaël", "Jade", "Karim", "Yasmine", "Diego", "Elena", "Noah", "Alice", "Sami", "Nina",
)
LAST_NAMES = (
    "Martin", "Bernard", "Dubois", "Moreau", "Laurent", "Simon", "Michel", "Lefebvre", "Leroy", "Roux", "David",
    "Bertrand", "Morel", "Fournier", "Girard", "Bonnet", "Dupont", "Lambert", "Fontaine", "Rousseau", "Vincent",
    "Muller", "Faure", "André", "Mercier", "Blanc", "Guerin", "Boyer", "Garnier", "Chevalier", "Santoni", "Luciani",
    "Mattei", "Albertini", "Casanova", "Leca", "Pietri", "Ottaviani", "Giacomoni", "Marchetti", "Rossi", "Ferrari",
    "Benali", "Haddad", "Garcia", "Martinez", "Lopez", "Costa", "Ferreira", "Nguyen", "Petit", "Durand", "Robert",
)


def person(rng: random.Random, user_id: int, domain: str) -> dict:
    first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
    return {
        "id": user_id,
        "last_name": last,
        "first_name": first,
        # The id keeps addresses unique; .test is a reserved domain that can never receive mail.
        "email": f"{slug(first)}.{slug(last)}.{user_id}@{domain}",
        "password_hash": "!",  # no usable password: accounts are activated through a reset
        "is_active": "true",
        "created_at": "2026-09-01T00:00:00+02:00",
    }
