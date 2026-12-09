from fastapi import HTTPException, status

from app.repositories.event import EventRepository
from app.repositories.event_registration_options import EventRegistrationOptionsRepository
from app.repositories.organizer import OrganizerRepository
from app.schemas import EventRegistrationOptions, EventRegistrationOptionsUpdate, RegistrationOption


class EventRegistrationOptionsService:
    """Loads global registration catalogs and per-event allowed choices."""

    def __init__(
        self,
        repository: EventRegistrationOptionsRepository,
        event_repository: EventRepository,
        organizer_repository: OrganizerRepository | None = None,
    ) -> None:
        self._repository = repository
        self._event_repository = event_repository
        self._organizer_repository = organizer_repository

    async def ensure_organizer(self, person_id: int) -> None:
        if self._organizer_repository is None or not await self._organizer_repository.exists_by_person_id(person_id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Только организатор может управлять настройками")

    async def get_options(self, event_id: int | None = None) -> EventRegistrationOptions:
        if event_id is not None and not await self._event_repository.exists_by_id(event_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Мероприятие не найдено")

        faculties = await self._repository.list_faculties(event_id)
        courses = await self._repository.list_courses(event_id)

        return EventRegistrationOptions(
            faculties=[
                RegistrationOption(id=item.id, value=item.name, label=item.name)
                for item in faculties
                if item.name.strip()
            ],
            courses=[
                RegistrationOption(id=item.id, value=str(item.year), label=str(item.year))
                for item in courses
                if item.year is not None
            ],
        )

    async def set_event_options(
        self,
        event_id: int,
        payload: EventRegistrationOptionsUpdate,
    ) -> EventRegistrationOptions:
        if not await self._event_repository.exists_by_id(event_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Мероприятие не найдено")

        catalogs = await self.get_options()
        allowed_ids = {
            "faculty_ids": {option.id for option in catalogs.faculties},
            "course_ids": {option.id for option in catalogs.courses},
        }
        requested = {
            "faculty_ids": payload.faculty_ids,
            "course_ids": payload.course_ids,
        }
        for field, values in requested.items():
            if not set(values).issubset(allowed_ids[field]):
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Недопустимые идентификаторы: {field}")

        await self._repository.replace_event_options(
            event_id,
            payload.faculty_ids,
            payload.course_ids,
        )
        return await self.get_options(event_id)

    async def validate_application_options(self, event_id: int, faculty_id: int, course_id: int) -> None:
        options = await self.get_options(event_id)
        if faculty_id not in {option.id for option in options.faculties}:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Факультет недоступен для этого мероприятия")
        if course_id not in {option.id for option in options.courses}:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Курс недоступен для этого мероприятия")
