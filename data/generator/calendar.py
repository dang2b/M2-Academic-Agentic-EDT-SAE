"""Academic calendar 2026-2027: semesters, public holidays, breaks, teaching days.

Public holidays are the legal ones, plus 8 December listed as a non-working day by the 2026-2027 MCCC (annex 2).
Semester, break and exam dates are assumptions: the official calendar is only published as a colour chart.
"""
from datetime import date, datetime, time, timedelta, timezone

ACADEMIC_YEAR = {"id": 1, "label": "2026-2027", "start_date": date(2026, 9, 1), "end_date": date(2027, 8, 31)}
SEMESTERS = (  # id 1 holds odd curriculum semesters (autumn), id 2 even ones (spring)
    {"id": 1, "label": "Semestre impair 2026-2027", "start": date(2026, 9, 7), "end": date(2027, 1, 15),
     "teaching": (date(2026, 9, 7), date(2026, 12, 18)), "exams": (date(2027, 1, 4), date(2027, 1, 15))},
    {"id": 2, "label": "Semestre pair 2026-2027", "start": date(2027, 1, 18), "end": date(2027, 6, 30),
     "teaching": (date(2027, 1, 18), date(2027, 4, 30)), "exams": (date(2027, 5, 10), date(2027, 5, 21))},
)
BREAKS = (
    ("Vacances de la Toussaint", date(2026, 10, 26), date(2026, 10, 30)),
    ("Vacances de Noël", date(2026, 12, 21), date(2027, 1, 1)),
    ("Vacances d'hiver", date(2027, 2, 22), date(2027, 2, 26)),
    ("Vacances de printemps", date(2027, 4, 19), date(2027, 4, 23)),
)
HALF_DAYS = {"MORNING": (time(8, 30), time(12)), "AFTERNOON": (time(13, 30), time(18, 30))}
DAY = (time(8), time(19))


def easter(year: int) -> date:
    """Gregorian Easter Sunday (anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def public_holidays() -> list[tuple[date, str, str]]:
    sunday = easter(2027)
    legal = [
        (date(2026, 11, 1), "Toussaint"), (date(2026, 11, 11), "Armistice 1918"), (date(2026, 12, 25), "Noël"),
        (date(2027, 1, 1), "Jour de l'an"), (sunday + timedelta(days=1), "Lundi de Pâques"),
        (date(2027, 5, 1), "Fête du travail"), (date(2027, 5, 8), "Victoire 1945"),
        (sunday + timedelta(days=39), "Ascension"), (sunday + timedelta(days=50), "Lundi de Pentecôte"),
        (date(2027, 7, 14), "Fête nationale"), (date(2027, 8, 15), "Assomption"),
    ]
    rows = [(d, label, "Code du travail, art. L3133-1") for d, label in legal]
    rows.append((date(2026, 12, 8), "Festa di a Nazione", "MCCC 2026-2027, annexe 2"))
    return sorted(rows)


def calendar_rows() -> list[dict]:
    rows = [{"date_debut": d, "date_fin": d, "type": "FERIE", "libelle": label, "source": source}
            for d, label, source in public_holidays()]
    rows += [{"date_debut": s, "date_fin": e, "type": "VACANCES", "libelle": label, "source": "hypothèse"}
             for label, s, e in BREAKS]
    for sem in SEMESTERS:
        rows.append({"date_debut": sem["teaching"][0], "date_fin": sem["teaching"][1], "type": "ENSEIGNEMENT",
                     "libelle": f"Cours, {sem['label']}", "source": "hypothèse"})
        rows.append({"date_debut": sem["exams"][0], "date_fin": sem["exams"][1], "type": "EXAMENS",
                     "libelle": f"Examens, {sem['label']}", "source": "hypothèse"})
    return sorted(rows, key=lambda r: r["date_debut"])


def is_teaching_day(day: date) -> bool:
    holidays = {d for d, _, _ in public_holidays()}
    in_break = any(start <= day <= end for _, start, end in BREAKS)
    return day.weekday() < 5 and day not in holidays and not in_break


def teaching_days(semester_id: int) -> list[date]:
    start, end = SEMESTERS[semester_id - 1]["teaching"]
    days = (start + timedelta(days=n) for n in range((end - start).days + 1))
    return [d for d in days if is_teaching_day(d)]


def _last_sunday(year: int, month: int) -> date:
    last = date(year, month + 1, 1) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() + 1) % 7)


def paris_time(day: date, at: time) -> str:
    """ISO timestamp with the Europe/Paris offset of that day (summer time from late March to late October)."""
    summer = _last_sunday(day.year, 3) <= day < _last_sunday(day.year, 10)
    return datetime.combine(day, at, tzinfo=timezone(timedelta(hours=2 if summer else 1))).isoformat()
