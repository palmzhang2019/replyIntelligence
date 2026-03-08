from abc import ABC, abstractmethod

from app.services.dm_ingestor.schemas import DMMessage


class IDMIngestor(ABC):
    """Abstract interface for fetching new DMs. YouTube has no official inbox API; implement for future extensions."""

    @abstractmethod
    def fetch_new_messages(self) -> list[DMMessage]:
        """Return new private messages since last fetch. Caller is responsible for persistence."""
        ...
