import random

from scheduling.algorithms import ALGORITHMS, dsatur, greedy
from scheduling.algorithms.genetic import crossover, solve
from scheduling.evaluation import evaluate
from scheduling.examples import demo, tight, tiny
from scheduling.model import Solution

FEW = 15  # generations: enough to see the effect, short enough for the test suite


def test_crossover_of_two_different_parents_is_always_valid():
    problem = tight()
    a, b = dsatur.solve(problem).placements, greedy.solve(problem).placements  # greedy leaves 7 unplaced
    for seed in range(20):
        child = crossover(problem, a, b, random.Random(seed))
        result = evaluate(problem, Solution(placements=child))
        assert result.hard_violations == 0


def test_crossover_takes_places_from_the_parents():
    problem = demo()
    a = dsatur.solve(problem).placements
    child = crossover(problem, a, a, random.Random(0))
    assert child == a  # same parent twice: every place fits, nothing to repair


def test_genetic_stays_valid_and_improves_on_dsatur():
    problem = demo()
    start = evaluate(problem, dsatur.solve(problem))
    result = evaluate(problem, solve(problem, random.Random(0), None, generations=FEW))
    assert result.feasible
    assert result.soft_score < start.soft_score / 2


def test_same_seed_same_solution():
    problem = tiny()
    first = solve(problem, random.Random(5), None, generations=5)
    second = solve(problem, random.Random(5), None, generations=5)
    assert first.placements == second.placements


def test_genetic_is_registered_as_random():
    assert not ALGORITHMS["genetic@1"].deterministic
