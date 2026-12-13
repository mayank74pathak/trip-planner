"""Load the eval dataset: realistic trip requests the AI is tested on.

Each case gives the start date as "days from today" instead of a fixed date,
so the dataset never goes out of date (the same lesson as the test dates).
"""

import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

DATASET_PATH = Path(__file__).parent / "dataset.jsonl"


@dataclass(frozen=True)
class EvalCase:
    id: str
    destination: str
    start_in_days: int
    days: int
    travelers: int
    budget: float
    tags: list[str] = field(default_factory=list)

    def start_date(self, today: date | None = None) -> date:
        return (today or date.today()) + timedelta(days=self.start_in_days)

    def end_date(self, today: date | None = None) -> date:
        return self.start_date(today) + timedelta(days=self.days - 1)


def load_cases(path: Path = DATASET_PATH, tag: str | None = None) -> list[EvalCase]:
    """Read every case from the JSONL file (one JSON object per line)."""
    cases = []
    with open(path, encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                cases.append(EvalCase(**json.loads(line)))
            except (json.JSONDecodeError, TypeError) as exc:
                raise ValueError(f"{path.name} line {line_number}: {exc}") from exc

    if tag is not None:
        cases = [case for case in cases if tag in case.tags]
    return cases