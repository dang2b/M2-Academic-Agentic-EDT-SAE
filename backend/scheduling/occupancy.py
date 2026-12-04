"""Who is busy when, shared by every algorithm that builds a solution step by step."""
from collections import defaultdict
from collections.abc import Iterator

from scheduling.model import Placement, Problem, Room, SessionRequest

Interval = tuple[int, int]


def eligible_rooms(problem: Problem, session: SessionRequest) -> list[Room]:
    """Rooms big enough and of the required type, smallest first (big rooms stay free for big classes)."""
    size = problem.session_size(session)
    rooms = [
        r for r in problem.rooms
        if r.capacity >= size and (session.room_type is None or r.room_type == session.room_type)
    ]  # fmt: skip
    return sorted(rooms, key=lambda r: (r.capacity, r.id))


def _overlaps(intervals: list[Interval], start: int, end: int) -> bool:
    return any(s < end and start < e for s, e in intervals)


class Occupancy:
    """Busy intervals per (teacher, day), (group, day) and (room, day), unavailabilities included."""

    def __init__(self, problem: Problem) -> None:
        self.problem = problem
        self._teachers: dict[tuple[int, int], list[Interval]] = defaultdict(list)
        self._groups: dict[tuple[int, int], list[Interval]] = defaultdict(list)
        self._rooms: dict[tuple[int, int], list[Interval]] = defaultdict(list)
        for u in problem.teacher_unavailabilities:
            self._teachers[(u.resource_id, u.day)].append((u.start_min, u.end_min))
        for u in problem.room_unavailabilities:
            self._rooms[(u.resource_id, u.day)].append((u.start_min, u.end_min))

    def people_free(self, session: SessionRequest, day: int, start: int, end: int) -> bool:
        """Teachers free, and no class for the session's groups, their ancestors or descendants."""
        if any(_overlaps(self._teachers[(t, day)], start, end) for t in session.teacher_ids):
            return False
        related = {r for g in session.group_ids for r in self.problem.related_groups[g]}
        return not any(_overlaps(self._groups[(g, day)], start, end) for g in related)

    def room_free(self, room_id: int, day: int, start: int, end: int) -> bool:
        return not _overlaps(self._rooms[(room_id, day)], start, end)

    def _cells(self, placement: Placement) -> list[list[Interval]]:
        session = self.problem.sessions_by_id[placement.session_id]
        day = placement.day
        return (
            [self._teachers[(t, day)] for t in session.teacher_ids]
            + [self._groups[(g, day)] for g in session.group_ids]
            + [self._rooms[(placement.room_id, day)]]
        )

    def add(self, placement: Placement) -> None:
        for cell in self._cells(placement):
            cell.append((placement.start_min, placement.end_min))

    def remove(self, placement: Placement) -> None:
        """Undo `add`, to move a session (local search)."""
        for cell in self._cells(placement):
            cell.remove((placement.start_min, placement.end_min))


def feasible_placements(problem: Problem, occupancy: Occupancy, session: SessionRequest) -> Iterator[Placement]:
    """Every start where the session fits right now, in chronological order, with its smallest free room."""
    rooms = eligible_rooms(problem, session)
    for day, start in problem.grid.starts(session.duration_min):
        end = start + session.duration_min
        if not occupancy.people_free(session, day, start, end):
            continue
        room = next((r for r in rooms if occupancy.room_free(r.id, day, start, end)), None)
        if room is not None:
            yield Placement(session.id, day, start, end, room.id)
