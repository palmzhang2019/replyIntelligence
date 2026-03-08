from app.services.dm_ingestor.interface import IDMIngestor
from app.services.dm_ingestor.schemas import DMMessage


class YouTubeDMIngestor(IDMIngestor):
    """Placeholder: YouTube does not provide an API for channel DMs/inbox. Return empty list for MVP."""

    def fetch_new_messages(self) -> list[DMMessage]:
        return []
