"""SEC EDGAR XBRL "company facts" (official, free, no key).

SEC requires a User-Agent header that identifies you, such as
"TickerTerminal your-email@example.com". Set SEC_USER_AGENT in backend/.env.
Limit: 10 requests/second, which caching keeps us far below.

Company facts list every number a company has filed, each with a period:
- duration facts (income, cash flow) have `start` and `end`
- instant facts (balance sheet) only have `end`
10-Q cash flows are year-to-date (6 or 9 months), and Q4 is never filed on its
own, so quarterly values are derived by subtracting consecutive year-to-date
totals. See `quarterly_values`.
"""

import logging
from dataclasses import dataclass
from datetime import date
from typing import Any

import httpx

from app.providers.base import ProviderError
from app.schemas.company import (
    FinancialStatement,
    PeriodKind,
    StatementKind,
    StatementRow,
)
from app.schemas.market import SymbolInfo
from app.services.statements import (
    ANNUAL_PERIODS,
    QUARTERLY_PERIODS,
    ROWS,
    fill_derived,
    make_periods,
    prune_empty,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://data.sec.gov"
QUARTER_DAYS = range(80, 101)
YEAR_DAYS = range(350, 381)
# Concepts used to decide which fiscal periods exist.
ANCHORS = (
    "NetIncomeLoss",
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
)


@dataclass(frozen=True)
class Fact:
    start: date | None
    end: date
    value: float
    filed: date


def parse_facts(entries: list[dict[str, Any]]) -> list[Fact]:
    """Keep the latest filing for each (start, end) period."""
    latest: dict[tuple[date | None, date], Fact] = {}
    for e in entries:
        try:
            fact = Fact(
                start=date.fromisoformat(e["start"]) if e.get("start") else None,
                end=date.fromisoformat(e["end"]),
                value=float(e["val"]),
                filed=date.fromisoformat(e["filed"]),
            )
        except (KeyError, TypeError, ValueError):
            continue
        key = (fact.start, fact.end)
        if key not in latest or fact.filed >= latest[key].filed:
            latest[key] = fact
    return list(latest.values())


def _days(f: Fact) -> int:
    return (f.end - f.start).days if f.start else 0


def annual_values(facts: list[Fact]) -> dict[date, float]:
    return {f.end: f.value for f in facts if f.start and _days(f) in YEAR_DAYS}


def quarterly_values(facts: list[Fact], *, derive: bool = True) -> dict[date, float]:
    """Three-month values by period end.

    Direct 3-month facts are used as-is. With `derive`, facts that share a start
    date (Q1, then 6-month, 9-month and 12-month year-to-date totals) are
    differenced to fill in the missing quarters, including Q4.
    """
    out = {f.end: f.value for f in facts if f.start and _days(f) in QUARTER_DAYS}
    if not derive:
        return out

    by_start: dict[date, list[Fact]] = {}
    for f in facts:
        if f.start:
            by_start.setdefault(f.start, []).append(f)
    for start, group in by_start.items():
        prev_end, prev_value = start, 0.0
        first = True
        for f in sorted(group, key=lambda x: x.end):
            step = (f.end - prev_end).days + (1 if first else 0)
            if step in QUARTER_DAYS or (first and _days(f) in QUARTER_DAYS):
                out.setdefault(f.end, f.value - prev_value)
            prev_end, prev_value, first = f.end, f.value, False
    return out


def instant_values(facts: list[Fact]) -> dict[date, float]:
    return {f.end: f.value for f in facts if f.start is None}


def _concept_facts(company_facts: dict[str, Any], concept: str) -> list[Fact]:
    node = company_facts.get("facts", {}).get("us-gaap", {}).get(concept)
    if not node:
        return []
    units = node.get("units", {})
    entries = units.get("USD") or units.get("USD/shares") or []
    return parse_facts(entries)


def period_ends(company_facts: dict[str, Any], period: PeriodKind) -> list[date]:
    """Most recent fiscal period ends, newest first."""
    ends: set[date] = set()
    for concept in ANCHORS:
        facts = _concept_facts(company_facts, concept)
        values = annual_values(facts) if period == "annual" else quarterly_values(facts)
        ends.update(values)
        if ends:
            break
    limit = ANNUAL_PERIODS if period == "annual" else QUARTERLY_PERIODS
    return sorted(ends, reverse=True)[:limit]


def build_statement(
    company_facts: dict[str, Any], statement: StatementKind, period: PeriodKind
) -> tuple[list[date], list[StatementRow]]:
    ends = period_ends(company_facts, period)
    rows: list[StatementRow] = []
    for row in ROWS[statement]:
        merged: dict[date, float] = {}
        for concept in row.edgar:  # earlier concepts win; later ones fill gaps
            facts = _concept_facts(company_facts, concept)
            if statement == "balance":
                values = instant_values(facts)
            elif period == "annual":
                values = annual_values(facts)
            else:
                # EPS is not additive, so quarters cannot be derived by subtraction.
                values = quarterly_values(facts, derive=not row.per_share)
            for end, value in values.items():
                merged.setdefault(end, value)
        sign = -1 if row.outflow else 1
        rows.append(
            StatementRow(
                key=row.key,
                label=row.label,
                per_share=row.per_share,
                values=[sign * merged[e] if e in merged else None for e in ends],
            )
        )
    return prune_empty(ends, fill_derived(rows))


class SecEdgarProvider:
    name = "sec-edgar"

    def __init__(self, user_agent: str, client: httpx.Client | None = None) -> None:
        self._client = client or httpx.Client(base_url=BASE_URL, timeout=15.0)
        self._headers = {"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"}

    def company_facts(self, cik: str) -> dict[str, Any]:
        try:
            response = self._client.get(
                f"/api/xbrl/companyfacts/CIK{cik}.json", headers=self._headers
            )
        except httpx.HTTPError as exc:
            raise ProviderError(f"SEC request failed: {exc}") from exc
        if response.status_code == 404:
            raise ProviderError(f"SEC has no XBRL facts for CIK {cik}")
        if response.status_code != 200:
            raise ProviderError(f"SEC returned HTTP {response.status_code}")
        data: dict[str, Any] = response.json()
        return data

    def get_financials(
        self,
        info: SymbolInfo,
        statement: StatementKind,
        period: PeriodKind,
        *,
        company_facts: dict[str, Any] | None = None,
    ) -> FinancialStatement:
        if not info.cik:
            raise ProviderError(f"No SEC CIK for {info.symbol}")
        facts = company_facts if company_facts is not None else self.company_facts(info.cik)
        ends, rows = build_statement(facts, statement, period)
        if not ends:
            raise ProviderError(f"SEC facts for {info.symbol} have no usable periods")
        return FinancialStatement(
            symbol=info.symbol,
            statement=statement,
            period=period,
            periods=make_periods(ends),
            rows=rows,
            source=self.name,
        )
