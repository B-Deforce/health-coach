import time
from typing import Any, Literal

import requests
from beartype import beartype


@beartype
class OuraClient:
    """
    Minimal v2 Oura Cloud API client with:
      - bearer auth
      - pagination support (next_token)
      - simple retry/backoff
    """

    BASE_URL = "https://api.ouraring.com/v2"

    def __init__(
        self,
        access_token: str,
        timeout_s: int = 30,
        max_retries: int = 3,
        backoff_s: float = 1.25,
        session: requests.Session | None = None,
    ) -> None:
        if not access_token:
            raise ValueError("Missing Oura access token.")
        self._token = access_token
        self._timeout = timeout_s
        self._max_retries = max_retries
        self._backoff = backoff_s
        self._session = session or requests.Session()

    def _headers(self) -> dict[str, str]:
        """Common headers for Oura API requests."""
        return {"Authorization": f"Bearer {self._token}"}

    def _request(self, method: Literal["GET"], path: str, params: dict[str, Any]) -> dict[str, Any]:
        """Make an HTTP request to the Oura API with retries and backoff."""
        url = f"{self.BASE_URL}{path}"
        for attempt in range(1, self._max_retries + 1):
            try:
                resp = self._session.request(
                    method=method,
                    url=url,
                    headers=self._headers(),
                    params=params,
                    timeout=self._timeout,
                )
                if resp.status_code >= 400:
                    # Surface Oura error details if present
                    try:
                        err = resp.json()
                    except Exception:
                        err = {"detail": resp.text}
                    raise requests.HTTPError(f"{resp.status_code} {resp.reason}: {err}")
                return resp.json()
            except (requests.Timeout, requests.ConnectionError, requests.HTTPError):
                if attempt == self._max_retries:
                    raise
                time.sleep(self._backoff * attempt)
        raise RuntimeError("Unreachable")

    def get_collection(
        self,
        resource: str,
        params: dict[str, Any],
        page_limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """
        Iterate v2 usercollection endpoints with next_token pagination.
        Example resource: '/usercollection/daily_sleep'
        """
        out: list[dict[str, Any]] = []
        token: str | None = None
        pages = 0

        while True:
            q = dict(params)
            if token:
                q["next_token"] = token

            data = self._request("GET", resource, q)
            # By convention, v2 returns a 'data' list and optional 'next_token'
            items = data.get("data", [])
            out.extend(items)
            token = data.get("next_token")
            pages += 1

            if not token:
                break
            if page_limit is not None and pages >= page_limit:
                break
        return out
