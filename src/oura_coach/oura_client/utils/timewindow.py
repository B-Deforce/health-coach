from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from beartype import beartype


@beartype
@dataclass(frozen=True)
class DateWindow:
    """A date range for Oura API requests."""

    start_date: dt.date
    end_date: dt.date  # inclusive

    @classmethod
    def last_n_days(cls, days: int) -> "DateWindow":
        """Create a DateWindow for the last N days, ending today."""
        end = dt.date.today()
        start = end - dt.timedelta(days=days)
        return cls(start, end)

    def to_date_params(self) -> dict[str, str]:
        """Covers endpoints that require dates (e.g., sleep, activity)"""
        return {
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
        }

    def to_datetime_params(self) -> dict[str, str]:
        """Covers endpoints that require datetimes (e.g., readiness)"""
        start_dt = dt.datetime.combine(self.start_date, dt.time.min)
        end_dt = dt.datetime.combine(self.end_date, dt.time.max)
        return {
            "start_datetime": start_dt.isoformat(timespec="seconds"),
            "end_datetime": end_dt.isoformat(timespec="seconds"),
        }
