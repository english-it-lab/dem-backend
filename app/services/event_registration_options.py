from fastapi import HTTPException, status

from app.repositories.event import EventRepository
from app.repositories.event_registration_options import EventRegistrationOptionsRepository
from app.schemas import EventRegistrationOptions, EventRegistrationOptionsUpdate, RegistrationOption


class EventRegistrationOptionsService:
    """Loads global registration catalogs and per-event allowed choices."""

    def __init__(
        self,
        repository: EventRegistrationOptionsRepository,
        event_repository: EventRepository,
    ) -> None:
        self._repository = repository
        self._event_repository = event_repository

    async def get_options(self, event_id: int | None = None) -> EventRegistrationOptions:
        if event_id is not None and not await self._event_repository.exists_by_id(event_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Мероприятие не найдено")

        faculties = await self._repository.list_faculties(event_id)
        courses = await self._repository.list_courses(event_id)
        teachers = await self._repository.list_teachers(event_id)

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
            teachers=[
                RegistrationOption(id=teacher.id, value=name, label=name)
                for teacher in teachers
                if teacher.person
                if (
                    name := " ".join(
                        filter(
                            None,
                            [teacher.person.last_name, teacher.person.first_name, teacher.person.middle_name],
                        )
                    )
                )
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
            "teacher_ids": {option.id for option in catalogs.teachers},
        }
        requested = {
            "faculty_ids": payload.faculty_ids,
            "course_ids": payload.course_ids,
            "teacher_ids": payload.teacher_ids,
        }
        for field, values in requested.items():
            if not set(values).issubset(allowed_ids[field]):
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Недопустимые идентификаторы: {field}")

        await self._repository.replace_event_options(
            event_id,
            payload.faculty_ids,
            payload.course_ids,
            payload.teacher_ids,
        )
        return await self.get_options(event_id)

    async def validate_application_options(self, event_id: int, faculty: str, course: str, teacher: str) -> None:
        options = await self.get_options(event_id)
        if faculty not in {option.value for option in options.faculties}:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Факультет недоступен для этого мероприятия")
        if course not in {option.value for option in options.courses}:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Курс недоступен для этого мероприятия")
        if teacher not in {option.value for option in options.teachers}:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Преподаватель недоступен для этого мероприятия")
