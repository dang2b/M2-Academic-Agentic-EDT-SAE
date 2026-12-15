"""Programs, promotions and subjects with their hourly volumes, read from the real teaching plans."""
import re
from dataclasses import dataclass, field

from generator.sources import read_csv, to_float

# Plans without a CM/TD/TP breakdown (humanities, INSPE) only give a total: assumed split.
CM_SHARE = 0.4
SMALL_COURSE_H = 12  # a course this short is taught as TD only

YEAR_IN_TITLE = re.compile(r"\b(LICENCE|MASTER|BUT|BACHELOR)\s*\d\b")
ORDINAL_YEAR = re.compile(r"\b(PREMI[EÈ]RE|DEUXI[EÈ]ME|TROISI[EÈ]ME)\s+ANN[EÉ]E\s+(DE |DU |D[’'])?", re.I)
REGIME = re.compile(r"\s*[–-]\s*FORMATION INITIALE\s*$", re.I)
LEVELS = (
    ("LICENCE PROFESSIONNELLE", "LP"), ("BACHELOR", "BUT"), ("BUT ", "BUT"), ("LICENCE", "Licence"),
    ("MASTER", "Master"), ("INGENIEUR", "Ingénieur"), ("INGÉNIEUR", "Ingénieur"), ("CAPACIT", "Capacité"),
    ("DEUST", "DEUST"), ("ETUDES UNIVERSITAIRES SCIENTIFIQUES", "DEUST"), ("SCIENCES MEDICALES", "Santé"),
    ("SCIENCES MÉDICALES", "Santé"), ("INFIRMIER", "Santé"), ("UNIVERSIT", "DU"), ("DU ", "DU"),
)


@dataclass
class Program:
    id: int
    name: str
    level: str
    composante: str


@dataclass
class Promo:
    """One year of a program: the unit that becomes a PROMO group."""

    id: int
    program: Program
    year: int
    size: int = 0


@dataclass
class Subject:
    id: int
    code: str
    title: str
    promo: Promo
    semester: int  # in the curriculum: 1..10
    hours: dict[str, float] = field(default_factory=dict)  # session type code -> hours per student
    choice: str = ""  # alternatives of one "1 among N" choice share this key: a student follows only one


@dataclass
class Catalogue:
    programs: list[Program]
    promos: list[Promo]
    subjects: list[Subject]


def program_name(title: str) -> str:
    name = YEAR_IN_TITLE.sub(lambda m: m.group(1), title)
    name = ORDINAL_YEAR.sub("", name)
    name = REGIME.sub("", name)
    return re.sub(r"\s+", " ", name).strip(" –-")


def program_level(title: str) -> str:
    upper = title.upper()
    return next((level for key, level in LEVELS if key in upper), "Autre")


def split_hours(row: dict[str, str]) -> dict[str, float]:
    hours = {t: to_float(row[f"{t.lower()}_h"]) for t in ("CM", "TD", "TP")}
    hours = {t: h for t, h in hours.items() if h > 0}
    total = to_float(row["total_h"])
    if hours or total <= 0:
        return hours
    if total <= SMALL_COURSE_H:
        return {"TD": total}
    cm = round(total * CM_SHARE * 2) / 2
    return {"CM": cm, "TD": total - cm}


def semester_of(row: dict[str, str], position: int, count: int) -> int:
    """Curriculum semester; plans that give none (one-year diplomas) are split evenly over the year."""
    if row["semestre"]:
        return int(row["semestre"])
    year = int(row["annee_etude"] or 1)
    return 2 * year - 1 if position < count / 2 else 2 * year


def load_catalogue() -> Catalogue:
    composantes = {f["fiche_id"]: f["composante"] for f in read_csv("formations.csv")}
    rows = read_csv("maquettes.csv")
    without_semester: dict[str, int] = {}
    for row in rows:
        if not row["semestre"]:
            without_semester[row["maquette"]] = without_semester.get(row["maquette"], 0) + 1
    seen: dict[str, int] = {}
    programs: dict[str, Program] = {}
    promos: dict[tuple[int, int], Promo] = {}
    subjects: list[Subject] = []
    counters: dict[tuple[int, int], int] = {}
    for row in rows:
        position = seen[row["maquette"]] = seen.get(row["maquette"], -1) + 1
        hours = split_hours(row)
        if row["regime"] not in ("FI", "") or not hours:
            continue  # apprenticeship plans have their own rhythm: left out
        name = program_name(row["maquette"])
        program = programs.setdefault(name, Program(len(programs) + 1, name, program_level(name),
                                                    composantes.get(row["source_fiche_id"], "")))
        year = int(row["annee_etude"] or 1)
        promo = promos.setdefault((program.id, year), Promo(len(promos) + 1, program, year))
        semester = semester_of(row, position, without_semester.get(row["maquette"], 0))
        n = counters[(program.id, semester)] = counters.get((program.id, semester), 0) + 1
        code = f"P{program.id:03d}-S{semester:02d}-{n:02d}"
        choice = f"{semester}|{row['ue']}|{row['groupe_choix']}" if row["groupe_choix"] else ""
        subjects.append(Subject(len(subjects) + 1, code, row["intitule"][:200], promo, semester, hours, choice))
    return Catalogue(list(programs.values()), list(promos.values()), subjects)
