"""Bridge between the database and `scheduling/`: load one week as a `Problem`, write its `Solution` back.

A week is generated for a scope: a semester, optionally limited to some programs. What the model
cannot express directly is turned into unavailabilities:
- closed days (holidays, breaks, days outside the semester) block every teacher all day;
- classes already planned outside the scope block their teachers and their room.

Limits: a preference limited to one subject is ignored (the model has no such notion), and a class
planned outside the scope for a group of the scope is refused, since a group cannot be unavailable.
"""
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import CTE, ColumnElement, Row, Select, and_, delete, func, or_, select, text
from sqlalchemy.orm import Session, aliased

from models.pedagogy import CalendarPeriod, Group, Program, Semester, SessionType, StudentGroup, Subject
from models.rooms import Room, RoomUnavailability
from models.sessions import (
    CourseSession,
    SessionGroup,
    SessionTeacher,
    TeacherPreference,
    TeachingAssignment,
    UserUnavailability,
)
from scheduling import model, weeks
from scheduling.evaluation import evaluate

ORDINARY_ROOM = "SALLE"  # no specific type, on the room side as on the request side
PLANNED, CANCELLED = "PLANNED", "CANCELLED"
FRESH = {"populate_existing": True}  # the week is read twice in one Session: never trust objects already loaded
PLANNING_LOCK = 0x45445400  # advisory lock guarding timetable writes, same key as in PR #50


class TimetableError(Exception):
    """The week cannot be loaded or written; nothing has been changed."""


class ExistingSessionsError(TimetableError):
    """The scope already has classes this week, and replacing them was not asked for."""


class IncompleteSolutionError(TimetableError):
    """Some classes have no place, and a partial timetable was not asked for."""


class StaleWeekError(TimetableError):
    """The data changed between the loading of the week and the writing of its solution."""


@dataclass(frozen=True)
class Scope:
    semester_id: int
    week_index: int  # 0-based, among the teaching weeks of the semester
    program_ids: frozenset[int] | None = None  # None: every program

    def subjects(self) -> Select[tuple[int]]:
        statement = select(Subject.id).where(Subject.semester_id == self.semester_id)
        return statement if self.program_ids is None else statement.where(Subject.program_id.in_(self.program_ids))


@dataclass(frozen=True)
class Week:
    scope: Scope
    monday: date
    problem: model.Problem


@dataclass(frozen=True)
class _Calendar:
    mondays: list[date]
    monday: date
    closed: list[int]
    grid: model.TimeGrid

    def in_week(self, start: ColumnElement, end: ColumnElement) -> ColumnElement[bool]:
        return and_(start < weeks.to_aware(self.monday, self.grid.days, 0), end > weeks.to_aware(self.monday, 0, 0))

    def unavailabilities(self, rows: Iterable[Row]) -> list[model.Unavailability]:
        """From (resource id, start, end) rows."""
        return [
            model.Unavailability(resource_id, *piece)
            for resource_id, start, end in rows
            for piece in weeks.clip_to_week(start, end, self.monday, self.grid)
        ]


def list_teaching_weeks(session: Session, semester_id: int) -> list[date]:
    """Mondays of the semester's teaching weeks; `Scope.week_index` is a position in this list."""
    semester, periods = _semester(session, semester_id)
    return _mondays(semester, periods)


def load_week(session: Session, scope: Scope) -> Week:
    calendar = _calendar(session, scope)
    _refuse_unknown_programs(session, scope)
    requests = _requests(session, scope, calendar)
    used_groups = {g for r in requests for g in r.group_ids}
    _refuse_shared_groups(session, scope, calendar, used_groups)
    teachers = {t for r in requests for t in r.teacher_ids}
    problem = model.Problem(
        week=scope.week_index + 1,
        grid=calendar.grid,
        rooms=_rooms(session),
        groups=_groups(session, used_groups),
        sessions=requests,
        teacher_unavailabilities=_teacher_unavailabilities(session, scope, calendar, teachers),
        room_unavailabilities=_room_unavailabilities(session, scope, calendar),
        preferences=_preferences(session, teachers),
    )
    return Week(scope, calendar.monday, problem)


def check_writable(session: Session, scope: Scope, replace: bool = False) -> None:
    """Fail before a long run if `save_week` would refuse because of the classes already planned."""
    _replaceable(session, scope, replace)


def save_week(
    session: Session, week: Week, solution: model.Solution, replace: bool = False, allow_partial: bool = False
) -> list[int]:
    """Write the placed classes and return their ids; the caller commits.

    The week is loaded again under a lock and the solution checked against it: a solver may run for
    minutes, long enough for a room or a teacher to be taken in the meantime. With `replace`, the
    PLANNED classes of the scope in that week are deleted first, with the personal notes and the
    notifications attached to them (cancelled ones are kept). A solution with unplaced classes needs `allow_partial`.
    """
    session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": PLANNING_LOCK})
    fresh = load_week(session, week.scope)
    if fresh.monday != week.monday or fresh.problem.sessions != week.problem.sessions:
        raise StaleWeekError("the classes to place have changed since the week was loaded")
    broken = +evaluate(fresh.problem, solution).hard
    if broken:
        raise StaleWeekError(f"the solution breaks hard constraints: {dict(broken)}")
    unplaced = solution.unplaced(fresh.problem)
    if unplaced and not allow_partial:
        raise IncompleteSolutionError(f"{len(unplaced)} classes have no place")
    old = _replaceable(session, week.scope, replace)
    session.execute(delete(CourseSession).where(CourseSession.id.in_(old)))
    return _insert(session, fresh, solution)


def _semester(session: Session, semester_id: int) -> tuple[Semester, list[CalendarPeriod]]:
    semester = session.get(Semester, semester_id, populate_existing=True)
    if semester is None:
        raise TimetableError(f"unknown semester {semester_id}")
    periods = select(CalendarPeriod).where(CalendarPeriod.academic_year_id == semester.academic_year_id)
    return semester, list(session.scalars(periods, execution_options=FRESH))


def _mondays(semester: Semester, periods: list[CalendarPeriod]) -> list[date]:
    ranges = [(p.start_date, p.end_date) for p in periods]
    return weeks.teaching_weeks((semester.start_date, semester.end_date), ranges)


def _calendar(session: Session, scope: Scope) -> _Calendar:
    semester, periods = _semester(session, scope.semester_id)
    mondays, grid = _mondays(semester, periods), model.TimeGrid()
    if not 0 <= scope.week_index < len(mondays):
        raise TimetableError(f"week index {scope.week_index} out of range, {len(mondays)} teaching weeks")
    monday = mondays[scope.week_index]
    days_off = [(p.start_date, p.end_date) for p in periods]
    closed = weeks.closed_days(monday, (semester.start_date, semester.end_date), days_off, grid.days)
    return _Calendar(mondays, monday, closed, grid)


def _refuse_unknown_programs(session: Session, scope: Scope) -> None:
    wanted = scope.program_ids or frozenset()
    unknown = wanted - set(session.scalars(select(Program.id).where(Program.id.in_(wanted))))
    if unknown:
        raise TimetableError(f"unknown programs {sorted(unknown)}")


def _planned_in_week(calendar: _Calendar) -> ColumnElement[bool]:
    return and_(CourseSession.status != CANCELLED, calendar.in_week(CourseSession.start_time, CourseSession.end_time))


def _refuse_shared_groups(session: Session, scope: Scope, calendar: _Calendar, used: Collection[int]) -> None:
    """A class outside the scope for one of these groups, an ancestor or a descendant cannot be modelled."""
    statement = (
        select(CourseSession.id).distinct()
        .join(SessionGroup, SessionGroup.session_id == CourseSession.id)
        .where(_planned_in_week(calendar), CourseSession.subject_id.not_in(scope.subjects()),
               or_(SessionGroup.group_id.in_(select(_ancestors(used).c.id)),
                   SessionGroup.group_id.in_(select(_descendants(used).c.id))))
        .order_by(CourseSession.id)
    )  # fmt: skip
    shared = session.scalars(statement).all()
    if shared:
        raise TimetableError(f"groups of the scope have classes planned outside it: sessions {list(shared)}")


def _ancestors(group_ids: Collection[int]) -> CTE:
    """The given groups and everything above them."""
    tree = select(Group.id, Group.parent_group_id).where(Group.id.in_(group_ids)).cte("ancestors", recursive=True)
    parent = aliased(Group)
    return tree.union(select(parent.id, parent.parent_group_id).join(tree, parent.id == tree.c.parent_group_id))


def _descendants(group_ids: Collection[int]) -> CTE:
    """(root, id): each given group with itself and everything below it."""
    roots = select(Group.id.label("root"), Group.id.label("id")).where(Group.id.in_(group_ids))
    tree = roots.cte("descendants", recursive=True)
    child = aliased(Group)
    return tree.union(select(tree.c.root, child.id).join(child, child.parent_group_id == tree.c.id))


def _requests(session: Session, scope: Scope, calendar: _Calendar) -> tuple[model.SessionRequest, ...]:
    statement = (
        select(TeachingAssignment, SessionType.code, Subject.title)
        .join(SessionType, SessionType.id == TeachingAssignment.session_type_id)
        .join(Subject, Subject.id == TeachingAssignment.subject_id)
        .where(TeachingAssignment.subject_id.in_(scope.subjects()))
        .order_by(TeachingAssignment.id)
    )
    requests: list[model.SessionRequest] = []
    for assignment, type_code, title in session.execute(statement, execution_options=FRESH):
        hours = float(assignment.planned_hours)
        count = weeks.sessions_in_week(hours, scope.week_index, len(calendar.mondays), assignment.id)
        for _ in range(count):
            requests.append(model.SessionRequest(
                id=len(requests) + 1, duration_min=weeks.session_duration(hours),
                teacher_ids=frozenset({assignment.teacher_id}), group_ids=frozenset({assignment.group_id}),
                session_type=type_code, subject_id=assignment.subject_id,
                room_type=_specific_type(assignment.room_type), label=title,
            ))  # fmt: skip
    return tuple(requests)


def _specific_type(room_type: str | None) -> str | None:
    return None if room_type == ORDINARY_ROOM else room_type


def _rooms(session: Session) -> tuple[model.Room, ...]:
    rooms = session.scalars(select(Room).order_by(Room.id), execution_options=FRESH)
    return tuple(model.Room(r.id, r.capacity, _specific_type(r.room_type), r.name) for r in rooms)


def _groups(session: Session, used: Collection[int]) -> tuple[model.Group, ...]:
    """The given groups and their ancestors, each with its number of enrolled students."""
    statement = select(Group).where(Group.id.in_(select(_ancestors(used).c.id))).order_by(Group.id)
    groups = session.scalars(statement, execution_options=FRESH).all()
    sizes = _sizes(session, [g.id for g in groups])
    return tuple(model.Group(g.id, sizes.get(g.id, 0), g.parent_group_id, g.name) for g in groups)


def _sizes(session: Session, group_ids: Collection[int]) -> dict[int, int]:
    """Distinct students per group, those enrolled only in one of its subgroups included."""
    tree = _descendants(group_ids)
    statement = (
        select(tree.c.root, func.count(StudentGroup.user_id.distinct()))
        .join(StudentGroup, StudentGroup.group_id == tree.c.id)
        .group_by(tree.c.root)
    )
    return {key: value for key, value in session.execute(statement)}


def _teacher_unavailabilities(
    session: Session, scope: Scope, calendar: _Calendar, teachers: Collection[int]
) -> tuple[model.Unavailability, ...]:
    declared = (
        select(UserUnavailability.user_id, UserUnavailability.start_time, UserUnavailability.end_time)
        .where(UserUnavailability.user_id.in_(teachers),
               calendar.in_week(UserUnavailability.start_time, UserUnavailability.end_time))
        .order_by(UserUnavailability.id)
    )  # fmt: skip
    teaching = (
        select(SessionTeacher.teacher_id, CourseSession.start_time, CourseSession.end_time)
        .join(CourseSession, CourseSession.id == SessionTeacher.session_id)
        .where(SessionTeacher.teacher_id.in_(teachers), _planned_in_week(calendar),
               CourseSession.subject_id.not_in(scope.subjects()))
        .order_by(CourseSession.id)
    )  # fmt: skip
    day_start, day_end = calendar.grid.blocks[0][0], calendar.grid.blocks[-1][1]
    closed = [model.Unavailability(t, day, day_start, day_end) for t in sorted(teachers) for day in calendar.closed]
    return tuple(
        calendar.unavailabilities(session.execute(declared))
        + calendar.unavailabilities(session.execute(teaching))
        + closed
    )


def _room_unavailabilities(session: Session, scope: Scope, calendar: _Calendar) -> tuple[model.Unavailability, ...]:
    declared = (
        select(RoomUnavailability.room_id, RoomUnavailability.start_time, RoomUnavailability.end_time)
        .where(calendar.in_week(RoomUnavailability.start_time, RoomUnavailability.end_time))
        .order_by(RoomUnavailability.id)
    )
    occupied = (
        select(CourseSession.room_id, CourseSession.start_time, CourseSession.end_time)
        .where(CourseSession.room_id.is_not(None), _planned_in_week(calendar),
               CourseSession.subject_id.not_in(scope.subjects()))
        .order_by(CourseSession.id)
    )  # fmt: skip
    return tuple(
        calendar.unavailabilities(session.execute(declared)) + calendar.unavailabilities(session.execute(occupied))
    )


def _preferences(session: Session, teachers: Collection[int]) -> tuple[model.Preference, ...]:
    statement = (
        select(TeacherPreference)
        .where(TeacherPreference.teacher_id.in_(teachers), TeacherPreference.subject_id.is_(None))
        .order_by(TeacherPreference.id)
    )
    return tuple(
        model.Preference(p.teacher_id, p.day_of_week - 1 if p.day_of_week else None, p.time_slot or None,
                         p.priority or 1)
        for p in session.scalars(statement, execution_options=FRESH)
    )  # fmt: skip


def _replaceable(session: Session, scope: Scope, replace: bool) -> list[int]:
    """Ids of the scope's classes in that week, all of which may be deleted; raises otherwise."""
    in_scope = and_(_planned_in_week(_calendar(session, scope)), CourseSession.subject_id.in_(scope.subjects()))
    existing = session.execute(select(CourseSession.id, CourseSession.status).where(in_scope)).all()
    if existing and not replace:
        raise ExistingSessionsError(f"{len(existing)} classes already planned for this scope and week")
    kept = [row.id for row in existing if row.status != PLANNED]
    if kept:  # neither PLANNED nor CANCELLED: a status this module does not know, never deleted
        raise ExistingSessionsError(f"classes with another status than {PLANNED}: sessions {kept}")
    return [row.id for row in existing]


def _insert(session: Session, week: Week, solution: model.Solution) -> list[int]:
    type_ids = {key: value for key, value in session.execute(select(SessionType.code, SessionType.id))}
    placed = [(week.problem.sessions_by_id[sid], p) for sid, p in sorted(solution.placements.items())]
    courses = [
        CourseSession(
            subject_id=request.subject_id, session_type_id=type_ids[request.session_type], room_id=placement.room_id,
            start_time=_moment(week, placement, placement.start_min), status=PLANNED,
            end_time=_moment(week, placement, placement.end_min),
        )
        for request, placement in placed
    ]  # fmt: skip
    session.add_all(courses)
    session.flush()  # gives the ids
    for course, (request, _) in zip(courses, placed, strict=True):
        session.add_all(SessionTeacher(session_id=course.id, teacher_id=t, is_primary=i == 0)
                        for i, t in enumerate(sorted(request.teacher_ids)))  # fmt: skip
        session.add_all(SessionGroup(session_id=course.id, group_id=g) for g in sorted(request.group_ids))
    session.flush()
    return [course.id for course in courses]


def _moment(week: Week, placement: model.Placement, minutes: int) -> datetime:
    return weeks.to_aware(week.monday, placement.day, minutes)
