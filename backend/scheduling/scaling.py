"""How do time and quality grow with the number of sessions? Replicate an instance and measure.

`replicate(problem, k)` builds k copies of a problem, each with its own groups, teachers and
sessions. Rooms are either replicated too (copies are then independent: the difficulty per copy
stays the same and only the size grows) or shared (copies compete for the same rooms: the problem
also gets harder as it grows, closer to several promotions in one building).

Usage, from backend/ (pure Python, no database needed):
    python -m scheduling.scaling                                   # demo x1 x2 x4 x8, own rooms
    python -m scheduling.scaling --shared-rooms --copies 1 2 4
    python -m scheduling.scaling -a greedy@1 dsatur@1 --copies 1 2 4 8 16 --seeds 1
"""
import argparse
import csv
import math
import statistics
import sys
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

from scheduling import benchmark
from scheduling.algorithms import ALGORITHMS
from scheduling.algorithms.base import Algorithm
from scheduling.io import INSTANCES_DIR, load_instance
from scheduling.model import Group, Problem, SessionRequest

RESULTS_DIR = benchmark.RESULTS_DIR


def _stride(ids: Iterable[int]) -> int:
    """Offset between two copies: larger than any id of the kind, so copies never collide."""
    return max(ids, default=0) + 1


def _teacher_ids(problem: Problem) -> set[int]:
    return (
        {t for s in problem.sessions for t in s.teacher_ids}
        | {u.resource_id for u in problem.teacher_unavailabilities}
        | {p.teacher_id for p in problem.preferences}
        | set(problem.teacher_names)
    )


class Shifts(NamedTuple):
    """Id offset of each kind of object for one copy."""

    group: int
    session: int
    teacher: int
    room: int
    subject: int

    def times(self, index: int) -> "Shifts":
        return Shifts(*(index * offset for offset in self))


def _tagged(name: str | None, tag: str) -> str | None:
    return name and name + tag


def _shift_group(group: Group, shifts: Shifts, tag: str) -> Group:
    parent = None if group.parent_id is None else group.parent_id + shifts.group
    return replace(group, id=group.id + shifts.group, parent_id=parent, name=_tagged(group.name, tag))


def _shift_session(session: SessionRequest, shifts: Shifts) -> SessionRequest:
    subject = None if session.subject_id is None else session.subject_id + shifts.subject
    return replace(
        session,
        id=session.id + shifts.session,
        teacher_ids=frozenset(t + shifts.teacher for t in session.teacher_ids),
        group_ids=frozenset(g + shifts.group for g in session.group_ids),
        subject_id=subject,
    )


def _copy_rooms(problem: Problem, shifts: Shifts, tag: str) -> dict[str, list]:
    return {
        "rooms": [replace(r, id=r.id + shifts.room, name=_tagged(r.name, tag)) for r in problem.rooms],
        "room_unavailabilities": [
            replace(u, resource_id=u.resource_id + shifts.room) for u in problem.room_unavailabilities
        ],
    }


def _copy_of(problem: Problem, index: int, offsets: Shifts, with_rooms: bool) -> dict[str, list]:
    """Groups, sessions, teacher data (and rooms) of one copy, every id shifted by `index` strides."""
    shifts, tag = offsets.times(index), f" (copie {index + 1})" if index else ""
    parts = {
        "groups": [_shift_group(g, shifts, tag) for g in problem.groups],
        "sessions": [_shift_session(s, shifts) for s in problem.sessions],
        "teacher_unavailabilities": [
            replace(u, resource_id=u.resource_id + shifts.teacher) for u in problem.teacher_unavailabilities
        ],
        "preferences": [replace(p, teacher_id=p.teacher_id + shifts.teacher) for p in problem.preferences],
        "teacher_names": [(t + shifts.teacher, name + tag) for t, name in problem.teacher_names.items()],
        "rooms": [],
        "room_unavailabilities": [],
    }
    return parts | (_copy_rooms(problem, shifts, tag) if with_rooms else {})


def replicate(problem: Problem, copies: int, shared_rooms: bool = False) -> Problem:
    """`copies` copies of the problem; copy 0 is the original (same ids), so `copies=1` changes nothing."""
    if copies < 1:
        raise ValueError("copies must be at least 1")
    offsets = Shifts(
        group=_stride(g.id for g in problem.groups),
        session=_stride(s.id for s in problem.sessions),
        teacher=_stride(_teacher_ids(problem)),
        room=_stride(r.id for r in problem.rooms),
        subject=_stride(s.subject_id or 0 for s in problem.sessions),
    )
    merged: dict[str, list] = defaultdict(list)
    for index in range(copies):
        # Shared rooms: the rooms (and their closures) exist once, whatever the number of copies
        for key, items in _copy_of(problem, index, offsets, with_rooms=not shared_rooms or index == 0).items():
            merged[key] += items
    return Problem(
        rooms=tuple(merged["rooms"]), groups=tuple(merged["groups"]), sessions=tuple(merged["sessions"]),
        teacher_unavailabilities=tuple(merged["teacher_unavailabilities"]),
        room_unavailabilities=tuple(merged["room_unavailabilities"]),
        preferences=tuple(merged["preferences"]), grid=problem.grid, week=problem.week,
        teacher_names=dict(merged["teacher_names"]),
    )  # fmt: skip


def _usable(points: list[tuple[int, float]]) -> list[tuple[int, float]]:
    """Points a log-log fit can use: a time rounded down to 0 carries no information."""
    return [(n, t) for n, t in points if n > 0 and t > 0]


def growth_exponent(points: list[tuple[int, float]]) -> float | None:
    """Slope of log(time) against log(size): time ~ size ** exponent. None without two usable points."""
    usable = [(math.log(n), math.log(t)) for n, t in _usable(points)]
    if len(usable) < 2:
        return None
    xs, ys = zip(*usable)
    mean_x, mean_y = statistics.mean(xs), statistics.mean(ys)
    spread = sum((x - mean_x) ** 2 for x in xs)
    return sum((x - mean_x) * (y - mean_y) for x, y in usable) / spread if spread else None


def measure(
    base: Problem, name: str, sizes: list[int], algorithms: list[Algorithm], seeds: int,
    shared_rooms: bool, time_limit_s: float | None, verbose: bool = False,
) -> list[dict]:  # fmt: skip
    context = {"run_at": datetime.now(UTC).isoformat(timespec="seconds"), "commit": benchmark.git_commit()}
    rows = []
    for copies in sizes:
        problem = replicate(base, copies, shared_rooms)
        stats = {"instance": f"{name}_x{copies}", **benchmark.instance_stats(problem)}
        for algorithm in algorithms:
            for seed in [0] if algorithm.deterministic else range(seeds):
                run = benchmark.run_once(algorithm, problem, seed, time_limit_s)
                rows.append({"copies": copies, "shared_rooms": shared_rooms} | context | stats | run)
                if verbose:  # a campaign can last many minutes
                    print(f"  x{copies} {algorithm.key} seed={seed}: {run['time_s']} s", file=sys.stderr, flush=True)
    return rows


def _mean(group: list[dict], field: str) -> float:
    return statistics.mean(float(r[field]) for r in group)


def _size_line(key: str, size: int, group: list[dict]) -> str:
    return (f"{key:<14} {size:>8} {len(group):>4} {_mean(group, 'unplaced'):>8.1f} {_mean(group, 'hard_violations'):>5.1f} "
            f"{_mean(group, 'soft_score'):>9.2f} {_mean(group, 'time_s'):>9.3f}")  # fmt: skip


def summarize(rows: list[dict]) -> list[str]:
    """Per algorithm and size: mean time and quality; then the observed growth exponent of the time."""
    runs: dict[str, dict[int, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        runs[f"{row['algorithm']}@{row['version']}"][row["sessions"]].append(row)
    lines = [f"{'algorithm':<14} {'sessions':>8} {'runs':>4} {'unplaced':>8} {'hard':>5} {'soft':>9} {'time_s':>9}"]
    exponents = []
    for key, by_size in runs.items():
        lines += [_size_line(key, size, group) for size, group in sorted(by_size.items())]
        points = [(size, _mean(group, "time_s")) for size, group in by_size.items()]
        exponent = growth_exponent(points)
        fit = "n/a" if exponent is None else f"time ~ sessions^{exponent:.2f} ({len(_usable(points))} sizes)"
        exponents.append(f"  {key:<14} {fit}")
    return lines + ["", "Observed growth of the running time:"] + exponents


def write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["copies", "shared_rooms", *benchmark.FIELDS])
        writer.writeheader()
        writer.writerows(rows)


def default_algorithms() -> list[str]:
    return [key for key in sorted(ALGORITHMS) if not key.startswith("random")]  # the baseline needs no scaling study


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-b", "--base", default="demo", help="instance in scheduling/instances/ to replicate")
    parser.add_argument("-c", "--copies", nargs="+", type=int, default=[1, 2, 4, 8], help="numbers of copies")
    parser.add_argument("-a", "--algorithms", nargs="+", choices=sorted(ALGORITHMS), help="default: all but random")
    parser.add_argument("--shared-rooms", action="store_true", help="copies compete for the same rooms")
    parser.add_argument("--seeds", type=int, default=3, help="runs per size for non-deterministic algorithms")
    parser.add_argument("--time-limit", type=float, default=None, help="seconds per run (algorithms that use it)")
    parser.add_argument("-o", "--output", type=Path, help="CSV file (default: scheduling/results/scaling_<date>.csv)")
    args = parser.parse_args(argv)
    if min(args.copies) < 1:
        parser.error("--copies takes numbers of at least 1")

    base = load_instance(INSTANCES_DIR / f"{args.base}.json")
    algorithms = [ALGORITHMS[key] for key in args.algorithms or default_algorithms()]
    rows = measure(base, args.base, args.copies, algorithms, args.seeds, args.shared_rooms, args.time_limit, verbose=True)
    output = args.output or RESULTS_DIR / f"scaling_{datetime.now(UTC):%Y-%m-%d_%H%M%S}.csv"
    write_csv(rows, output)
    print("\n".join(summarize(rows)))
    print(f"\n{len(rows)} runs written to {output}")


if __name__ == "__main__":
    main()
