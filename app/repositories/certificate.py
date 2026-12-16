from contextlib import asynccontextmanager

from sqlalchemy import select, union
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models import (
    CertificatePublication,
    CertificateResult,
    Event,
    EventApplication,
    EventSection,
    Jury,
    Organizer,
    Participant,
    Person,
    SectionJury,
)


def _registrations():
    # A person can apply, join multiple sections, and still receive only one certificate.
    return union(
        select(EventApplication.event_id, EventApplication.person_id),
        select(EventSection.event_id, Participant.person_id).join(
            Participant, Participant.section_id == EventSection.section_id
        ),
    ).subquery()


class CertificateRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def managed_events(self, person_id: int):
        stmt = (
            select(Event, CertificatePublication)
            .join(Event.organizer)
            .outerjoin(CertificatePublication, CertificatePublication.event_id == Event.id)
            .where(Organizer.person_id == person_id)
            .order_by(Event.event_date.desc(), Event.id)
        )
        return (await self.session.execute(stmt)).all()

    async def my_documents(self, person_id: int):
        links = _registrations()
        ids = union(
            select(links.c.event_id).where(links.c.person_id == person_id),
            select(CertificateResult.event_id).where(CertificateResult.person_id == person_id),
        )
        stmt = (
            select(Event, CertificatePublication, CertificateResult)
            .outerjoin(CertificatePublication, CertificatePublication.event_id == Event.id)
            .outerjoin(
                CertificateResult,
                (CertificateResult.event_id == Event.id) & (CertificateResult.person_id == person_id),
            )
            .where(Event.id.in_(ids))
            .order_by(Event.event_date.desc(), Event.id)
        )
        return (await self.session.execute(stmt)).all()

    async def owned_result(self, event_id: int, person_id: int):
        stmt = (
            select(CertificatePublication, CertificateResult)
            .join(CertificateResult)
            .where(CertificateResult.event_id == event_id, CertificateResult.person_id == person_id)
        )
        return (await self.session.execute(stmt)).one_or_none()

    async def managed_event(self, event_id: int, person_id: int):
        stmt = (
            select(Event)
            .join(Event.organizer)
            .where(Event.id == event_id, Organizer.person_id == person_id)
            .options(joinedload(Event.venue))
        )
        return await self.session.scalar(stmt)

    async def publication(self, event_id: int):
        return await self.session.get(
            CertificatePublication, event_id, options=[selectinload(CertificatePublication.results)]
        )

    async def roster(self, event_id: int):
        links = _registrations()
        stmt = (
            select(Person)
            .join(links, links.c.person_id == Person.id)
            .where(links.c.event_id == event_id)
            .order_by(Person.last_name, Person.first_name, Person.id)
        )
        return (await self.session.scalars(stmt)).all()

    @asynccontextmanager
    async def publication_transaction(self):
        # DEM defaults to AUTOCOMMIT. Use a real transaction for the header and all decisions.
        async with self.session.begin():
            await self.session.connection(execution_options={"isolation_level": "READ COMMITTED"})
            yield

    async def jurors(self, event_id: int):
        stmt = (
            select(Jury.id, Person.last_name, Person.first_name, Person.middle_name)
            .select_from(EventSection)
            .join(SectionJury, SectionJury.section_id == EventSection.section_id)
            .join(Jury, Jury.id == SectionJury.jury_id)
            .join(Person, Person.id == Jury.person_id)
            .where(EventSection.event_id == event_id)
            .distinct()
            .order_by(Person.last_name, Person.first_name, Jury.id)
        )
        return (await self.session.execute(stmt)).all()

    async def publish(self, publication: CertificatePublication) -> bool:
        stmt = (
            insert(CertificatePublication)
            .values(
                event_id=publication.event_id,
                published_by=publication.published_by,
                event_name=publication.event_name,
                event_date=publication.event_date,
                event_time=publication.event_time,
                organization=publication.organization,
                venue=publication.venue,
                template=publication.template,
                frame=publication.frame,
            )
            .on_conflict_do_nothing()
            .returning(CertificatePublication.event_id)
        )
        if await self.session.scalar(stmt) is None:
            return False
        self.session.add_all(publication.results)
        return True
