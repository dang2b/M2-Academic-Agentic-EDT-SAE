"""Simulated annealing V1: improve the DSatur solution on the soft score, never breaking a hard constraint.

Start: the DSatur V1 solution (valid, but classes packed at the start of the week).
Move: pick a session at random, move it to another start where it fits right now (teachers,
groups and a room free), chosen at random among those starts. An unplaced session can be placed
the same way. Hard constraints therefore stay satisfied at every step.
Cost: soft score + UNPLACED_PENALTY per unplaced session (placing a class beats any soft gain).
Acceptance (Metropolis): a better move is always kept; a worse one with probability
exp(-delta / T), so the search can leave local minima while T is high.
Cooling: geometric, from T0 to T0 * END_RATIO over the iterations. T0 is calibrated on a sample of
random moves so that a typical worsening move is accepted half of the time at the start.
The best solution seen is returned. The schedule depends on the iteration count, not on the clock,
so a seed always gives the same result; `time_limit_s` only stops the run early.

Complexity: O(iterations x (S x (R + n) to list the feasible starts + G x n for the soft score)),
with S possible starts in the week, R rooms, n sessions, G student groups.
"""
import math
import random
import time

from scheduling.algorithms import dsatur
from scheduling.algorithms.base import Algorithm
from scheduling.evaluation import soft_evaluation
from scheduling.model import Placement, Problem, Solution
from scheduling.occupancy import Occupancy, feasible_placements

ITERATIONS = 10_000
END_RATIO = 1e-3  # final temperature = T0 * END_RATIO
UNPLACED_PENALTY = 100.0
CALIBRATION_MOVES = 200


class _State:
    """Current solution, its occupancy and cost, with moves that can be applied or undone."""

    def __init__(self, problem: Problem, solution: Solution) -> None:
        self.problem = problem
        self.placements = dict(solution.placements)
        self.occupancy = Occupancy(problem)
        for placement in self.placements.values():
            self.occupancy.add(placement)
        self.cost = self.compute_cost()

    def compute_cost(self) -> float:
        unplaced = len(self.problem.sessions) - len(self.placements)
        return soft_evaluation(self.problem, list(self.placements.values())).soft_score + UNPLACED_PENALTY * unplaced

    def random_move(self, rng: random.Random) -> tuple[int, Placement | None, Placement] | None:
        """(session id, old placement or None, new placement), or None if the session cannot move."""
        session = rng.choice(self.problem.sessions)
        old = self.placements.get(session.id)
        if old is not None:
            self.occupancy.remove(old)
        options = [p for p in feasible_placements(self.problem, self.occupancy, session) if p != old]
        if old is not None:
            self.occupancy.add(old)
        return (session.id, old, rng.choice(options)) if options else None

    def apply(self, session_id: int, old: Placement | None, new: Placement | None) -> None:
        if old is not None:
            self.occupancy.remove(old)
            del self.placements[session_id]
        if new is not None:
            self.occupancy.add(new)
            self.placements[session_id] = new


def _initial_temperature(state: _State, rng: random.Random) -> float:
    """T0 such that the average worsening move is accepted with probability 1/2 at the start."""
    worsening = []
    for _ in range(CALIBRATION_MOVES):
        move = state.random_move(rng)
        if move is None:
            continue
        sid, old, new = move
        before = state.cost
        state.apply(sid, old, new)
        delta = state.compute_cost() - before
        state.apply(sid, new, old)  # undo
        if delta > 0:
            worsening.append(delta)
    return (sum(worsening) / len(worsening)) / math.log(2) if worsening else 1.0


def solve(
    problem: Problem, rng: random.Random | None = None, time_limit_s: float | None = None, iterations: int = ITERATIONS
) -> Solution:
    rng = rng or random.Random(0)
    state = _State(problem, dsatur.solve(problem))
    best_cost, best = state.cost, dict(state.placements)
    t0 = _initial_temperature(state, rng)
    cooling = END_RATIO ** (1 / iterations)
    temperature, started = t0, time.perf_counter()
    for _ in range(iterations):
        if time_limit_s is not None and time.perf_counter() - started > time_limit_s:
            break
        temperature *= cooling
        move = state.random_move(rng)
        if move is None:
            continue
        sid, old, new = move
        before = state.cost
        state.apply(sid, old, new)
        state.cost = state.compute_cost()
        delta = state.cost - before
        if delta > 0 and rng.random() >= math.exp(-delta / temperature):
            state.apply(sid, new, old)  # rejected: undo
            state.cost = before
        elif state.cost < best_cost:
            best_cost, best = state.cost, dict(state.placements)
    return Solution(placements=best)


ALGORITHM = Algorithm(
    name="annealing",
    version=1,
    solve=solve,
    deterministic=False,
    description="simulated annealing from DSatur: random feasible moves, Metropolis acceptance, geometric cooling",
)
