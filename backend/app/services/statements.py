"""Which line items each financial statement shows, and where to find them.

Both providers map onto the same rows, so the UI never cares where data came
from. Each row lists:
- `edgar`: US-GAAP XBRL concepts to try in order (companies switch tags over
  time, e.g. Revenues -> RevenueFromContractWithCustomerExcludingAssessedTax)
- `yahoo`: yfinance row names to try in order
- `outflow`: EDGAR reports payments as positive numbers; cash leaving the
  company is shown as negative, the way cash flow statements print it
"""

from dataclasses import dataclass
from datetime import date
from typing import Literal

from app.schemas.company import StatementKind, StatementPeriod, StatementRow


@dataclass(frozen=True)
class RowDef:
    key: str
    label: str
    edgar: tuple[str, ...] = ()
    yahoo: tuple[str, ...] = ()
    per_share: bool = False
    outflow: bool = False
    # How to combine several `edgar` concepts reported for the same period:
    # "first" keeps the first concept's value; "max" keeps the largest (used for
    # revenue, where contract revenue can be only part of consolidated revenue).
    edgar_combine: Literal["first", "max"] = "first"
    # Concepts used only for periods with no `edgar` value at all.
    edgar_fallback: tuple[str, ...] = ()
    # Components added together for periods still missing, e.g. operating cash
    # from continuing plus discontinued operations.
    edgar_sum: tuple[str, ...] = ()


ROWS: dict[StatementKind, list[RowDef]] = {
    "income": [
        RowDef(
            "revenue",
            "Revenue",
            edgar=(
                "Revenues",
                "RevenueFromContractWithCustomerExcludingAssessedTax",
                "SalesRevenueNet",
            ),
            edgar_combine="max",
            # Banks report "net revenue" (after interest expense) as their top line.
            edgar_fallback=("RevenuesNetOfInterestExpense",),
            yahoo=("Total Revenue", "Operating Revenue"),
        ),
        RowDef(
            "cost_of_revenue",
            "Cost of revenue",
            edgar=("CostOfGoodsAndServicesSold", "CostOfRevenue"),
            yahoo=("Cost Of Revenue", "Reconciled Cost Of Revenue"),
        ),
        RowDef("gross_profit", "Gross profit", edgar=("GrossProfit",), yahoo=("Gross Profit",)),
        RowDef(
            "operating_expenses",
            "Operating expenses",
            edgar=("OperatingExpenses",),
            yahoo=("Operating Expense",),
        ),
        RowDef(
            "operating_income",
            "Operating income",
            edgar=("OperatingIncomeLoss",),
            yahoo=("Operating Income",),
        ),
        RowDef(
            "net_income",
            "Net income",
            edgar=("NetIncomeLoss",),
            yahoo=("Net Income", "Net Income Common Stockholders"),
        ),
        RowDef(
            "eps_diluted",
            "EPS (diluted)",
            edgar=("EarningsPerShareDiluted",),
            yahoo=("Diluted EPS",),
            per_share=True,
        ),
    ],
    "balance": [
        RowDef(
            "cash",
            "Cash and equivalents",
            edgar=("CashAndCashEquivalentsAtCarryingValue",),
            yahoo=("Cash And Cash Equivalents",),
        ),
        RowDef("total_assets", "Total assets", edgar=("Assets",), yahoo=("Total Assets",)),
        RowDef(
            "total_liabilities",
            "Total liabilities",
            edgar=("Liabilities",),
            yahoo=("Total Liabilities Net Minority Interest",),
        ),
        RowDef(
            "long_term_debt",
            "Long-term debt",
            edgar=("LongTermDebtNoncurrent", "LongTermDebt"),
            yahoo=("Long Term Debt",),
        ),
        RowDef(
            "shareholders_equity",
            "Shareholders’ equity",
            edgar=(
                "StockholdersEquity",
                "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
            ),
            yahoo=("Stockholders Equity",),
        ),
    ],
    "cashflow": [
        RowDef(
            "operating_cash_flow",
            "Operating cash flow",
            edgar=("NetCashProvidedByUsedInOperatingActivities",),
            edgar_sum=(
                "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
                "CashProvidedByUsedInOperatingActivitiesDiscontinuedOperations",
            ),
            yahoo=("Operating Cash Flow",),
        ),
        RowDef(
            "capex",
            "Capital expenditures",
            edgar=(
                "PaymentsToAcquirePropertyPlantAndEquipment",
                "PaymentsToAcquireProductiveAssets",
            ),
            yahoo=("Capital Expenditure",),
            outflow=True,
        ),
        RowDef("free_cash_flow", "Free cash flow", yahoo=("Free Cash Flow",)),
        RowDef(
            "dividends_paid",
            "Dividends paid",
            edgar=("PaymentsOfDividends", "PaymentsOfDividendsCommonStock"),
            yahoo=("Cash Dividends Paid",),
            outflow=True,
        ),
        RowDef(
            "buybacks",
            "Share buybacks",
            edgar=("PaymentsForRepurchaseOfCommonStock",),
            yahoo=("Repurchase Of Capital Stock",),
            outflow=True,
        ),
    ],
}

ANNUAL_PERIODS = 5
QUARTERLY_PERIODS = 8


def period_label(end: date) -> str:
    return end.strftime("%b %Y")


def make_periods(ends: list[date]) -> list[StatementPeriod]:
    return [StatementPeriod(end=e, label=period_label(e)) for e in ends]


def prune_empty[E](ends: list[E], rows: list[StatementRow]) -> tuple[list[E], list[StatementRow]]:
    """Drop periods and rows with no values at all, so the table shows only real data."""
    keep = [i for i in range(len(ends)) if any(r.values[i] is not None for r in rows)]
    kept_rows = [
        r.model_copy(update={"values": [r.values[i] for i in keep]})
        for r in rows
        if any(r.values[i] is not None for i in keep)
    ]
    return [ends[i] for i in keep], kept_rows


def fill_derived(rows: list[StatementRow]) -> list[StatementRow]:
    """Compute rows some filers omit: gross profit and free cash flow."""
    by_key = {r.key: r for r in rows}

    def derive(target: str, a: str, b: str, sign: int) -> None:
        row, left, right = by_key.get(target), by_key.get(a), by_key.get(b)
        if not (row and left and right):
            return
        row.values = [
            value
            if value is not None
            else (x + sign * y if x is not None and y is not None else None)
            for value, x, y in zip(row.values, left.values, right.values, strict=True)
        ]

    derive("gross_profit", "revenue", "cost_of_revenue", -1)
    derive("free_cash_flow", "operating_cash_flow", "capex", +1)  # capex is negative
    return rows
