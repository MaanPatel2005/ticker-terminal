from datetime import date
from typing import Any

import httpx
import pytest
import respx

from app.providers.base import ProviderError
from app.providers.sec_edgar_provider import (
    BASE_URL,
    SecEdgarProvider,
    build_statement,
    parse_facts,
    quarterly_values,
)
from tests.fakes import SYMBOLS


def fact(start: str | None, end: str, val: float, filed: str = "2026-01-30") -> dict[str, Any]:
    entry: dict[str, Any] = {"end": end, "val": val, "filed": filed, "form": "10-Q"}
    if start:
        entry["start"] = start
    return entry


def company(concepts: dict[str, list[dict[str, Any]]], unit: str = "USD") -> dict[str, Any]:
    return {"facts": {"us-gaap": {c: {"units": {unit: e}} for c, e in concepts.items()}}}


# A fiscal year Oct 1, 2024 - Sep 30, 2025, reported the way 10-Qs and the 10-K do:
# Q1 as 3 months, then 6- and 9-month year-to-date totals, then the full year.
FY_START = "2024-10-01"
YTD = [
    fact(FY_START, "2024-12-31", 100),
    fact(FY_START, "2025-03-31", 220),
    fact(FY_START, "2025-06-30", 330),
    fact(FY_START, "2025-09-30", 460, filed="2025-11-01"),
]


def test_parse_facts_keeps_latest_filing_per_period() -> None:
    facts = parse_facts(
        [
            fact(FY_START, "2025-09-30", 1, "2025-11-01"),
            fact(FY_START, "2025-09-30", 2, "2026-11-01"),
        ]
    )
    assert [f.value for f in facts] == [2]  # the restated value wins


def test_parse_facts_skips_malformed_entries() -> None:
    assert parse_facts([{"end": "not-a-date", "val": 1, "filed": "2025-01-01"}, {}]) == []


def test_quarters_are_derived_from_year_to_date_totals() -> None:
    values = quarterly_values(parse_facts(YTD))
    assert values == {
        date(2024, 12, 31): 100,
        date(2025, 3, 31): 120,  # 220 - 100
        date(2025, 6, 30): 110,  # 330 - 220
        date(2025, 9, 30): 130,  # Q4 = full year 460 - 9 months 330
    }


def test_direct_three_month_facts_win_over_derived() -> None:
    facts = parse_facts([*YTD, fact("2025-01-01", "2025-03-31", 125)])
    assert quarterly_values(facts)[date(2025, 3, 31)] == 125


def test_no_derivation_for_per_share_values() -> None:
    assert quarterly_values(parse_facts(YTD), derive=False) == {date(2024, 12, 31): 100}


def test_build_income_statement_merges_concepts_and_derives_gross_profit() -> None:
    facts = company(
        {
            "NetIncomeLoss": [
                fact("2023-10-01", "2024-09-30", 40),
                fact(FY_START, "2025-09-30", 50),
            ],
            # Older years tagged "Revenues", newer years the ASC 606 concept.
            "Revenues": [fact("2023-10-01", "2024-09-30", 400)],
            "RevenueFromContractWithCustomerExcludingAssessedTax": [
                fact(FY_START, "2025-09-30", 460)
            ],
            "CostOfGoodsAndServicesSold": [
                fact("2023-10-01", "2024-09-30", 250),
                fact(FY_START, "2025-09-30", 260),
            ],
        }
    )
    ends, rows = build_statement(facts, "income", "annual")
    by_key = {r.key: r.values for r in rows}

    assert ends == [date(2025, 9, 30), date(2024, 9, 30)]
    assert by_key["revenue"] == [460, 400]
    assert by_key["gross_profit"] == [200, 150]  # derived: revenue - cost
    assert "operating_income" not in by_key  # rows with no data are hidden


def test_build_cash_flow_shows_outflows_as_negative_and_derives_fcf() -> None:
    facts = company(
        {
            "NetIncomeLoss": [fact(FY_START, "2025-09-30", 50)],
            "NetCashProvidedByUsedInOperatingActivities": [fact(FY_START, "2025-09-30", 120)],
            "PaymentsToAcquirePropertyPlantAndEquipment": [fact(FY_START, "2025-09-30", 30)],
        }
    )
    _, rows = build_statement(facts, "cashflow", "annual")
    by_key = {r.key: r.values for r in rows}
    assert by_key["capex"] == [-30]
    assert by_key["free_cash_flow"] == [90]


def test_build_balance_sheet_uses_instant_values_at_period_ends() -> None:
    facts = company(
        {
            "NetIncomeLoss": YTD,
            "Assets": [fact(None, "2025-06-30", 900), fact(None, "2025-09-30", 1000)],
        }
    )
    ends, rows = build_statement(facts, "balance", "quarterly")
    assert ends[:2] == [date(2025, 9, 30), date(2025, 6, 30)]
    assert {r.key: r.values for r in rows}["total_assets"][:2] == [1000, 900]


@respx.mock
def test_provider_sends_user_agent_and_builds_statement() -> None:
    route = respx.get(f"{BASE_URL}/api/xbrl/companyfacts/CIK0000320193.json").mock(
        return_value=httpx.Response(200, json=company({"NetIncomeLoss": YTD}))
    )
    result = SecEdgarProvider("TickerTerminal test@example.com").get_financials(
        SYMBOLS[0], "income", "quarterly"
    )
    assert route.calls.last.request.headers["User-Agent"] == "TickerTerminal test@example.com"
    assert result.source == "sec-edgar"
    assert result.periods[0].label == "Sep 2025"
    assert {r.key: r.values for r in result.rows}["net_income"][0] == 130


@respx.mock
@pytest.mark.parametrize(("status", "message"), [(404, "no XBRL"), (403, "HTTP 403")])
def test_provider_http_errors(status: int, message: str) -> None:
    respx.get(f"{BASE_URL}/api/xbrl/companyfacts/CIK0000320193.json").mock(
        return_value=httpx.Response(status)
    )
    with pytest.raises(ProviderError, match=message):
        SecEdgarProvider("ua").get_financials(SYMBOLS[0], "income", "annual")


@respx.mock
def test_provider_network_error() -> None:
    respx.get(f"{BASE_URL}/api/xbrl/companyfacts/CIK0000320193.json").mock(
        side_effect=httpx.ConnectError("down")
    )
    with pytest.raises(ProviderError):
        SecEdgarProvider("ua").get_financials(SYMBOLS[0], "income", "annual")


def test_provider_needs_a_cik_and_usable_periods() -> None:
    etf = SYMBOLS[-1]
    with pytest.raises(ProviderError, match="No SEC CIK"):
        SecEdgarProvider("ua").get_financials(etf, "income", "annual")
    with pytest.raises(ProviderError, match="no usable periods"):
        SecEdgarProvider("ua").get_financials(
            SYMBOLS[0], "income", "annual", company_facts={"facts": {}}
        )
