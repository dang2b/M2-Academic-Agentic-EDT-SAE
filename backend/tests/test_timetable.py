"""The bridge between the database and the scheduling model, against the real PostgreSQL."""
import random
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import Engine, func, select, update
from sqlalchemy.orm import Session

import generate_timetable
from load_generated import load
from models.pedagogy import AcademicYear, CalendarPeriod, Group, Program, Semester, SessionType, StudentGroup, Subject
from models.rooms import Room, RoomUnavailability
from models.sessions import (
    CourseSession, SessionGroup, SessionTeacher, TeacherPreference, TeachingAssignment, UserUnavailability,
)  # fmt: skip
from models.users import User
from repositories.timetable import (
    PLANNING_LOCK, ExistingSessionsError, IncompleteSolutionError, Scope, StaleWeekError, TimetableError, list_teaching_weeks, load_week, save_week,
)  # fmt: skip
from scheduling import real_data
from scheduling.algorithms import ALGORITHMS
from scheduling.evaluation import evaluate
from scheduling.model import Placement, Preference, Solution, Unavailability

# Three weeks: 7, 14 and 21 September 2026 (summer time, UTC+2)
START, END = date(2026, 9, 7), date(2026, 9, 25)


@dataclass
class World:
    session: Session
    semester: Semester
    program: Program
    promo: Group
    td: Group
    teacher: User
    room: Room
    subject: Subject
    types: dict[str, int]

    def add(self, *rows):
        self.session.add_all(rows)
        self.session.flush()
        return rows[0]

    def user(self, name: str) -> User:
        return self.add(User(last_name=name, first_name="X", email=f"{name}@exemple.test", password_hash="!"))

    def assign(self, group: Group, hours: str, code: str = "CM", **kwargs) -> TeachingAssignment:
        values = {"teacher_id": self.teacher.id, "subject_id": self.subject.id} | kwargs
        return self.add(TeachingAssignment(session_type_id=self.types[code], group_id=group.id,
                                           planned_hours=Decimal(hours), **values))  # fmt: skip

    def other_program(self) -> tuple[Subject, Group]:
        program = self.add(Program(name="Licence Droit"))
        subject = self.add(Subject(code="D1", title="Droit", program_id=program.id, semester_id=self.semester.id))
        group = self.add(Group(name="L1 Droit", group_type="PROMO", program_id=program.id,
                               academic_year_id=self.semester.academic_year_id))  # fmt: skip
        return subject, group

    def book(self, subject: Subject, group: Group, start: datetime, end: datetime, status="PLANNED") -> CourseSession:
        course = self.add(CourseSession(subject_id=subject.id, session_type_id=self.types["CM"], room_id=self.room.id,
                                        start_time=start, end_time=end, status=status))  # fmt: skip
        self.add(SessionTeacher(session_id=course.id, teacher_id=self.teacher.id),
                 SessionGroup(session_id=course.id, group_id=group.id))  # fmt: skip
        return course

    def scope(self, week: int = 0) -> Scope:
        return Scope(self.semester.id, week, frozenset({self.program.id}))

    def solved(self, week: int = 0):
        loaded = load_week(self.session, self.scope(week))
        return loaded, ALGORITHMS["dsatur@1"].solve(loaded.problem, random.Random(0), None)


@pytest.fixture
def world(session: Session) -> World:
    def add(row):
        session.add(row)
        session.flush()
        return row

    year = add(AcademicYear(label="2026-2027", start_date=date(2026, 9, 1), end_date=date(2027, 8, 31)))
    program = add(Program(name="Master Informatique"))
    semester = add(Semester(label="S1", academic_year_id=year.id, start_date=START, end_date=END))
    promo = add(Group(name="M1", group_type="PROMO", program_id=program.id, academic_year_id=year.id))
    td = add(Group(name="TD1", group_type="TD", program_id=program.id, academic_year_id=year.id,
                   parent_group_id=promo.id))  # fmt: skip
    teacher = add(User(last_name="Martin", first_name="Lea", email="lea@exemple.test", password_hash="!"))
    room = add(Room(name="A1", capacity=30, room_type="SALLE"))
    subject = add(Subject(code="S1", title="Algorithmique", program_id=program.id, semester_id=semester.id))
    types = {key: value for key, value in session.execute(select(SessionType.code, SessionType.id))}
    return World(session, semester, program, promo, td, teacher, room, subject, types)


def test_week_is_loaded_as_a_problem(world: World) -> None:
    world.assign(world.td, "9", "TD", room_type="SALLE")  # 6 sessions over 3 weeks
    students = [world.user("a"), world.user("b")]
    world.add(StudentGroup(user_id=students[0].id, group_id=world.promo.id),
              StudentGroup(user_id=students[0].id, group_id=world.td.id),
              StudentGroup(user_id=students[1].id, group_id=world.td.id))  # fmt: skip

    week = load_week(world.session, world.scope())

    assert week.monday == START
    assert [(s.duration_min, s.session_type, s.room_type, s.label) for s in week.problem.sessions] == [
        (90, "TD", None, "Algorithmique")] * 2  # fmt: skip
    # b is enrolled in the TD only, and still counts once in the promotion, as a does
    assert {g.id: (g.size, g.parent_id) for g in week.problem.groups} == {
        world.promo.id: (2, None), world.td.id: (2, world.promo.id)}  # fmt: skip


def test_unavailabilities_and_preferences_of_the_week(world: World) -> None:
    world.assign(world.promo, "4.5")
    teacher, room = world.teacher.id, world.room.id
    monday_morning = {"start_time": datetime(2026, 9, 7, 7, tzinfo=UTC), "end_time": datetime(2026, 9, 7, 8, tzinfo=UTC)}
    next_week = {"start_time": datetime(2026, 9, 14, 7, tzinfo=UTC), "end_time": datetime(2026, 9, 14, 8, tzinfo=UTC)}
    world.add(UserUnavailability(user_id=teacher, **monday_morning), UserUnavailability(user_id=teacher, **next_week),
              RoomUnavailability(room_id=room, **monday_morning),
              TeacherPreference(teacher_id=teacher, day_of_week=2, time_slot="MORNING", priority=3),
              TeacherPreference(teacher_id=teacher, day_of_week=3, subject_id=world.subject.id))  # fmt: skip

    problem = load_week(world.session, world.scope()).problem

    assert problem.teacher_unavailabilities == (Unavailability(teacher, 0, 540, 600),)  # 7:00Z is 9:00 in Paris
    assert problem.room_unavailabilities == (Unavailability(room, 0, 540, 600),)
    assert problem.preferences == (Preference(teacher, 1, "MORNING", 3),)


def test_no_class_on_a_holiday(world: World) -> None:
    world.assign(world.promo, "27")  # 6 sessions a week
    world.add(CalendarPeriod(academic_year_id=world.semester.academic_year_id, period_type="PUBLIC_HOLIDAY",
                             label="Férié", start_date=START, end_date=START))  # fmt: skip
    week, solution = world.solved()
    assert evaluate(week.problem, solution).feasible
    assert 0 not in {p.day for p in solution.placements.values()}


def test_solution_is_written_in_local_time(world: World) -> None:
    world.assign(world.promo, "4.5")  # 1 session a week
    week = load_week(world.session, world.scope())
    [request] = week.problem.sessions
    solution = Solution()
    solution.place(Placement(request.id, 1, 510, 600, world.room.id))

    [course_id] = save_week(world.session, week, solution)

    course = world.session.get(CourseSession, course_id)
    world.session.refresh(course)
    assert course.start_time == datetime(2026, 9, 8, 6, 30, tzinfo=UTC)
    assert course.end_time == datetime(2026, 9, 8, 8, 0, tzinfo=UTC)
    assert (course.room_id, course.subject_id, course.status) == (world.room.id, world.subject.id, "PLANNED")
    teacher = world.session.scalars(select(SessionTeacher).filter_by(session_id=course_id)).one()
    assert (teacher.teacher_id, teacher.is_primary) == (world.teacher.id, True)
    assert world.session.scalars(select(SessionGroup.group_id).filter_by(session_id=course_id)).all() == [world.promo.id]


def test_existing_classes_are_replaced_only_on_request(world: World) -> None:
    world.assign(world.promo, "4.5")
    start, end = datetime(2026, 9, 9, 8, tzinfo=UTC), datetime(2026, 9, 9, 9, tzinfo=UTC)
    cancelled = world.book(world.subject, world.promo, start, end, status="CANCELLED")
    later = world.book(world.subject, world.promo, start.replace(day=16), end.replace(day=16))
    week, solution = world.solved()
    first = save_week(world.session, week, solution)

    with pytest.raises(ExistingSessionsError):
        save_week(world.session, week, solution)
    second = save_week(world.session, week, solution, replace=True)

    ids = set(world.session.scalars(select(CourseSession.id)))
    assert ids == {cancelled.id, later.id, *second} and not ids & set(first)


def test_classes_of_other_programs_block_their_teacher_and_room(world: World) -> None:
    world.assign(world.promo, "4.5")
    subject, group = world.other_program()
    world.book(subject, group, datetime(2026, 9, 7, 6, 30, tzinfo=UTC), datetime(2026, 9, 7, 8, tzinfo=UTC))
    problem = load_week(world.session, world.scope()).problem
    assert problem.teacher_unavailabilities == (Unavailability(world.teacher.id, 0, 510, 600),)
    assert problem.room_unavailabilities == (Unavailability(world.room.id, 0, 510, 600),)


def test_room_taken_while_solving_is_refused(world: World) -> None:
    world.assign(world.promo, "4.5")
    week, solution = world.solved()
    subject, group = world.other_program()
    [placement] = solution.placements.values()
    assert (placement.day, placement.start_min) == (0, 510)
    world.book(subject, group, datetime(2026, 9, 7, 6, 30, tzinfo=UTC), datetime(2026, 9, 7, 8, tzinfo=UTC))
    with pytest.raises(StaleWeekError, match="room_unavailable"):
        save_week(world.session, week, solution)


def test_assignments_changed_while_solving_are_refused(world: World) -> None:
    world.assign(world.promo, "4.5")
    week, solution = world.solved()
    world.assign(world.promo, "4.5", "TD")
    with pytest.raises(StaleWeekError, match="changed"):
        save_week(world.session, week, solution)


def test_class_shared_with_another_program_is_refused(world: World) -> None:
    world.assign(world.promo, "4.5")  # the other class is for a TD of this promotion
    subject, _ = world.other_program()
    world.book(subject, world.td, datetime(2026, 9, 7, 7, tzinfo=UTC), datetime(2026, 9, 7, 8, tzinfo=UTC))
    with pytest.raises(TimetableError, match="outside"):
        load_week(world.session, world.scope())


@pytest.mark.parametrize("week", [-1, 3])
def test_unknown_week_or_semester(world: World, week: int) -> None:
    with pytest.raises(TimetableError, match="out of range"):
        load_week(world.session, world.scope(week))
    with pytest.raises(TimetableError, match="unknown semester"):
        list_teaching_weeks(world.session, 0)


def test_command_writes_only_with_save(world: World, monkeypatch, capsys) -> None:
    world.assign(world.promo, "4.5")
    world.session.commit()  # releases the savepoint, still rolled back by the fixture
    connection = world.session.connection()
    monkeypatch.setattr(generate_timetable, "SessionLocal",
                        lambda: Session(bind=connection, join_transaction_mode="create_savepoint"))  # fmt: skip
    command = ["--semester", str(world.semester.id), "--program", str(world.program.id)]

    generate_timetable.main(command)
    assert world.session.scalar(select(func.count()).select_from(CourseSession)) == 0
    generate_timetable.main([*command, "--save"])
    assert world.session.scalar(select(func.count()).select_from(CourseSession)) == 3
    assert capsys.readouterr().out.count("1/1 placed") == 6
    with pytest.raises(SystemExit, match="already planned"):
        generate_timetable.main([*command, "--save"])


def test_group_of_another_program_is_not_double_booked(world: World) -> None:
    subject, group = world.other_program()
    world.assign(group, "4.5")  # a subject of the scope, taught to a group of the other program
    world.book(subject, group, datetime(2026, 9, 7, 7, tzinfo=UTC), datetime(2026, 9, 7, 8, tzinfo=UTC))
    with pytest.raises(TimetableError, match="outside"):
        load_week(world.session, world.scope())


def test_a_week_without_open_day_receives_no_hours(world: World) -> None:
    year = world.semester.academic_year_id
    world.add(CalendarPeriod(academic_year_id=year, period_type="BREAK", label="Pont",
                             start_date=date(2026, 9, 14), end_date=date(2026, 9, 17)),
              CalendarPeriod(academic_year_id=year, period_type="PUBLIC_HOLIDAY", label="Férié",
                             start_date=date(2026, 9, 18), end_date=date(2026, 9, 18)))  # fmt: skip
    world.semester.start_date = date(2026, 9, 5)  # a Saturday: the week of 31 August has no open day either
    world.session.flush()
    world.assign(world.promo, "18")
    assert list_teaching_weeks(world.session, world.semester.id) == [date(2026, 9, 7), date(2026, 9, 21)]
    assert sum(len(load_week(world.session, world.scope(w)).problem.sessions) for w in (0, 1)) == 12


def test_no_class_before_the_first_day_of_the_semester(world: World) -> None:
    world.semester.start_date = date(2026, 9, 9)  # a Wednesday
    world.assign(world.promo, "13.5")
    _, solution = world.solved()
    assert solution.placements and min(p.day for p in solution.placements.values()) == 2


def test_winter_time(world: World) -> None:
    world.semester.start_date, world.semester.end_date = date(2026, 11, 2), date(2026, 11, 6)
    world.assign(world.promo, "1.5")
    week, solution = world.solved()
    [course_id] = save_week(world.session, week, solution)
    start = world.session.scalar(select(CourseSession.start_time).filter_by(id=course_id))
    assert start == datetime(2026, 11, 2, 7, 30, tzinfo=UTC)


def test_partial_solution_never_replaces_a_week_silently(world: World) -> None:
    world.assign(world.promo, "4.5")
    week, solution = world.solved()
    saved = save_week(world.session, week, solution)
    with pytest.raises(IncompleteSolutionError):
        save_week(world.session, week, Solution(), replace=True)
    assert world.session.scalars(select(CourseSession.id)).all() == saved
    assert save_week(world.session, week, Solution(), replace=True, allow_partial=True) == []


def test_classes_with_an_unknown_status_are_never_deleted(world: World) -> None:
    world.assign(world.promo, "4.5")
    week, solution = world.solved()
    world.book(world.subject, world.promo, datetime(2026, 9, 9, 8, tzinfo=UTC), datetime(2026, 9, 9, 9, tzinfo=UTC),
               status="DONE")  # fmt: skip
    with pytest.raises(ExistingSessionsError, match="status"):
        save_week(world.session, week, solution, replace=True)


def test_changes_are_seen_even_if_the_objects_are_already_loaded(world: World) -> None:
    assignment = world.assign(world.promo, "4.5")
    week, solution = world.solved()
    world.session.execute(update(TeachingAssignment).values(planned_hours=27),
                          execution_options={"synchronize_session": False})  # fmt: skip
    assert assignment.planned_hours == Decimal("4.5")  # stale on purpose
    with pytest.raises(StaleWeekError, match="changed"):
        save_week(world.session, week, solution)


def test_writing_takes_the_planning_lock(world: World, engine: Engine) -> None:
    world.assign(world.promo, "4.5")
    week, solution = world.solved()
    with engine.connect() as other:
        free = select(func.pg_try_advisory_xact_lock(PLANNING_LOCK))
        assert other.scalar(free) is True
        other.rollback()
        save_week(world.session, week, solution)
        assert other.scalar(free) is False


def test_unknown_program(world: World) -> None:
    with pytest.raises(TimetableError, match="unknown programs"):
        load_week(world.session, Scope(world.semester.id, 0, frozenset({0})))


@pytest.mark.skipif(not (real_data.DATA_DIR / "genere_groups.csv").exists(), reason="no generated data")
def test_database_and_csv_loaders_give_the_same_problem(session: Session) -> None:
    load(session.connection(), real_data.DATA_DIR)
    scope = real_data.SCOPES["real_small"]
    programs = select(Program.id).where(func.upper(Program.name).startswith(scope["program_name"]))
    week = load_week(session, Scope(1, real_data.REFERENCE_WEEK, frozenset(session.scalars(programs))))
    expected = real_data.build_problem(scope)

    assert tuple(replace(s, label=None) for s in week.problem.sessions) == expected.sessions
    for name in ("rooms", "groups", "teacher_unavailabilities", "room_unavailabilities", "preferences"):
        assert getattr(week.problem, name) == getattr(expected, name), name

    solution = ALGORITHMS["dsatur@1"].solve(week.problem, random.Random(0), None)
    assert len(save_week(session, week, solution)) == len(expected.sessions)
