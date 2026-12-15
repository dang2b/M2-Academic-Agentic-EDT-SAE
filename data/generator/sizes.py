"""Promotion sizes: matched to Mon Master and Parcoursup when possible, otherwise SISE medians."""
from statistics import median

from generator.catalogue import Promo
from generator.sources import read_csv
from generator.text import similarity

MIN_MATCH = 0.5
MIN_SIZE = 8
M2_RETENTION = 0.9
SISE_LEVELS = {  # level of a program -> SISE diploma labels
    "Licence": ("Autres licences", "Licence accès santé"),
    "BUT": ("Bachelor universitaire de technologie",),
    "LP": ("Licence professionnelle en 1 an",),
    "Master": ("Masters hors enseignement", "Master enseignement"),
}
# Levels SISE does not detail per year: plausible orders of magnitude.
FALLBACK_SIZES = {"Ingénieur": 16, "DU": 20, "Capacité": 10, "DEUST": 15, "Santé": 40, "Autre": 20}


def sise_medians() -> dict[tuple[str, int], int]:
    rows = read_csv("effectifs_sise_2024-25.csv")
    medians = {}
    for level, labels in SISE_LEVELS.items():
        for year in (1, 2, 3):
            values = [int(r["effectif"]) for r in rows if r["diplome_lib"] in labels and _same_year(r["niveau_lib"], year)]
            if values:
                medians[(level, year)] = round(median(values))
    return medians


def _same_year(niveau: str, year: int) -> bool:
    # One-year diplomas (licence professionnelle) have no year in SISE.
    return niveau.startswith(str(year)) or (year == 1 and niveau == "Sans précision")


def best_match(name: str, candidates: list[tuple[str, int]]) -> int | None:
    scored = [(similarity(name, label), size) for label, size in candidates]
    score, size = max(scored, default=(0.0, None))
    return size if score >= MIN_MATCH else None


def matched_size(promo: Promo, masters: list[tuple[str, int]], first_years: list[tuple[str, int]]) -> int | None:
    level, name = promo.program.level, promo.program.name
    if level == "Master":
        size = best_match(name, masters)
        return None if size is None else round(size * (M2_RETENTION if promo.year == 2 else 1))
    if promo.year == 1 and level in ("Licence", "BUT", "DEUST"):
        return best_match(name, first_years)
    return None


def assign_sizes(promos: list[Promo]) -> None:
    masters = [(f"{r['mention']} {r['parcours']}", int(r["n_accept_total"] or 0))
               for r in read_csv("capacites_monmaster.csv") if r["session"] == "2026"]
    first_years = [(f"{r['fil_lib_voe_acc']} {r['detail_forma']}", int(r["acc_tot"] or 0))
                   for r in read_csv("capacites_parcoursup_2025.csv")]
    medians = sise_medians()
    for promo in promos:
        size = matched_size(promo, masters, first_years)
        if size is None:
            size = medians.get((promo.program.level, min(promo.year, 3)), FALLBACK_SIZES.get(promo.program.level, 20))
        promo.size = max(MIN_SIZE, size)
