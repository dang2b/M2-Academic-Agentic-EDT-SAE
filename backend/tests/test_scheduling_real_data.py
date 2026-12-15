"""The generated-data loader: weekly split of the hours, and a small real instance that algorithms can solve."""
import random

import pytest

from scheduling import real_data
from scheduling.algorithms import ALGORITHMS
from scheduling.evaluation import evaluate

needs_data = pytest.mark.skipif(not (real_data.DATA_DIR / "genere_groups.csv").exists(), reason="no generated data")


@pytest.mark.parametrize("hours", [0.5, 1.5, 3.0, 11.0, 24.0, 52.5])
@pytest.mark.parametrize("assignment_id", [1, 2, 3, 977])
def test_weekly_split_adds_up_to_the_semester_total(hours, assignment_id):
    n_weeks = 17
    total = sum(real_data.sessions_in_week(hours, w, n_weeks, assignment_id) for w in range(n_weeks))
    assert total == max(1, round(hours / 1.5))


def test_rounding_does_not_pile_up_on_the_same_weeks():
    # 17 assignments of 3 h (2 sessions): with a phase per id, the weekly load must not be all in the same weeks
    n_weeks = 17
    per_week = [sum(real_data.sessions_in_week(3.0, w, n_weeks, i) for i in range(1, 18)) for w in range(n_weeks)]
    assert max(per_week) - min(per_week) <= 4


def test_teaching_weeks_skip_a_full_break_week():
    weeks = real_data.teaching_weeks(
        {"start_date": "2026-09-07", "end_date": "2026-11-13"},
        [{"period_type": "BREAK", "start_date": "2026-10-26", "end_date": "2026-10-30"}],
    )
    assert str(weeks[0]) == "2026-09-07" and "2026-10-26" not in {str(w) for w in weeks}


def test_clip_converts_the_offset_to_paris_time():
    from datetime import date

    grid = real_data.TimeGrid()
    # 07:00Z on Monday 2026-11-02 is 08:00 in Paris (UTC+1): the piece starts at 8:30 (grid start)
    pieces = real_data._clip("2026-11-02T07:00:00+00:00", "2026-11-02T10:00:00+00:00", date(2026, 11, 2), grid)
    assert pieces == [(0, 8 * 60 + 30, 11 * 60)]


@needs_data
def test_small_real_instance_is_solved_without_violation():
    problem = real_data.build_problem(real_data.SCOPES["real_small"])
    assert 0 < len(problem.sessions) < 200
    solution = ALGORITHMS["dsatur@1"].solve(problem, random.Random(0), None)
    assert evaluate(problem, solution).feasible
