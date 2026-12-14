from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import EventApplication
from app.schemas import EventApplicationCreate


class EventApplicationRepository:
    """Data access layer for event applications."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, event_id: int, person_id: int, data: EventApplicationCreate) -> EventApplication:
        application = EventApplication(
            event_id=event_id,
            person_id=person_id,
            **data.model_dump(),
        )

        self._session.add(application)

        await self._session.commit()
        await self._session.flush()

        return application

    async def list_by_person(self, person_id: int) -> Sequence[EventApplication]:
        stmt = (
            select(EventApplication)
            .options(selectinload(EventApplication.event))
            .where(EventApplication.person_id == person_id)
            .order_by(EventApplication.created_at.desc())
        )
        result = await self._session.execute(stmt)
        return result.scalars().all()
