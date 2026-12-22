from datetime import timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Notification
from app.schemas.alerts import AlertIn, AlertUpdate
from app.services.alerts import AlertService
from app.services.market_data import SymbolNotFound
from app.services.trading import NotFound, OrderRejected
from tests.fakes import MARKET_CLOSED, MARKET_OPEN
from tests.unit.test_trading import Env

D = Decimal


class Harness:
    def __init__(self) -> None:
        self.env = Env()  # FakeProvider quotes $100 with a +1.00% change by default
        self.db: Session = self.env.db
        self.service = AlertService(self.env.market, clock=self.env.clock)

    def add(self, condition: str, threshold: str, symbol: str = "AAPL") -> int:
        body = AlertIn(symbol=symbol, condition=condition, threshold=D(threshold))  # type: ignore[arg-type]
        return self.service.create(self.db, body).id


@pytest.fixture
def h() -> Harness:
    return Harness()


@pytest.mark.parametrize(
    ("condition", "threshold", "fires"),
    [
        ("price_above", "99", True),
        ("price_above", "100", True),  # at the threshold counts
        ("price_above", "101", False),
        ("price_below", "101", True),
        ("price_below", "99", False),
        ("day_move", "0.5", True),  # moved 1%
        ("day_move", "2", False),
    ],
)
def test_conditions(h: Harness, condition: str, threshold: str, fires: bool) -> None:
    h.add(condition, threshold)
    assert h.service.check(h.db) == (1 if fires else 0)


def test_day_move_fires_on_drops_too(h: Harness) -> None:
    original = h.env.provider.get_quote

    def falling(symbol: str):  # type: ignore[no-untyped-def]
        return original(symbol).model_copy(
            update={"price": 96.8, "previous_close": 100.0, "change_percent": -3.2}
        )

    h.env.provider.get_quote = falling  # type: ignore[method-assign]
    h.add("day_move", "3")
    assert h.service.check(h.db) == 1
    note = h.db.scalar(select(Notification))
    assert note is not None and note.title == "AAPL is down 3.20% today"


def test_an_alert_fires_once_and_can_be_rearmed(h: Harness) -> None:
    alert_id = h.add("price_above", "95")
    assert h.service.check(h.db) == 1
    assert h.service.check(h.db) == 0  # switched off after firing
    fired = h.service.list(h.db)[0]
    assert (fired.active, fired.trigger_value) == (False, D("100.0000"))
    assert fired.triggered_at == MARKET_OPEN

    rearmed = h.service.update(h.db, alert_id, AlertUpdate(active=True))
    assert (rearmed.active, rearmed.triggered_at) == (True, None)
    assert h.service.check(h.db) == 1


def test_notifications_describe_the_trigger(h: Harness) -> None:
    h.add("price_above", "95")
    h.service.check(h.db)
    result = h.service.notifications(h.db)
    assert result.unread == 1
    note = result.items[0]
    assert note.title == "AAPL is above $95.00"
    assert note.message == "AAPL traded at $100.00, at or above your $95.00 alert."


def test_no_alerts_outside_regular_hours(h: Harness) -> None:
    h.add("price_above", "95")
    h.env.clock.now = MARKET_CLOSED
    assert h.service.check(h.db) == 0


def test_alerts_need_a_quote_from_todays_session(h: Harness) -> None:
    # Like order fills: yesterday's close must not fire an alert at the open.
    h.add("price_above", "95")
    h.env.provider.as_of = MARKET_OPEN - timedelta(days=3)
    assert h.service.check(h.db) == 0
    h.env.provider.as_of = MARKET_OPEN
    h.env.provider.trade_time_known = False
    assert h.service.check(h.db) == 0


def test_mark_read_and_mark_all_read(h: Harness) -> None:
    h.add("price_above", "95")
    h.add("price_below", "105", symbol="MSFT")
    h.service.check(h.db)
    first = h.service.notifications(h.db).items[0]
    assert h.service.mark_read(h.db, first.id).read_at == MARKET_OPEN
    assert h.service.notifications(h.db).unread == 1
    assert h.service.mark_all_read(h.db) == 1
    assert h.service.notifications(h.db).unread == 0
    with pytest.raises(NotFound):
        h.service.mark_read(h.db, 999)


def test_deleting_an_alert_keeps_its_notifications(h: Harness) -> None:
    alert_id = h.add("price_above", "95")
    h.service.check(h.db)
    h.service.delete(h.db, alert_id)
    note = h.db.scalar(select(Notification))
    assert note is not None and note.alert_id is None
    with pytest.raises(NotFound):
        h.service.delete(h.db, alert_id)


def test_update_threshold_and_switch_off(h: Harness) -> None:
    alert_id = h.add("price_above", "150")
    assert h.service.update(h.db, alert_id, AlertUpdate(threshold=D("99"))).threshold == D("99")
    assert h.service.update(h.db, alert_id, AlertUpdate(active=False)).active is False
    assert h.service.check(h.db) == 0
    move = h.add("day_move", "5")
    with pytest.raises(OrderRejected, match="percent"):
        h.service.update(h.db, move, AlertUpdate(threshold=D("150")))


def test_create_validation(h: Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(SymbolNotFound):
        h.add("price_above", "10", symbol="ZZZZ")
    with pytest.raises(ValidationError):
        AlertIn(symbol="AAPL", condition="day_move", threshold=D("150"))
    with pytest.raises(ValidationError):
        AlertIn(symbol="AAPL", condition="price_above", threshold=D("0"))
    monkeypatch.setattr("app.services.alerts.MAX_ACTIVE", 1)
    h.add("price_above", "10")
    with pytest.raises(OrderRejected, match="at most 1"):
        h.add("price_above", "20")


def test_symbols_are_normalized_and_listed_active_first(h: Harness) -> None:
    h.add("price_above", "95", symbol="brk-b")
    h.service.check(h.db)
    h.add("price_above", "500")
    listed = h.service.list(h.db)
    assert [(a.symbol, a.active) for a in listed] == [("AAPL", True), ("BRK.B", False)]


def test_check_with_nothing_to_do(h: Harness) -> None:
    assert h.service.check(h.db) == 0


# ---------------------------------------------------------------- review of PR #11
@pytest.mark.parametrize(("close", "price"), [(202.01, 204.03), (204.03, 202.01)])
def test_moves_just_below_the_threshold_do_not_fire(h: Harness, close: float, price: float) -> None:
    # Regression: 0.99995% was rounded to 1.0000% before comparing with a 1% alert.
    original = h.env.provider.get_quote

    def almost(symbol: str):  # type: ignore[no-untyped-def]
        move = (price - close) / close * 100
        return original(symbol).model_copy(
            update={"price": price, "previous_close": close, "change_percent": move}
        )

    h.env.provider.get_quote = almost  # type: ignore[method-assign]
    h.add("day_move", "1")
    assert h.service.check(h.db) == 0


def test_rearming_respects_the_active_limit(h: Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    # Regression: re-arming could push the number of active alerts past the cap.
    monkeypatch.setattr("app.services.alerts.MAX_ACTIVE", 1)
    paused = h.add("price_above", "500")
    h.service.update(h.db, paused, AlertUpdate(active=False))
    h.add("price_above", "600")
    with pytest.raises(OrderRejected, match="at most 1 active"):
        h.service.update(h.db, paused, AlertUpdate(active=True))


def test_an_alert_paused_during_a_check_does_not_fire(
    h: Harness, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Regression: the checker fired an alert the user paused while quotes were loading.
    from sqlalchemy.orm import sessionmaker

    alert_id = h.add("price_above", "95")
    web = sessionmaker(bind=h.db.get_bind(), expire_on_commit=False)()  # the web app's session
    original = h.env.market.quotes

    def pause_while_fetching(symbols: list[str]):  # type: ignore[no-untyped-def]
        quotes = original(symbols)
        h.service.update(web, alert_id, AlertUpdate(active=False))
        return quotes

    monkeypatch.setattr(h.env.market, "quotes", pause_while_fetching)
    assert h.service.check(h.db) == 0
    assert h.db.scalars(select(Notification)).all() == []


def test_an_alert_edited_during_a_check_does_not_fire_on_its_old_threshold(
    h: Harness, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sqlalchemy.orm import sessionmaker

    alert_id = h.add("price_above", "95")
    web = sessionmaker(bind=h.db.get_bind(), expire_on_commit=False)()
    original = h.env.market.quotes

    def raise_threshold(symbols: list[str]):  # type: ignore[no-untyped-def]
        quotes = original(symbols)
        h.service.update(web, alert_id, AlertUpdate(threshold=D("150")))
        return quotes

    monkeypatch.setattr(h.env.market, "quotes", raise_threshold)
    assert h.service.check(h.db) == 0


# ---------------------------------------------------------------- review of PR #12
@pytest.mark.parametrize(("close", "price"), [(62.00, 62.62), (62.00, 61.38)])
def test_an_exact_threshold_move_fires(h: Harness, close: float, price: float) -> None:
    # Regression: the float percentage for $62.00 -> $62.62 is 0.9999999999999959%.
    original = h.env.provider.get_quote

    def exact(symbol: str):  # type: ignore[no-untyped-def]
        return original(symbol).model_copy(
            update={
                "price": price,
                "previous_close": close,
                "change_percent": (price - close) / close * 100,
            }
        )

    h.env.provider.get_quote = exact  # type: ignore[method-assign]
    h.add("day_move", "1")
    assert h.service.check(h.db) == 1
    assert h.service.list(h.db)[0].trigger_value in (D("1.0000"), D("-1.0000"))


def test_day_move_falls_back_to_the_provider_percentage(h: Harness) -> None:
    original = h.env.provider.get_quote

    def no_close(symbol: str):  # type: ignore[no-untyped-def]
        return original(symbol).model_copy(update={"previous_close": None, "change_percent": 2.5})

    h.env.provider.get_quote = no_close  # type: ignore[method-assign]
    h.add("day_move", "2")
    assert h.service.check(h.db) == 1
