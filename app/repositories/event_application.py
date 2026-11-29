from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EventApplication
from app.schemas import EventApplicationCreate


class EventApplicationRepository:
    """Data access layer for event applications."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, event_id: int, data: EventApplicationCreate) -> EventApplication:
        application = EventApplication(event_id=event_id, **data.model_dump())

        self._session.add(application)

        await self._session.commit()
        await self._session.flush()

        return application
