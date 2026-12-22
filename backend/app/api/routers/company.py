"""Company profile, financial statements, and news endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_company_service, get_news_service
from app.api.routers.market import SymbolPath
from app.schemas.company import (
    CompanyProfile,
    FinancialStatement,
    NewsItem,
    PeriodKind,
    StatementKind,
)
from app.services.company import CompanyService
from app.services.news import NewsService

router = APIRouter(tags=["company"])
Companies = Annotated[CompanyService, Depends(get_company_service)]


@router.get("/company/{symbol}/profile")
def get_profile(symbol: SymbolPath, service: Companies) -> CompanyProfile:
    return service.profile(symbol)


@router.get("/company/{symbol}/financials")
def get_financials(
    symbol: SymbolPath,
    service: Companies,
    statement: StatementKind = "income",
    period: PeriodKind = "annual",
) -> FinancialStatement:
    return service.financials(symbol, statement, period)


@router.get("/news")
def get_news(
    service: Annotated[NewsService, Depends(get_news_service)],
    symbol: Annotated[str | None, Query(pattern=r"^[A-Za-z]{1,5}([.\-][A-Za-z]{1,2})?$")] = None,
    limit: Annotated[int, Query(ge=1, le=30)] = 20,
) -> list[NewsItem]:
    """News for one symbol, or general market news without a symbol."""
    return service.news(symbol, limit)
