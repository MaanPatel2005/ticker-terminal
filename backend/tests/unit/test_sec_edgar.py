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
    merge_company_facts,
    parse_facts,
    quarterly_values,
)
from tests.fakes import SYMBOLS


def fact(
    start: str | None, end: str, val: float, filed: str = "2026-01-30", form: str = "10-Q"
) -> dict[str, Any]:
    entry: dict[str, Any] = {"end": end, "val": val, "filed": filed, "form": form}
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
    fact(FY_START, "2025-09-30", 460, filed="2025-11-01", form="10-K"),
]


def k(start: str, end: str, val: float) -> dict[str, Any]:
    """A fact from an annual report."""
    return fact(start, end, val, filed="2025-11-01", form="10-K")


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
                k("2023-10-01", "2024-09-30", 40),
                k(FY_START, "2025-09-30", 50),
            ],
            # Older years tagged "Revenues", newer years the ASC 606 concept.
            "Revenues": [k("2023-10-01", "2024-09-30", 400)],
            "RevenueFromContractWithCustomerExcludingAssessedTax": [k(FY_START, "2025-09-30", 460)],
            "CostOfGoodsAndServicesSold": [
                k("2023-10-01", "2024-09-30", 250),
                k(FY_START, "2025-09-30", 260),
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
            "NetIncomeLoss": [k(FY_START, "2025-09-30", 50)],
            "NetCashProvidedByUsedInOperatingActivities": [k(FY_START, "2025-09-30", 120)],
            "PaymentsToAcquirePropertyPlantAndEquipment": [k(FY_START, "2025-09-30", 30)],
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


# ------------------------------------------------ regressions from code review
def test_trailing_twelve_month_facts_in_10qs_are_not_fiscal_years() -> None:
    # Amazon-style: a 10-Q reports Oct 2025 - Sep 2026 (a full year, but not a fiscal year).
    facts = company(
        {
            "NetIncomeLoss": [
                k("2025-01-01", "2025-12-31", 100),
                fact("2025-10-01", "2026-09-30", 135, filed="2026-10-30", form="10-Q"),
            ],
            "Assets": [fact(None, "2025-12-31", 900, form="10-K"), fact(None, "2026-09-30", 950)],
        }
    )
    ends, _ = build_statement(facts, "income", "annual")
    assert ends == [date(2025, 12, 31)]
    balance_ends, rows = build_statement(facts, "balance", "annual")
    assert balance_ends == [date(2025, 12, 31)]  # no interim balance sheet in annual view
    assert rows[0].values == [900]


def test_period_calendar_combines_all_anchor_concepts() -> None:
    # Ford-style: the net income tag stopped in 2024; revenue continues into 2025.
    facts = company(
        {
            "NetIncomeLoss": [k("2024-01-01", "2024-12-31", 5)],
            "Revenues": [k("2024-01-01", "2024-12-31", 170), k("2025-01-01", "2025-12-31", 180)],
        }
    )
    ends, rows = build_statement(facts, "income", "annual")
    assert ends == [date(2025, 12, 31), date(2024, 12, 31)]
    assert {r.key: r.values for r in rows}["revenue"] == [180, 170]


def test_revenue_uses_the_larger_consolidated_figure() -> None:
    # Berkshire-style: contract revenue is only part of consolidated revenue.
    facts = company(
        {
            "Revenues": [k("2025-01-01", "2025-12-31", 105.6)],
            "RevenueFromContractWithCustomerExcludingAssessedTax": [
                k("2025-01-01", "2025-12-31", 74.3)
            ],
        }
    )
    _, rows = build_statement(facts, "income", "annual")
    assert rows[0].values == [105.6]


def test_bank_net_revenue_is_a_fallback_for_quarters() -> None:
    # JPMorgan-style: quarterly filings only tag revenue net of interest expense.
    facts = company(
        {
            "NetIncomeLoss": [fact("2026-07-01", "2026-09-30", 14)],
            "RevenuesNetOfInterestExpense": [fact("2026-07-01", "2026-09-30", 50.2)],
        }
    )
    _, rows = build_statement(facts, "income", "quarterly")
    assert {r.key: r.values for r in rows}["revenue"] == [50.2]


def test_cash_flow_alternate_tags() -> None:
    # NVIDIA-style capex tag; Dollar Tree-style operating cash split into
    # continuing and discontinued operations.
    facts = company(
        {
            "NetIncomeLoss": [k("2025-02-01", "2026-01-31", 10)],
            "PaymentsToAcquireProductiveAssets": [k("2025-02-01", "2026-01-31", 8)],
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations": [
                k("2025-02-01", "2026-01-31", 30)
            ],
            "CashProvidedByUsedInOperatingActivitiesDiscontinuedOperations": [
                k("2025-02-01", "2026-01-31", -2)
            ],
        }
    )
    _, rows = build_statement(facts, "cashflow", "annual")
    by_key = {r.key: r.values for r in rows}
    assert by_key["capex"] == [-8]
    assert by_key["operating_cash_flow"] == [28]
    assert by_key["free_cash_flow"] == [20]


def test_merge_company_facts_prefers_the_current_filer() -> None:
    current = company({"NetIncomeLoss": [k("2025-01-01", "2025-12-31", 99)]})
    old = company(
        {
            "NetIncomeLoss": [
                k("2025-01-01", "2025-12-31", 1),  # overlaps: current filer wins
                k("2024-01-01", "2024-12-31", 80),
            ],
            "Assets": [fact(None, "2024-12-31", 500)],
        }
    )
    merged = merge_company_facts(current, old)
    values = sorted(e["val"] for e in merged["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"])
    assert values == [80, 99]
    assert merged["facts"]["us-gaap"]["Assets"]["units"]["USD"][0]["val"] == 500


@respx.mock
def test_provider_merges_predecessor_filings_and_caches_downloads() -> None:
    from app.schemas.market import SymbolInfo

    xom = SymbolInfo(
        symbol="XOM", name="ExxonMobil", type="stock", category="Energy", cik="0002115436"
    )
    new = respx.get(f"{BASE_URL}/api/xbrl/companyfacts/CIK0002115436.json").mock(
        return_value=httpx.Response(
            200, json=company({"NetIncomeLoss": [k("2025-07-01", "2026-06-30", 9)]})
        )
    )
    old = respx.get(f"{BASE_URL}/api/xbrl/companyfacts/CIK0000034088.json").mock(
        return_value=httpx.Response(
            200, json=company({"NetIncomeLoss": [k("2024-07-01", "2025-06-30", 7)]})
        )
    )
    provider = SecEdgarProvider("ua")
    annual = provider.get_financials(xom, "income", "annual")
    provider.get_financials(xom, "income", "annual")  # e.g. another view of the same company

    assert [p.label for p in annual.periods] == ["Jun 2026", "Jun 2025"]
    assert new.call_count == 1 and old.call_count == 1  # one download each, then cached


@respx.mock
def test_provider_survives_a_missing_predecessor() -> None:
    from app.schemas.market import SymbolInfo

    xom = SymbolInfo(
        symbol="XOM", name="ExxonMobil", type="stock", category="Energy", cik="0002115436"
    )
    respx.get(f"{BASE_URL}/api/xbrl/companyfacts/CIK0002115436.json").mock(
        return_value=httpx.Response(
            200, json=company({"NetIncomeLoss": [k("2025-07-01", "2026-06-30", 9)]})
        )
    )
    respx.get(f"{BASE_URL}/api/xbrl/companyfacts/CIK0000034088.json").mock(
        return_value=httpx.Response(500)
    )
    assert SecEdgarProvider("ua").get_financials(xom, "income", "annual").periods
