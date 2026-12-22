"""Search, quote, and price history endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from app.api.deps import get_market_data_service, get_symbol_directory
from app.schemas.market import History, Quote, SymbolInfo
from app.services import indicators
from app.services.market_data import MarketDataService
from app.services.ranges import RANGES
from app.services.symbols import SymbolDirectory

router = APIRouter(tags=["market data"])

SymbolPath = Annotated[str, Path(pattern=r"^[A-Za-z]{1,5}([.\-][A-Za-z]{1,2})?$")]
Service = Annotated[MarketDataService, Depends(get_market_data_service)]
MAX_BATCH = 25


@router.get("/search")
def search(
    directory: Annotated[SymbolDirectory, Depends(get_symbol_directory)],
    q: Annotated[str, Query(max_length=50)] = "",
    limit: Annotated[int, Query(ge=1, le=25)] = 8,
) -> list[SymbolInfo]:
    return directory.search(q, limit)


@router.get("/quotes/{symbol}")
def get_quote(symbol: SymbolPath, service: Service) -> Quote:
    return service.quote(symbol)


@router.get("/quotes")
def get_quotes(
    service: Service,
    symbols: Annotated[str, Query(description="Comma-separated, e.g. AAPL,MSFT")],
) -> list[Quote]:
    requested = [s for s in (part.strip() for part in symbols.split(",")) if s]
    if len(requested) > MAX_BATCH:
        raise HTTPException(422, f"At most {MAX_BATCH} symbols per request")
    return service.quotes(requested)


@router.get("/history/{symbol}")
def get_history(
    symbol: SymbolPath,
    service: Service,
    range: Annotated[str, Query(description=f"One of {', '.join(RANGES)}")] = "1D",
    indicators_param: Annotated[
        str, Query(alias="indicators", description="Comma-separated, e.g. sma20,rsi")
    ] = "",
) -> History:
    range_ = range.upper()
    if range_ not in RANGES:
        raise HTTPException(422, f"range must be one of {', '.join(RANGES)}")
    names = [n for n in (p.strip().lower() for p in indicators_param.split(",")) if n]
    unknown = [n for n in names if n not in indicators.AVAILABLE]
    if unknown:
        raise HTTPException(422, f"Unknown indicators: {', '.join(unknown)}")
    return service.history(symbol, range_, names)
