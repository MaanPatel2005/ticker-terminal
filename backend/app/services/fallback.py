"""Try providers in order until one succeeds."""

import logging
from collections.abc import Callable, Sequence
from typing import Protocol

from app.core.metrics import PROVIDER_ERRORS
from app.providers.base import ProviderError

logger = logging.getLogger(__name__)


class Named(Protocol):
    name: str


def first_success[P: Named, T](providers: Sequence[P], call: Callable[[P], T]) -> T:
    """Return the first provider's result that does not raise ProviderError."""
    errors: list[str] = []
    for provider in providers:
        try:
            return call(provider)
        except ProviderError as exc:
            logger.warning("%s failed: %s", provider.name, exc, extra={"provider": provider.name})
            PROVIDER_ERRORS.labels(provider.name).inc()
            errors.append(f"{provider.name}: {exc}")
    raise ProviderError("; ".join(errors) or "no providers configured")
