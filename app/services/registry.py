"""Provider registry — factory for travel search providers."""

from __future__ import annotations

from app.config import settings
from app.services.base import AbstractTravelProvider

_registry: dict[str, AbstractTravelProvider] = {}
_default_name: str = "mock"


def register_provider(provider: AbstractTravelProvider) -> None:
    """Register a travel provider instance."""
    _registry[provider.name] = provider


def get_provider(name: str | None = None) -> AbstractTravelProvider:
    """Get the active travel provider by name (falls back to config default)."""
    key = name or settings.travel_api_provider or _default_name

    if key not in _registry:
        # Lazy-import to avoid circular dependencies at module load time
        if key == "mock":
            from app.services.mock_provider import MockTravelProvider

            _registry["mock"] = MockTravelProvider()
        elif key == "juhe":
            from app.services.juhe_provider import JuheTravelProvider

            _registry["juhe"] = JuheTravelProvider()
        else:
            from app.services.mock_provider import MockTravelProvider

            _registry[key] = MockTravelProvider()

    return _registry[key]
