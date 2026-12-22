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

from app.core.cache import TTLCache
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
    RowDef,
    fill_derived,
    make_periods,
    prune_empty,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://data.sec.gov"
QUARTER_DAYS = range(80, 101)
YEAR_DAYS = range(350, 381)
# Concepts used to decide which fiscal periods exist. All of them are combined,
# because companies switch tags over time (an old tag can stop years ago).
ANCHORS = (
    "NetIncomeLoss",
    "ProfitLoss",
    "Revenues",
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "RevenuesNetOfInterestExpense",
    "SalesRevenueNet",
)


# Annual reports. 10-Qs also contain year-long "trailing twelve months" facts,
# which are not fiscal years, so annual columns only come from these forms.
ANNUAL_FORMS = ("10-K", "20-F", "40-F")

# Companies that re-registered with the SEC under a new CIK. Earlier periods
# live under the predecessor, so both are read and merged (current filer wins).
PREDECESSOR_CIKS: dict[str, tuple[str, ...]] = {
    # ExxonMobil's new holding company; the operating company Exxon Mobil Corp
    # filed everything before the reorganization.
    "0002115436": ("0000034088",),
}


@dataclass(frozen=True)
class Fact:
    start: date | None
    end: date
    value: float
    filed: date
    form: str = ""


def parse_facts(
    entries: list[dict[str, Any]], *, forms: tuple[str, ...] | None = None
) -> list[Fact]:
    """Keep the latest filing for each (start, end) period, optionally from some forms only."""
    latest: dict[tuple[date | None, date], Fact] = {}
    for e in entries:
        form = str(e.get("form") or "")
        if forms is not None and not form.startswith(forms):
            continue
        try:
            fact = Fact(
                start=date.fromisoformat(e["start"]) if e.get("start") else None,
                end=date.fromisoformat(e["end"]),
                value=float(e["val"]),
                filed=date.fromisoformat(e["filed"]),
                form=form,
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


def _concept_entries(company_facts: dict[str, Any], concept: str) -> list[dict[str, Any]]:
    node = company_facts.get("facts", {}).get("us-gaap", {}).get(concept)
    if not node:
        return []
    units = node.get("units", {})
    entries: list[dict[str, Any]] = units.get("USD") or units.get("USD/shares") or []
    return entries


def concept_values(
    company_facts: dict[str, Any],
    concept: str,
    statement: StatementKind,
    period: PeriodKind,
    *,
    per_share: bool = False,
) -> dict[date, float]:
    """One concept's values by period end, for the given statement and period type."""
    entries = _concept_entries(company_facts, concept)
    if statement == "balance":
        return instant_values(parse_facts(entries))
    if period == "annual":
        return annual_values(parse_facts(entries, forms=ANNUAL_FORMS))
    # EPS is not additive, so quarters cannot be derived by subtraction.
    return quarterly_values(parse_facts(entries), derive=not per_share)


def period_ends(company_facts: dict[str, Any], period: PeriodKind) -> list[date]:
    """Most recent fiscal period ends across every anchor concept, newest first."""
    ends: set[date] = set()
    for concept in ANCHORS:
        ends.update(concept_values(company_facts, concept, "income", period))
    limit = ANNUAL_PERIODS if period == "annual" else QUARTERLY_PERIODS
    return sorted(ends, reverse=True)[:limit]


def row_values(
    company_facts: dict[str, Any], row: RowDef, statement: StatementKind, period: PeriodKind
) -> dict[date, float]:
    def values(concept: str) -> dict[date, float]:
        return concept_values(company_facts, concept, statement, period, per_share=row.per_share)

    merged: dict[date, float] = {}
    for concept in row.edgar:
        for end, value in values(concept).items():
            if end not in merged:
                merged[end] = value
            elif row.edgar_combine == "max":
                merged[end] = max(merged[end], value)
    for concept in row.edgar_fallback:
        for end, value in values(concept).items():
            merged.setdefault(end, value)
    if row.edgar_sum:
        parts = [values(c) for c in row.edgar_sum]
        for end in parts[0]:
            merged.setdefault(end, sum(p[end] for p in parts if end in p))
    return merged


def merge_company_facts(current: dict[str, Any], predecessor: dict[str, Any]) -> dict[str, Any]:
    """Add the predecessor's facts for periods the current filer has not reported."""
    merged: dict[str, Any] = {"facts": {"us-gaap": {}}}
    gaap_now = current.get("facts", {}).get("us-gaap", {})
    gaap_old = predecessor.get("facts", {}).get("us-gaap", {})
    for concept in set(gaap_now) | set(gaap_old):
        units_now = gaap_now.get(concept, {}).get("units", {})
        units_old = gaap_old.get(concept, {}).get("units", {})
        units: dict[str, list[dict[str, Any]]] = {}
        for unit in set(units_now) | set(units_old):
            entries_now = list(units_now.get(unit, []))
            seen = {(e.get("start"), e.get("end")) for e in entries_now}
            older = [
                e for e in units_old.get(unit, []) if (e.get("start"), e.get("end")) not in seen
            ]
            units[unit] = entries_now + older
        merged["facts"]["us-gaap"][concept] = {"units": units}
    return merged


def build_statement(
    company_facts: dict[str, Any], statement: StatementKind, period: PeriodKind
) -> tuple[list[date], list[StatementRow]]:
    ends = period_ends(company_facts, period)
    rows: list[StatementRow] = []
    for row in ROWS[statement]:
        merged = row_values(company_facts, row, statement, period)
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
        # Company facts are several MB. Six statement views share one download per day.
        self._facts_cache = TTLCache(max_entries=32)

    def company_facts(self, cik: str) -> dict[str, Any]:
        """Facts for a CIK, merged with any predecessor registrant's facts."""
        facts, _ = self._facts_cache.get_or_fetch(
            ("facts", cik), 24 * 3600, lambda: self._with_predecessors(cik)
        )
        result: dict[str, Any] = facts
        return result

    def _with_predecessors(self, cik: str) -> dict[str, Any]:
        facts = self._download(cik)
        for old_cik in PREDECESSOR_CIKS.get(cik, ()):
            try:
                facts = merge_company_facts(facts, self._download(old_cik))
            except ProviderError:
                logger.warning("Could not load predecessor CIK %s for %s", old_cik, cik)
        return facts

    def _download(self, cik: str) -> dict[str, Any]:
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
