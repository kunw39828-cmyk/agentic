"""Abstract base for travel product providers."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.schemas import Flight, Hotel, ScenicTicket, Train


class AbstractTravelProvider(ABC):
    """Strategy interface for travel search providers.

    Each concrete provider (Mock, Juhe, etc.) implements these four methods.
    """

    name: str = "base"

    @abstractmethod
    def search_flights(
        self,
        from_city: str,
        to_city: str,
        date: str,
        budget: int | None = None,
    ) -> list[Flight]:
        """Search flights between two cities on a given date."""

    @abstractmethod
    def search_trains(
        self,
        from_city: str,
        to_city: str,
        date: str,
        budget: int | None = None,
        prefer_type: str = "不限",
    ) -> list[Train]:
        """Search train tickets between two cities on a given date."""

    @abstractmethod
    def search_hotels(
        self,
        city: str,
        check_in: str,
        budget: int | None = None,
        min_rating: float = 3.0,
        prefer_type: str = "不限",
    ) -> list[Hotel]:
        """Search hotels in a city for a given check-in date."""

    @abstractmethod
    def search_tickets(
        self,
        city: str,
        poi_names: list[str] | None = None,
        budget: int | None = None,
    ) -> list[ScenicTicket]:
        """Search scenic spot discount tickets."""
