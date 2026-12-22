"""Finnhub (free tier: 60 calls/minute).

Used as the primary news source and a fallback for quotes and profiles.

The API key is sent in a header, not the URL, so it never shows up in logs.
Historical candles are a paid feature, so get_history always raises.
"""

from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx

from app.providers.base import ProviderError
from app.schemas.company import CompanyProfile, NewsItem
from app.schemas.market import Bar, Quote, SymbolInfo

BASE_URL = "https://finnhub.io/api/v1"


class FinnhubProvider:
    name = "finnhub"

    def __init__(self, api_key: str, client: httpx.Client | None = None) -> None:
        self._client = client or httpx.Client(base_url=BASE_URL, timeout=5.0)
        self._headers = {"X-Finnhub-Token": api_key}

    def _get(self, path: str, params: dict[str, str]) -> Any:
        try:
            response = self._client.get(path, params=params, headers=self._headers)
        except httpx.HTTPError as exc:
            raise ProviderError(f"finnhub request failed: {exc}") from exc
        if response.status_code == 429:
            raise ProviderError("finnhub rate limit reached")
        if response.status_code != 200:
            raise ProviderError(f"finnhub returned HTTP {response.status_code}")
        return response.json()

    def get_quote(self, symbol: str) -> Quote:
        data = self._get("/quote", {"symbol": symbol})
        price = data.get("c") or 0
        if not price:
            raise ProviderError(f"finnhub returned no price for {symbol}")

        timestamp = data.get("t")
        traded_at = datetime.fromtimestamp(timestamp, UTC) if timestamp else None
        return Quote(
            symbol=symbol,
            price=price,
            change=data.get("d") or 0.0,
            change_percent=data.get("dp") or 0.0,
            previous_close=data.get("pc"),
            open=data.get("o"),
            day_high=data.get("h"),
            day_low=data.get("l"),
            as_of=traded_at or datetime.now(UTC),
            traded_at=traded_at,
            source=self.name,
        )

    def get_history(
        self,
        symbol: str,
        interval: str,
        *,
        period: str | None = None,
        start: datetime | None = None,
    ) -> list[Bar]:
        raise ProviderError("finnhub candles require a paid plan")

    def get_profile(self, info: SymbolInfo) -> CompanyProfile:
        data = self._get("/stock/profile2", {"symbol": info.symbol})
        if not data or not data.get("name"):
            raise ProviderError(f"finnhub has no profile for {info.symbol}")
        return CompanyProfile(
            symbol=info.symbol,
            name=data["name"],
            type=info.type,
            industry=data.get("finnhubIndustry") or None,
            website=data.get("weburl") or None,
            headquarters=data.get("country") or None,
            source=self.name,
        )

    def get_news(self, symbol: str | None, limit: int) -> list[NewsItem]:
        if symbol:
            today = date.today()
            data = self._get(
                "/company-news",
                {
                    "symbol": symbol,
                    "from": (today - timedelta(days=7)).isoformat(),
                    "to": today.isoformat(),
                },
            )
        else:
            data = self._get("/news", {"category": "general"})
        items = []
        for raw in data or []:
            try:
                items.append(
                    NewsItem(
                        id=str(raw["id"]),
                        headline=str(raw["headline"]).strip(),
                        source=raw.get("source") or "Finnhub",
                        url=raw["url"],
                        published_at=datetime.fromtimestamp(int(raw["datetime"]), UTC),
                        summary=raw.get("summary") or None,
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue
        if not items:
            raise ProviderError("finnhub returned no news")
        return sorted(items, key=lambda i: i.published_at, reverse=True)[:limit]
