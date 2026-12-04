"""Local search state shared by the metaheuristics (simulated annealing, genetic algorithm).

Moves only ever go to a start where the session fits right now, so a solution built with these
moves never breaks a hard constraint.
"""
import random

from scheduling.evaluation import soft_evaluation
from scheduling.model import Placement, Problem, Solution
from scheduling.occupancy import Occupancy, feasible_placements

UNPLACED_PENALTY = 100.0  # per unplaced session: placing a class beats any soft gain


def cost(problem: Problem, placements: dict[int, Placement]) -> float:
    unplaced = len(problem.sessions) - len(placements)
    return soft_evaluation(problem, list(placements.values())).soft_score + UNPLACED_PENALTY * unplaced


class SearchState:
    """Current solution, its occupancy and cost, with moves that can be applied or undone."""

    def __init__(self, problem: Problem, solution: Solution, with_cost: bool = True) -> None:
        self.problem = problem
        self.placements = dict(solution.placements)
        self.occupancy = Occupancy(problem)
        for placement in self.placements.values():
            self.occupancy.add(placement)
        self.cost = self.compute_cost() if with_cost else None  # skipped when only moves are needed

    def compute_cost(self) -> float:
        return cost(self.problem, self.placements)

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

    def solution(self) -> Solution:
        return Solution(placements=dict(self.placements))
