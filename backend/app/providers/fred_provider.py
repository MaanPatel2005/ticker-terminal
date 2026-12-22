"""FRED, the Federal Reserve Bank of St. Louis economic database (free).

Two ways in:
- FredApiProvider: the official JSON API. Needs a free key (FRED_API_KEY).
  FRED only accepts the key as a URL parameter, which is why httpx request
  logging is turned down in app/core/logging.py.
- FredCsvProvider: the public CSV download used by FRED's own charts. No key.
"""

import csv
import io
from datetime import date

import httpx

from app.providers.base import ProviderError
from app.schemas.overview import EconPoint

API_URL = "https://api.stlouisfed.org/fred/series/observations"
CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"


def _point(day: str, value: str) -> EconPoint | None:
    """FRED marks missing observations with "." (or leaves them empty)."""
    try:
        return EconPoint(date=date.fromisoformat(day), value=float(value))
    except (TypeError, ValueError):
        return None


def _get(client: httpx.Client, url: str, params: dict[str, str]) -> httpx.Response:
    try:
        response = client.get(url, params=params)
    except httpx.HTTPError as exc:
        raise ProviderError(f"FRED request failed: {type(exc).__name__}") from exc
    if response.status_code != 200:
        raise ProviderError(f"FRED returned HTTP {response.status_code}")
    return response


class FredApiProvider:
    name = "fred-api"

    def __init__(self, api_key: str, client: httpx.Client | None = None) -> None:
        self._key = api_key
        self._client = client or httpx.Client(timeout=15.0)

    def get_series(self, series_id: str, start: date) -> list[EconPoint]:
        response = _get(
            self._client,
            API_URL,
            {
                "series_id": series_id,
                "api_key": self._key,
                "file_type": "json",
                "observation_start": start.isoformat(),
            },
        )
        rows = response.json().get("observations", [])
        points = [p for r in rows if (p := _point(r.get("date"), r.get("value")))]
        if not points:
            raise ProviderError(f"FRED API returned no observations for {series_id}")
        return points


class FredCsvProvider:
    name = "fred-csv"

    def __init__(self, client: httpx.Client | None = None) -> None:
        self._client = client or httpx.Client(timeout=15.0, follow_redirects=True)

    def get_series(self, series_id: str, start: date) -> list[EconPoint]:
        response = _get(self._client, CSV_URL, {"id": series_id, "cosd": start.isoformat()})
        reader = csv.reader(io.StringIO(response.text))
        header = next(reader, None)
        if not header or len(header) < 2:
            raise ProviderError(f"FRED CSV for {series_id} has no header")
        points = [p for row in reader if len(row) >= 2 and (p := _point(row[0], row[1]))]
        if not points:
            raise ProviderError(f"FRED CSV returned no observations for {series_id}")
        return points
