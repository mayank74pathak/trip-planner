from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

# Longest trip we allow. Keeps prompts (and OpenAI cost) reasonable.
MAX_TRIP_DAYS = 30

# Reusable field types with their rules attached
Destination = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
]
Travelers = Annotated[int, Field(ge=1, le=50)]
Budget = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]


def check_date_range(start: date | None, end: date | None) -> None:
    """Raise ValueError if the dates don't make a valid trip."""
    if start is None or end is None:
        return
    if end < start:
        raise ValueError("end_date must be on or after start_date")
    if (end - start).days + 1 > MAX_TRIP_DAYS:
        raise ValueError(f"Trips can be at most {MAX_TRIP_DAYS} days long")


def check_not_in_past(start: date | None) -> None:                    # NEW
    """Raise ValueError if a trip would start before today."""        # NEW
    if start is not None and start < date.today():                    # NEW
        raise ValueError("start_date cannot be in the past")          # NEW


class TripCreate(BaseModel):
    destination: Destination
    start_date: date
    end_date: date
    travelers: Travelers
    budget: Budget

    @model_validator(mode="after")
    def check_dates(self) -> "TripCreate":
        check_not_in_past(self.start_date)                            # NEW
        check_date_range(self.start_date, self.end_date)
        return self


class TripUpdate(BaseModel):
    destination: Destination | None = None
    start_date: date | None = None
    end_date: date | None = None
    travelers: Travelers | None = None
    budget: Budget | None = None


class TripResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    destination: str
    start_date: date
    end_date: date
    travelers: int
    budget: float