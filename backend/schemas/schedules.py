"""Contract of the timetable generation endpoint."""
from datetime import date
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, Field

AlgorithmName = Literal["greedy", "dsatur", "simulated_annealing"]


class GenerateIn(BaseModel):
    semester_id: int
    algorithm: AlgorithmName = "greedy"
    program_id: int | None = None
    start_date: date | None = None
    end_date: date | None = None
    dry_run: bool = Field(default=True, description="Si true, la proposition n'est pas enregistrée en base")
    params: dict[str, Any] = Field(default_factory=dict, description="Paramètres propres à l'algorithme")


class GeneratedSessionOut(BaseModel):
    subject_id: int
    session_type_id: int
    room_id: int | None = None
    start_time: AwareDatetime
    end_time: AwareDatetime
    teacher_ids: list[int] = Field(default_factory=list)
    group_ids: list[int] = Field(default_factory=list)


class MetricsOut(BaseModel):
    placed_sessions: int
    unplaced_sessions: int
    hard_conflicts: int
    gap_count: int = 0
    preference_satisfaction_rate: float = 0.0


class GenerateOut(BaseModel):
    algorithm: AlgorithmName
    semester_id: int
    dry_run: bool
    execution_time_ms: float
    score: float
    metrics: MetricsOut
    sessions: list[GeneratedSessionOut]
