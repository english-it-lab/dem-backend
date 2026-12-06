from collections.abc import Sequence

from fastapi import HTTPException, status

from app.models import EventApplication
from app.repositories.event import EventRepository
from app.repositories.event_application import EventApplicationRepository
from app.schemas import EventApplicationCreate


class EventApplicationService:
    """Business logic for event applications."""

    def __init__(
        self,
        application_repository: EventApplicationRepository,
        event_repository: EventRepository,
    ) -> None:
        self._application_repository = application_repository
        self._event_repository = event_repository

    async def create_application(
        self, event_id: int, person_id: int, payload: EventApplicationCreate
    ) -> EventApplication:
        if not await self._event_repository.exists_by_id(event_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Мероприятие не найдено")
        return await self._application_repository.create(event_id, person_id, payload)

    async def list_my_applications(self, person_id: int) -> Sequence[EventApplication]:
        return await self._application_repository.list_by_person(person_id)
