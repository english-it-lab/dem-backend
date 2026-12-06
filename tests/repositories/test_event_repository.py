import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy import event as sqlalchemy_event
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.models import Base, Event, EventSection, Section, Venue
from app.repositories.event import EventRepository


@pytest.fixture
def database():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.mark.parametrize("event_count", [1, 10])
def test_list_events_eager_loads_relationships_in_batches(database, event_count):
    with Session(database) as session:
        venue = Venue(city="Саратов", street="Астраханская", building="83")
        for index in reversed(range(event_count)):
            section = Section(name=f"Section {index}")
            session.add(
                Event(
                    name=f"Event {index:02d}",
                    venue=venue,
                    event_sections=[EventSection(section=section)],
                )
            )
        session.commit()

    statements = []

    @sqlalchemy_event.listens_for(database, "before_cursor_execute")
    def capture_statement(_connection, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement)

    with Session(database) as session:
        # Execute real ORM queries in SQLite without requiring an external DB or async SQLite driver.
        async_session = MagicMock(spec=AsyncSession)
        async_session.execute = AsyncMock(side_effect=session.execute)
        repository = EventRepository(async_session)

        events = asyncio.run(repository.list_events())

    # Detached objects must remain readable: no lazy queries during service/response serialization.
    assert [item.name for item in events] == [f"Event {index:02d}" for index in range(event_count)]
    assert [item.venue.city for item in events] == ["Саратов"] * event_count
    assert [item.event_sections[0].section.name for item in events] == [
        f"Section {index}" for index in range(event_count)
    ]
    assert len(statements) == 4
    async_session.execute.assert_awaited_once()


def test_list_events_empty(database):
    with Session(database) as session:
        async_session = MagicMock(spec=AsyncSession)
        async_session.execute = AsyncMock(side_effect=session.execute)
        repository = EventRepository(async_session)

        assert asyncio.run(repository.list_events()) == []
