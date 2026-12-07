from sqlalchemy import delete, insert, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import (
    Course,
    Faculty,
    Teacher,
    event_registration_courses,
    event_registration_faculties,
    event_registration_teachers,
)


class EventRegistrationOptionsRepository:
    """Loads reference values used by the event application form."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_faculties(self, event_id: int | None = None) -> list[Faculty]:
        stmt = select(Faculty).order_by(Faculty.name, Faculty.id)
        if event_id is not None:
            stmt = stmt.join(event_registration_faculties).where(event_registration_faculties.c.event_id == event_id)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_courses(self, event_id: int | None = None) -> list[Course]:
        stmt = select(Course).where(Course.year.is_not(None)).order_by(Course.year, Course.id)
        if event_id is not None:
            stmt = stmt.join(event_registration_courses).where(event_registration_courses.c.event_id == event_id)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_teachers(self, event_id: int | None = None) -> list[Teacher]:
        stmt = (
            select(Teacher)
            .options(selectinload(Teacher.person))
            .where(Teacher.person_id.is_not(None))
            .order_by(Teacher.id)
        )
        if event_id is not None:
            stmt = stmt.join(event_registration_teachers).where(event_registration_teachers.c.event_id == event_id)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def replace_event_options(
        self,
        event_id: int,
        faculty_ids: list[int],
        course_ids: list[int],
        teacher_ids: list[int],
    ) -> None:
        await self._session.execute(
            delete(event_registration_faculties).where(event_registration_faculties.c.event_id == event_id)
        )
        await self._session.execute(
            delete(event_registration_courses).where(event_registration_courses.c.event_id == event_id)
        )
        await self._session.execute(
            delete(event_registration_teachers).where(event_registration_teachers.c.event_id == event_id)
        )

        for table, key, values in (
            (event_registration_faculties, "faculty_id", faculty_ids),
            (event_registration_courses, "course_id", course_ids),
            (event_registration_teachers, "teacher_id", teacher_ids),
        ):
            rows = [{"event_id": event_id, key: value} for value in dict.fromkeys(values)]
            if rows:
                await self._session.execute(insert(table), rows)

        await self._session.commit()
