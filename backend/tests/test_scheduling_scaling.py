import csv
from collections import defaultdict

import pytest

from scheduling.algorithms import dsatur, greedy
from scheduling.evaluation import evaluate
from scheduling.examples import demo, tiny
from scheduling.io import problem_to_dict
from scheduling.model import Group, Preference, Problem, Room, SessionRequest, Unavailability, hm
from scheduling.scaling import growth_exponent, main, measure, replicate, summarize


def test_one_copy_is_the_original():
    assert problem_to_dict(replicate(demo(), 1)) == problem_to_dict(demo())


def test_copies_multiply_everything_and_never_collide():
    base, big = demo(), replicate(demo(), 3)
    assert len(big.sessions) == 3 * len(base.sessions)
    assert len(big.groups) == 3 * len(base.groups) and len(big.rooms) == 3 * len(base.rooms)
    assert len({t for s in big.sessions for t in s.teacher_ids}) == 3 * 7  # demo has 7 teachers
    assert len({r.id for r in big.rooms}) == len(big.rooms)


def test_shared_rooms_stay_the_same_set():
    base, big = demo(), replicate(demo(), 3, shared_rooms=True)
    assert len(big.rooms) == len(base.rooms)
    assert len(big.room_unavailabilities) == len(base.room_unavailabilities)
    ids = [s.id for s in big.sessions]
    assert len(set(ids)) == len(ids) == 3 * len(base.sessions)


def test_copies_are_independent_in_the_conflict_graph():
    base, big = demo(), replicate(demo(), 2)
    stride = max(s.id for s in base.sessions) + 1
    for session in big.sessions:
        same_copy = session.id // stride
        assert all(other // stride == same_copy for other in big.conflicts[session.id])


def test_unavailabilities_and_preferences_follow_their_copy():
    base, big = demo(), replicate(demo(), 2)
    assert len(big.teacher_unavailabilities) == 2 * len(base.teacher_unavailabilities)
    assert len(big.preferences) == 2 * len(base.preferences)
    session_stride = max(s.id for s in base.sessions) + 1
    teacher_stride = max(t for s in base.sessions for t in s.teacher_ids) + 1
    teachers_of_copy = defaultdict(set)
    for session in big.sessions:
        teachers_of_copy[session.id // session_stride] |= session.teacher_ids
    for unavailability in big.teacher_unavailabilities:  # each one points at a teacher of its own copy
        assert unavailability.resource_id in teachers_of_copy[unavailability.resource_id // teacher_stride]
    for preference in big.preferences:
        assert preference.teacher_id in teachers_of_copy[preference.teacher_id // teacher_stride]


@pytest.mark.parametrize("shared", [False, True])
def test_replicated_problems_are_solved_without_violations(shared):
    problem = replicate(demo(), 3, shared_rooms=shared)
    result = evaluate(problem, dsatur.solve(problem))
    assert result.hard_violations == 0


def test_independent_copies_are_all_placed():
    problem = replicate(demo(), 3)
    assert evaluate(problem, greedy.solve(problem)).unplaced == 0


def test_replicate_rejects_zero_copies():
    with pytest.raises(ValueError):
        replicate(tiny(), 0)


def test_growth_exponent_recovers_a_power_law():
    assert growth_exponent([(1, 1.0), (2, 4.0), (4, 16.0), (8, 64.0)]) == pytest.approx(2.0)
    assert growth_exponent([(10, 3.0), (20, 6.0), (40, 12.0)]) == pytest.approx(1.0)
    assert growth_exponent([(5, 1.0)]) is None
    assert growth_exponent([(5, 1.0), (5, 2.0)]) is None  # same size: no slope


def test_measure_reports_one_row_per_run_with_the_replicated_size():
    rows = measure(tiny(), "tiny", [1, 2], [greedy.ALGORITHM], seeds=1, shared_rooms=False, time_limit_s=None)
    assert [(r["copies"], r["sessions"], r["instance"]) for r in rows] == [(1, 4, "tiny_x1"), (2, 8, "tiny_x2")]
    assert "time ~ sessions^" in "\n".join(summarize(rows))


def test_cli_writes_the_csv(tmp_path):
    output = tmp_path / "scaling.csv"
    main(["-b", "tiny", "-c", "1", "2", "-a", "greedy@1", "-o", str(output)])
    with output.open() as f:
        rows = list(csv.DictReader(f))
    assert [r["sessions"] for r in rows] == ["4", "8"] and rows[0]["shared_rooms"] == "False"


def hand_built() -> Problem:
    """Corner cases for the id shifts: teachers that teach nothing, subject 0 and None, a closed room."""
    return Problem(
        rooms=(Room(5, capacity=30, name="R"),),
        groups=(Group(1, size=20, name="G"), Group(2, size=10, parent_id=1)),
        sessions=(
            SessionRequest(1, 60, frozenset({3}), frozenset({1}), subject_id=0),
            SessionRequest(2, 60, frozenset({3}), frozenset({2}), subject_id=None),
        ),
        teacher_unavailabilities=(Unavailability(9, 0, hm(8, 30), hm(10)),),  # teacher 9 teaches nothing
        room_unavailabilities=(Unavailability(5, 1, hm(8, 30), hm(10)),),
        preferences=(Preference(8, day=0),),  # teacher 8 teaches nothing
        teacher_names={7: "Seven"},  # teacher 7 appears nowhere else
    )


def test_ids_that_only_appear_outside_the_sessions_are_shifted_too():
    big = replicate(hand_built(), 3)
    # strides: teachers max id 9 -> 10, rooms max 5 -> 6, groups max 2 -> 3, subjects max 0 -> 1
    assert {t for s in big.sessions for t in s.teacher_ids} == {3, 13, 23}
    assert {u.resource_id for u in big.teacher_unavailabilities} == {9, 19, 29}
    assert {p.teacher_id for p in big.preferences} == {8, 18, 28}
    assert set(big.teacher_names) == {7, 17, 27}
    assert {r.id for r in big.rooms} == {5, 11, 17}
    assert {u.resource_id for u in big.room_unavailabilities} == {5, 11, 17}
    assert {s.subject_id for s in big.sessions} == {0, 1, 2, None}
    assert {(g.id, g.parent_id) for g in big.groups} == {(1, None), (2, 1), (4, None), (5, 4), (7, None), (8, 7)}


def test_shared_rooms_keep_a_single_closure():
    big = replicate(hand_built(), 3, shared_rooms=True)
    assert [r.id for r in big.rooms] == [5] and len(big.room_unavailabilities) == 1


def test_zero_copies_is_a_usage_error():
    with pytest.raises(SystemExit):
        main(["-c", "0"])
