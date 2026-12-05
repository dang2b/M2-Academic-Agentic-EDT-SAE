"""Loads the generated data (data/genere_*.csv) into an empty database: python -m load_generated [directory]

Each genere_<table>.csv fills the table of the same name. Review-only columns (effectif, source...) are
ignored, codes (role_code, session_type_code) become ids, and the id sequences are moved past the loaded
ids so that rows created later through the API do not collide. A table missing from the database (its
migration is not applied yet) is skipped. Everything is written in one transaction: if a row is rejected,
nothing is loaded.
"""
import csv
import sys
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import Connection, MetaData, Table, func, inspect, select, text

from db import engine

DEFAULT_DIR = Path("/data")  # data/, mounted read-only by docker-compose.yml
TABLES = (  # parents before children
    "academic_years", "semesters", "calendar_periods", "programs", "subjects", "subject_volumes", "groups",
    "users", "user_roles", "student_groups", "teaching_assignments", "rooms", "equipments", "room_equipments",
    "room_unavailabilities", "user_unavailabilities", "teacher_preferences",
)
CODES = {"role_code": ("role_id", "roles"), "session_type_code": ("session_type_id", "session_types")}
MAY_BE_FILLED = {"users", "user_roles"}  # the demo admin of seed.py
CONVERTERS: dict[type, Callable[[str], object]] = {
    int: int, Decimal: Decimal, date: date.fromisoformat, datetime: datetime.fromisoformat,
    bool: lambda value: value == "true", str: str,
}


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def _code_maps(conn: Connection) -> dict[str, dict[str, int]]:
    maps = {}
    for code_column, (_, table_name) in CODES.items():
        table = Table(table_name, MetaData(), autoload_with=conn)
        maps[code_column] = {code: id_ for code, id_ in conn.execute(select(table.c.code, table.c.id))}
    return maps


def _convert(table: Table, row: dict[str, str], codes: dict[str, dict[str, int]]) -> dict[str, object]:
    values: dict[str, object] = {}
    for name, raw in row.items():
        if name in CODES:
            values[CODES[name][0]] = codes[name][raw]
        elif name in table.c:  # other columns are there for review only
            values[name] = None if raw == "" else CONVERTERS[table.c[name].type.python_type](raw)
    return values


def _check_empty(conn: Connection, tables: dict[str, Table]) -> None:
    filled = [name for name, table in tables.items()
              if name not in MAY_BE_FILLED and conn.scalar(select(func.count()).select_from(table))]
    if filled:
        raise RuntimeError(f"tables already filled, nothing loaded: {', '.join(filled)}")


def _move_sequence(conn: Connection, table: Table) -> None:
    last = conn.scalar(select(func.max(table.c.id))) if "id" in table.c else None
    if last is not None:
        conn.execute(text("SELECT setval(pg_get_serial_sequence(:table, 'id'), :last)"),
                     {"table": table.name, "last": last})


def load(conn: Connection, directory: Path) -> dict[str, int | None]:
    """Rows loaded per table; None when the file exists but the table does not."""
    files = {name: directory / f"genere_{name}.csv" for name in TABLES if (directory / f"genere_{name}.csv").exists()}
    present = set(inspect(conn).get_table_names())
    tables = {name: Table(name, MetaData(), autoload_with=conn) for name in files if name in present}
    _check_empty(conn, tables)
    codes = _code_maps(conn)
    counts: dict[str, int | None] = dict.fromkeys(files)
    for name, table in tables.items():
        rows = [_convert(table, row, codes) for row in _read(files[name])]
        if rows:
            conn.execute(table.insert(), rows)
        _move_sequence(conn, table)
        counts[name] = len(rows)
    return counts


def main() -> None:
    directory = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DIR
    with engine.begin() as conn:
        counts = load(conn, directory)
    for name, count in counts.items():
        print(f"load_generated: {name:24} {'skipped, table missing' if count is None else count}")


if __name__ == "__main__":
    main()
