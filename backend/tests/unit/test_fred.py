from datetime import date

import httpx
import pytest
import respx

from app.providers.base import ProviderError
from app.providers.fred_provider import API_URL, CSV_URL, FredApiProvider, FredCsvProvider


@respx.mock
def test_csv_provider_parses_and_skips_missing_values() -> None:
    route = respx.get(CSV_URL).mock(
        return_value=httpx.Response(
            200, text="observation_date,DGS10\n2026-06-01,4.46\n2026-06-02,.\n2026-06-03,4.50\n\n"
        )
    )
    points = FredCsvProvider().get_series("DGS10", date(2026, 6, 1))
    assert [(p.date.isoformat(), p.value) for p in points] == [
        ("2026-06-01", 4.46),
        ("2026-06-03", 4.5),
    ]
    assert route.calls.last.request.url.params["cosd"] == "2026-06-01"


@respx.mock
@pytest.mark.parametrize(
    ("response", "message"),
    [
        (httpx.Response(500), "HTTP 500"),
        (httpx.Response(200, text=""), "no header"),
        (httpx.Response(200, text="observation_date,X\n2026-01-01,.\n"), "no observations"),
    ],
)
def test_csv_provider_errors(response: httpx.Response, message: str) -> None:
    respx.get(CSV_URL).mock(return_value=response)
    with pytest.raises(ProviderError, match=message):
        FredCsvProvider().get_series("X", date(2026, 1, 1))


@respx.mock
def test_api_provider_parses_json() -> None:
    respx.get(API_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "observations": [
                    {"date": "2026-05-01", "value": "4.33"},
                    {"date": "x", "value": "."},
                ]
            },
        )
    )
    points = FredApiProvider("key").get_series("FEDFUNDS", date(2026, 1, 1))
    assert [p.value for p in points] == [4.33]


@respx.mock
def test_api_provider_network_error_hides_the_url() -> None:
    respx.get(API_URL).mock(side_effect=httpx.ConnectError("boom with ?api_key=secret"))
    with pytest.raises(ProviderError) as info:
        FredApiProvider("secret").get_series("FEDFUNDS", date(2026, 1, 1))
    assert "secret" not in str(info.value)


@respx.mock
def test_api_provider_empty() -> None:
    respx.get(API_URL).mock(return_value=httpx.Response(200, json={"observations": []}))
    with pytest.raises(ProviderError):
        FredApiProvider("k").get_series("FEDFUNDS", date(2026, 1, 1))
