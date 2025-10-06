import datetime as dt
import json
from dataclasses import asdict, dataclass, field
from typing import Any

from beartype import beartype

from oura_coach.oura_client.client import OuraClient
from oura_coach.oura_client.collectors.base import CollectorRegistry
from oura_coach.oura_client.utils.timewindow import DateWindow


@beartype
@dataclass
class OuraSnapshot:
    """Container for the JSON payload you’ll hand to your agents."""

    window: dict[str, str]
    metrics: dict[str, Any] = field(default_factory=dict)
    meta: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> str:
        """Compact JSON string suitable for LLM prompts."""
        return json.dumps(asdict(self), separators=(",", ":"), default=str)

    def to_pretty_json(self) -> str:
        """Human-friendly formatting (for logs, debugging)."""
        return json.dumps(asdict(self), indent=2, sort_keys=True, default=str)


class OuraSnapshotLoader:
    """
    Orchestrates collectors for a given DateWindow and returns an OuraSnapshot.
    """

    def __init__(self, client: OuraClient, registry: CollectorRegistry) -> None:
        self.client = client
        self.registry = registry

    def build(self, window: DateWindow) -> OuraSnapshot:
        metrics = self.registry.run_all(self.client, window)
        now_utc = dt.datetime.now(dt.timezone.utc)
        generated_at = now_utc.isoformat(timespec="seconds")
        return OuraSnapshot(
            window={
                "start_date": window.start_date.isoformat(),
                "end_date": window.end_date.isoformat(),
            },
            metrics=metrics,
            meta={
                "source": "oura_v2",
                "generated_at": generated_at,
            },
        )
