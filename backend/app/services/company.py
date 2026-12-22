"""Company profiles and financial statements.

Profiles change rarely and statements only when a company files a 10-K or
10-Q, so both are cached for a day.
"""

from collections.abc import Sequence

from app.core.cache import Cache, TTLCache
from app.providers.base import FinancialsProvider, ProfileProvider, ProviderError
from app.schemas.company import CompanyProfile, FinancialStatement, PeriodKind, StatementKind
from app.schemas.market import SymbolInfo
from app.services.fallback import first_success
from app.services.market_data import SymbolNotFound
from app.services.symbols import SymbolDirectory

DAY = 24 * 3600


class NotApplicable(Exception):
    """The request does not apply to this security, e.g. financial statements for an ETF."""


class CompanyService:
    def __init__(
        self,
        profile_providers: Sequence[ProfileProvider],
        financials_providers: Sequence[FinancialsProvider],
        symbols: SymbolDirectory,
        cache: Cache | None = None,
    ) -> None:
        self._profiles = profile_providers
        self._financials = financials_providers
        self._symbols = symbols
        self._cache = cache or TTLCache()

    def _resolve(self, symbol: str) -> SymbolInfo:
        info = self._symbols.get(symbol)
        if info is None:
            raise SymbolNotFound(symbol)
        return info

    def profile(self, symbol: str) -> CompanyProfile:
        info = self._resolve(symbol)
        profile, stale = self._cache.get_or_fetch(
            ("profile", info.symbol),
            DAY,
            lambda: first_success(self._profiles, lambda p: p.get_profile(info)),
            fallback_on=(ProviderError,),
        )
        return profile.model_copy(update={"stale": stale})

    def financials(
        self, symbol: str, statement: StatementKind, period: PeriodKind
    ) -> FinancialStatement:
        info = self._resolve(symbol)
        if info.type == "etf":
            raise NotApplicable(f"{info.symbol} is an ETF. ETFs do not file financial statements.")
        result, stale = self._cache.get_or_fetch(
            ("financials", info.symbol, statement, period),
            DAY,
            lambda: first_success(
                self._financials, lambda p: p.get_financials(info, statement, period)
            ),
            fallback_on=(ProviderError,),
        )
        return result.model_copy(update={"stale": stale})
