from typing import ClassVar, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, model_validator


class OutModel(BaseModel):
    """Response models are read from ORM objects."""

    model_config = ConfigDict(from_attributes=True)


class PatchModel(BaseModel):
    """Partial update: only the fields sent are changed. An explicit null is ignored, except
    for the nullable columns listed in `nullable`, which it clears."""

    nullable: ClassVar[frozenset[str]] = frozenset()

    def changes(self) -> dict:
        sent = self.model_dump(exclude_unset=True)
        return {name: value for name, value in sent.items() if value is not None or name in self.nullable}


class TimeRange(BaseModel):
    start_time: AwareDatetime  # a time without zone is refused
    end_time: AwareDatetime

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.end_time <= self.start_time:
            raise ValueError("end_time doit être postérieure à start_time")
        return self
