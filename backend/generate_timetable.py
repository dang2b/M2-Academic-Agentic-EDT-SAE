"""Generate the timetable of a semester from the database, without the API.

    docker compose exec backend python -m generate_timetable --semester 1 --program 12 --week 8
    docker compose exec backend python -m generate_timetable --semester 1 --program 12 --save

Nothing is written without --save. Each week is one transaction: an error leaves the weeks already
written in place and changes nothing for the current one.
"""
import argparse
import random
import time

from db import SessionLocal
from repositories.timetable import Scope, TimetableError, check_writable, list_teaching_weeks, load_week, save_week
from scheduling.algorithms import ALGORITHMS
from scheduling.evaluation import evaluate


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--semester", type=int, required=True, help="semester id")
    parser.add_argument("--program", type=int, nargs="+", help="program ids (default: all)")
    parser.add_argument("--week", type=int, nargs="+", help="teaching weeks, from 1 (default: all)")
    parser.add_argument("-a", "--algorithm", choices=sorted(ALGORITHMS), default="dsatur@1")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--time-limit", type=float, help="seconds per week, for algorithms that use it")
    parser.add_argument("--save", action="store_true", help="write the classes in the database")
    parser.add_argument("--replace", action="store_true", help="with --save, delete the scope's planned classes first")
    parser.add_argument("--allow-partial", action="store_true", help="with --save, accept classes left without a place")
    return parser.parse_args(argv)


def generate_week(args: argparse.Namespace, scope: Scope) -> str:
    with SessionLocal() as session:
        week = load_week(session, scope)
        if args.save:
            check_writable(session, scope, args.replace)
        session.rollback()  # do not keep a transaction open while the algorithm runs
        started = time.perf_counter()
        solution = ALGORITHMS[args.algorithm].solve(week.problem, random.Random(args.seed), args.time_limit)
        elapsed = time.perf_counter() - started
        result = evaluate(week.problem, solution)
        if args.save:
            save_week(session, week, solution, replace=args.replace, allow_partial=args.allow_partial)
            session.commit()
    return (
        f"week {scope.week_index + 1:>2} ({week.monday}): {len(solution.placements)}/{len(week.problem.sessions)} placed, "
        f"{result.hard_violations} hard violations, soft score {result.soft_score:.1f}, {elapsed:.1f} s"
        f"{', saved' if args.save else ''}"
    )


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    programs = frozenset(args.program) if args.program else None
    try:
        with SessionLocal() as session:
            count = len(list_teaching_weeks(session, args.semester))
        for number in args.week or range(1, count + 1):
            print(generate_week(args, Scope(args.semester, number - 1, programs)), flush=True)
    except TimetableError as error:
        raise SystemExit(f"generate_timetable: {error}") from error


if __name__ == "__main__":
    main()
