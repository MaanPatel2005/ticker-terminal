"""Company and market news headlines, cached for five minutes."""

from collections.abc import Sequence

from app.core.cache import Cache, TTLCache
from app.providers.base import NewsProvider, ProviderError
from app.schemas.company import NewsItem
from app.services.fallback import first_success
from app.services.market_data import SymbolNotFound
from app.services.symbols import SymbolDirectory

NEWS_TTL = 300
MAX_ITEMS = 30


class NewsService:
    def __init__(
        self,
        providers: Sequence[NewsProvider],
        symbols: SymbolDirectory,
        cache: Cache | None = None,
    ) -> None:
        self._providers = providers
        self._symbols = symbols
        self._cache = cache or TTLCache()

    def news(self, symbol: str | None, limit: int = 20) -> list[NewsItem]:
        sym: str | None = None
        if symbol:
            info = self._symbols.get(symbol)
            if info is None:
                raise SymbolNotFound(symbol)
            sym = info.symbol
        items, _ = self._cache.get_or_fetch(
            ("news", sym),
            NEWS_TTL,
            lambda: first_success(self._providers, lambda p: p.get_news(sym, MAX_ITEMS)),
            fallback_on=(ProviderError,),
        )
        return items[:limit]
