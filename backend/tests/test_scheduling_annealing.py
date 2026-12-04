import random

from scheduling.algorithms import ALGORITHMS, dsatur
from scheduling.algorithms.annealing import solve
from scheduling.evaluation import evaluate, soft_evaluation
from scheduling.examples import AMPHI, demo, tiny
from scheduling.model import Placement, hm
from scheduling.occupancy import Occupancy

FEW = 1_500  # iterations: enough to see the effect, short enough for the test suite


def test_occupancy_remove_undoes_add():
    problem = tiny()
    occupancy = Occupancy(problem)
    cm = Placement(1, 0, hm(8, 30), hm(10), AMPHI)
    occupancy.add(cm)
    occupancy.remove(cm)
    assert occupancy.room_free(AMPHI, 0, hm(8, 30), hm(10))
    assert occupancy.people_free(problem.sessions_by_id[1], 0, hm(8, 30), hm(10))


def test_soft_evaluation_matches_the_full_evaluator():
    problem = demo()
    solution = dsatur.solve(problem)
    assert soft_evaluation(problem, list(solution.placements.values())).soft_score == evaluate(problem, solution).soft_score


def test_annealing_stays_valid_and_improves_on_dsatur():
    problem = demo()
    start = evaluate(problem, dsatur.solve(problem))
    result = evaluate(problem, solve(problem, random.Random(0), None, iterations=FEW))
    assert result.feasible  # no hard violation, nothing unplaced
    assert result.soft_score < start.soft_score / 2


def test_same_seed_same_solution():
    problem = tiny()
    first = solve(problem, random.Random(3), None, iterations=300)
    second = solve(problem, random.Random(3), None, iterations=300)
    assert first.placements == second.placements


def test_time_limit_stops_the_run():
    problem = demo()
    result = evaluate(problem, solve(problem, random.Random(0), time_limit_s=0.0))
    assert result.feasible  # stopped at once: returns its valid DSatur start


def test_annealing_is_registered_as_random():
    assert not ALGORITHMS["annealing@1"].deterministic
