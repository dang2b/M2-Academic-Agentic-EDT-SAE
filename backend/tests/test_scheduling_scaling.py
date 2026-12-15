import csv

import pytest

from scheduling.algorithms import dsatur, greedy
from scheduling.evaluation import evaluate
from scheduling.examples import demo, tiny
from scheduling.io import problem_to_dict
from scheduling.model import Solution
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
    assert {s.id for s in big.sessions} >= {s.id for s in base.sessions}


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
    teachers = {t for s in big.sessions for t in s.teacher_ids}
    assert {u.resource_id for u in big.teacher_unavailabilities} <= teachers
    assert {p.teacher_id for p in big.preferences} <= teachers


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
