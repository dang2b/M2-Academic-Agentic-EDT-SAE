"""Genetic algorithm V1: evolve a population of valid timetables, compared with simulated annealing.

Population: POPULATION valid timetables; the first is the DSatur V1 solution, the others are DSatur
scrambled by SCRAMBLE_MOVES random moves each, for diversity from the start.
Selection: tournament (TOURNAMENT individuals drawn at random, the best one is a parent).
Crossover (the hard part: mixing two timetables without creating conflicts): sessions are taken
in random order; each takes the start and room of parent A or parent B (fair coin); if that place
is already taken in the child, it tries the other parent's; if both are taken, it is repaired with
a random free place (left unplaced if there is none). Children are therefore always valid.
Mutation: MUTATION_MOVES random moves, the same moves as simulated annealing.
Elitism: the ELITE best individuals go to the next generation unchanged.
Cost: soft score + 100 per unplaced session, as for simulated annealing. The best ever is returned.
Budget: POPULATION x GENERATIONS ~ 9,000 evaluations, close to the 10,000 of simulated annealing.

Complexity: O(GENERATIONS x POPULATION x (n x S x (R + n) for crossover repairs and mutations
+ G x n for the soft score)).
"""
import random
import time

from scheduling.algorithms import dsatur
from scheduling.algorithms.base import Algorithm
from scheduling.model import Placement, Problem, Solution
from scheduling.occupancy import Occupancy, feasible_placements
from scheduling.search import SearchState, cost

POPULATION = 30
GENERATIONS = 300
TOURNAMENT = 3
ELITE = 2
MUTATION_MOVES = 2
SCRAMBLE_MOVES = 30

Individual = tuple[float, dict[int, Placement]]  # (cost, placements)


def _mutate(problem: Problem, placements: dict[int, Placement], moves: int, rng: random.Random) -> dict[int, Placement]:
    state = SearchState(problem, Solution(placements=placements), with_cost=False)
    for _ in range(moves):
        move = state.random_move(rng)
        if move is not None:
            state.apply(*move)
    return state.placements


def _fits(occupancy: Occupancy, problem: Problem, p: Placement | None) -> bool:
    if p is None:
        return False
    session = problem.sessions_by_id[p.session_id]
    return occupancy.people_free(session, p.day, p.start_min, p.end_min) and occupancy.room_free(
        p.room_id, p.day, p.start_min, p.end_min
    )


def crossover(problem: Problem, a: dict[int, Placement], b: dict[int, Placement], rng: random.Random) -> dict[int, Placement]:
    child, occupancy = {}, Occupancy(problem)
    order = list(problem.sessions)
    rng.shuffle(order)
    for session in order:
        first, second = (a, b) if rng.random() < 0.5 else (b, a)
        choice = next((p for p in (first.get(session.id), second.get(session.id)) if _fits(occupancy, problem, p)), None)
        if choice is None:  # repair: a random free place, or unplaced
            options = list(feasible_placements(problem, occupancy, session))
            choice = rng.choice(options) if options else None
        if choice is not None:
            child[session.id] = choice
            occupancy.add(choice)
    return child


def _tournament(population: list[Individual], rng: random.Random) -> dict[int, Placement]:
    return min(rng.sample(population, TOURNAMENT), key=lambda ind: ind[0])[1]


def _initial_population(problem: Problem, rng: random.Random) -> list[Individual]:
    start = dsatur.solve(problem).placements
    others = [_mutate(problem, start, SCRAMBLE_MOVES, rng) for _ in range(POPULATION - 1)]
    return [(cost(problem, p), p) for p in [dict(start), *others]]


def solve(
    problem: Problem, rng: random.Random | None = None, time_limit_s: float | None = None, generations: int = GENERATIONS
) -> Solution:
    rng = rng or random.Random(0)
    population = sorted(_initial_population(problem, rng), key=lambda ind: ind[0])
    best, started = population[0], time.perf_counter()
    for _ in range(generations):
        if time_limit_s is not None and time.perf_counter() - started > time_limit_s:
            break
        children = population[:ELITE]
        while len(children) < POPULATION:
            child = crossover(problem, _tournament(population, rng), _tournament(population, rng), rng)
            child = _mutate(problem, child, MUTATION_MOVES, rng)
            children.append((cost(problem, child), child))
        population = sorted(children, key=lambda ind: ind[0])
        best = min(best, population[0], key=lambda ind: ind[0])
    return Solution(placements=dict(best[1]))


ALGORITHM = Algorithm(
    name="genetic",
    version=1,
    solve=solve,
    deterministic=False,
    description="genetic algorithm from DSatur: tournament, uniform crossover with repair, random-move mutation, elitism",
)
