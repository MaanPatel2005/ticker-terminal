from app.api.deps import DATA_DIR
from app.services.symbols import SymbolDirectory
from tests.fakes import directory


def test_exact_ticker_ranks_first() -> None:
    results = directory().search("a")
    assert results[0].symbol == "A"
    assert [r.symbol for r in results[:3]] == ["A", "AAPL", "AMZN"]


def test_search_by_company_name() -> None:
    assert [r.symbol for r in directory().search("micro")] == ["MSFT"]


def test_search_is_case_insensitive_and_handles_share_class_dash() -> None:
    assert directory().search("brk-b")[0].symbol == "BRK.B"
    assert directory().get("brk-b") is not None


def test_empty_query_returns_nothing() -> None:
    assert directory().search("   ") == []


def test_limit() -> None:
    assert len(directory().search("a", limit=2)) == 2


def test_real_symbol_file_loads() -> None:
    real = SymbolDirectory.from_csv(DATA_DIR / "symbols.csv")
    assert len(real) > 500
    assert real.get("AAPL") is not None
    assert real.get("SPY") is not None
    assert real.get("ONEQ") is not None  # the Nasdaq Composite card links here
    assert real.search("apple")[0].symbol == "AAPL"
