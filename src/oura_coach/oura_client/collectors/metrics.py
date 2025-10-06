from typing import Any

import numpy as np
from beartype import beartype

from oura_coach.oura_client.collectors.base import BaseCollector, CollectorConfig


@beartype
class DailyReadinessCollector(BaseCollector):
    """Collector for daily readiness scores."""

    name = "daily_readiness"
    resource = "/usercollection/daily_readiness"

    def __init__(self) -> None:
        super().__init__(CollectorConfig(summarize=False))


@beartype
class SleepPeriodsCollector(BaseCollector):
    """Collector for sleep periods (detailed sleep data).
    Each record represents a sleep session with detailed metrics.
    We drop some high-frequency fields to reduce payload size and irrelevance.
    """

    name = "sleep_periods"
    resource = "/usercollection/sleep"

    def __init__(self) -> None:
        config = CollectorConfig(
            exclude_fields=[
                "id",
                "movement_30_sec",
                "sleep_phase_5_min",
                "heart_rate.interval",
                "heart_rate.timestamp",
                "hrv.interval",
                "hrv.timestamp",
                "period",
                "ring_id",
                "sleep_algorithm_version",
                "sleep_analysis_reason",
            ],
            drop_rows_if={"type": "sleep"},
            summarize=False,
        )
        super().__init__(config=config)

    def _transform_rows(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for r in rows:
            rr = dict(r)
            hrv = rr.get("hrv")
            hr = rr.get("heart_rate")

            if isinstance(hrv, dict):
                vals = [x for x in hrv.get("items", []) if isinstance(x, (int, float))]
                if vals:
                    mean_val = float(np.mean(vals))
                    std_val = float(np.std(vals, ddof=1))
                    min_val = float(np.min(vals))
                    max_val = float(np.max(vals))
                else:
                    mean_val = None
                    std_val = None
                    min_val = None
                    max_val = None
                rr["hrv"] = {"mean": mean_val, "std": std_val, "min": min_val, "max": max_val}

            if isinstance(hr, dict):
                vals = [x for x in hr.get("items", []) if isinstance(x, (int, float))]
                if vals:
                    mean_val = float(np.mean(vals))
                    std_val = float(np.std(vals, ddof=1))
                    min_val = float(np.min(vals))
                    max_val = float(np.max(vals))
                else:
                    mean_val = None
                    std_val = None
                rr["heart_rate"] = {
                    "mean": mean_val,
                    "std": std_val,
                    "min": min_val,
                    "max": max_val,
                }

            out.append(rr)

        return out
