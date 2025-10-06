from abc import ABC
from dataclasses import dataclass
from typing import Any

from beartype import beartype

from oura_coach.oura_client.client import OuraClient
from oura_coach.oura_client.utils.timewindow import DateWindow


@beartype
@dataclass
class CollectorConfig:
    """Optional configuration for BaseCollector behavior."""

    include_fields: list[str] | None = None
    exclude_fields: list[str] | None = None
    drop_rows_if: dict[str, Any] | None = None
    summarize: bool = True


@beartype
class BaseCollector(ABC):
    """Template-method base for all collectors."""

    name: str = "base"
    resource: str = ""
    uses_datetime: bool = False

    def __init__(self, config: CollectorConfig | None = None) -> None:
        self.config = config or CollectorConfig()

    def collect(self, client: OuraClient, window: DateWindow) -> dict[str, Any]:
        """Main entry point called by the registry."""
        raw = self._fetch(client, window)
        rows = self._filter_rows(raw)
        rows = self._transform_rows(rows)
        data = self._filter_fields(rows)
        payload = {"data": data}
        if self.config.summarize:
            summary = self._process_summary(data)
            if summary:
                payload["summary"] = summary
        return payload

    def _fetch(self, client: OuraClient, window: DateWindow) -> list[dict[str, Any]]:
        """Fetch raw data from Oura API."""
        if not self.resource:
            raise NotImplementedError("Subclass must define 'resource'.")
        params = window.to_datetime_params() if self.uses_datetime else window.to_date_params()
        return client.get_collection(self.resource, params)

    def _filter_fields(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Include/exclude fields based on config."""
        inc = set(self.config.include_fields or [])
        exc = set(self.config.exclude_fields or [])
        if not inc and not exc:
            return rows

        def keep_field(path: str) -> bool:
            """Decide whether to keep a field based on include/exclude lists."""
            if inc:
                return any(path == i or path.startswith(i + ".") for i in inc)
            if exc:
                return not any(path == e or path.startswith(e + ".") for e in exc)
            return True

        def prune(d: dict[str, Any], prefix: str = "") -> dict[str, Any]:
            """Recursively prune dict based on keep_field."""
            out = {}
            for k, v in d.items():
                path = f"{prefix}.{k}" if prefix else k
                if not keep_field(path):
                    continue
                if isinstance(v, dict):
                    v = prune(v, path)
                out[k] = v
            return out

        return [prune(r) for r in rows]

    def _filter_rows(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Drop rows based on config.drop_rows_if."""
        drop_map = self.config.drop_rows_if
        if not drop_map:
            return rows

        paths = {k: k.split(".") for k in drop_map}

        def get_by_path_present(d: dict[str, Any], parts: list[str]) -> tuple[bool, Any]:
            cur: Any = d
            for p in parts:
                if not isinstance(cur, dict):
                    return False, None
                if p not in cur:
                    return False, None
                cur = cur[p]
            return True, cur  # present, value

        missing: list[tuple[int, str]] = []
        out: list[dict[str, Any]] = []

        for idx, r in enumerate(rows):
            should_drop = False
            for key, parts in paths.items():
                present, val = get_by_path_present(r, parts)
                if not present:
                    missing.append((idx, key))
                    continue
                if val in drop_map[key]:
                    should_drop = True
                    break
            if not should_drop:
                out.append(r)

        if missing:
            examples = ", ".join(f"row {i} → '{k}'" for i, k in missing[:5])
            raise KeyError(
                f"Missing required drop key path(s) in {len(missing)} row(s): {examples}"
                + (" …" if len(missing) > 5 else "")
            )

        return out

    def _transform_rows(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Override in subclass to modify rows as needed."""
        return rows

    def _process_summary(self, rows: list[dict[str, Any]]) -> dict[str, Any] | None:
        """Override in subclass to return a summary dict."""
        return None


@beartype
class CollectorRegistry:
    """Registry and orchestrator for BaseCollectors."""

    def __init__(self) -> None:
        self._collectors: dict[str, BaseCollector] = {}

    def register(self, collector: BaseCollector) -> None:
        if collector.name in self._collectors:
            raise ValueError(f"Collector '{collector.name}' already registered.")
        self._collectors[collector.name] = collector

    def names(self) -> list[str]:
        return list(self._collectors.keys())

    def run_all(self, client: OuraClient, window: DateWindow) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for name, c in self._collectors.items():
            result[name] = c.collect(client, window)
        return result
