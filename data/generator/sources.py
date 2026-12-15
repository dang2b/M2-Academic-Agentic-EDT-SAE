"""Read the public CSV files of data/ and write the generated ones."""
import csv
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent


def read_csv(name: str) -> list[dict[str, str]]:
    with (DATA_DIR / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(name: str, rows: list[dict]) -> None:
    if not rows:
        raise ValueError(f"{name}: nothing to write")
    with (DATA_DIR / name).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def to_float(value: str) -> float:
    return float(value) if value else 0.0
