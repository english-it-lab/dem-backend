import asyncio
from datetime import date
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models import Event, EventSection, Section, Venue
from app.schemas import EventListRead
from app.services.event import EventProgramService


@pytest.fixture
def service_and_repository():
    event_repo = MagicMock()
    event_repo.list_events = AsyncMock(return_value=[])
    service = EventProgramService(event_repo, MagicMock(), MagicMock(), MagicMock(), MagicMock())
    return service, event_repo


def test_list_events_sorts_sections_and_removes_duplicate_ids(service_and_repository):
    service, repository = service_and_repository
    first = Section(id=5, name="Межкультурная коммуникация", lecture_hall="101")
    second = Section(id=8, name="Лингвистика")
    same_name = Section(id=9, name="Лингвистика")
    event = Event(
        id=1,
        name="Студенческая конференция",
        type="conference",
        event_date=date(2026, 12, 10),
        venue_id=3,
        organizer_id=2,
        venue=Venue(id=3, city="Саратов", street="Астраханская", building="83"),
        event_sections=[
            EventSection(section=same_name),
            EventSection(section=second),
            EventSection(section=first),
            EventSection(section=first),
        ],
    )
    repository.list_events.return_value = [event]

    items = asyncio.run(service.list_events())

    assert len(items) == 1
    assert isinstance(items[0], EventListRead)
    assert items[0].model_dump(mode="json") == {
        "id": 1,
        "name": "Студенческая конференция",
        "type": "conference",
        "event_date": "2026-12-10",
        "venue_id": 3,
        "organizer_id": 2,
        "venue": {"id": 3, "city": "Саратов", "street": "Астраханская", "building": "83"},
        "sections": [
            {"id": 5, "name": "Межкультурная коммуникация"},
            {"id": 8, "name": "Лингвистика"},
            {"id": 9, "name": "Лингвистика"},
        ],
    }
    assert [link.section.id for link in event.event_sections] == [9, 8, 5, 5]
    repository.list_events.assert_awaited_once_with()


@pytest.mark.parametrize("has_venue", [False, True])
@pytest.mark.parametrize("has_sections", [False, True])
def test_list_events_handles_independent_optional_relationships(service_and_repository, has_venue, has_sections):
    service, repository = service_and_repository
    event = Event(
        id=1,
        venue_id=3 if has_venue else None,
        venue=Venue(id=3, city=None, street=None, building=None) if has_venue else None,
        event_sections=[EventSection(section=Section(id=5, name="Секция"))] if has_sections else [],
    )
    repository.list_events.return_value = [event]

    items = asyncio.run(service.list_events())

    assert items[0].model_dump(mode="json") == {
        "id": 1,
        "name": None,
        "type": None,
        "event_date": None,
        "venue_id": 3 if has_venue else None,
        "organizer_id": None,
        "venue": {"id": 3, "city": None, "street": None, "building": None} if has_venue else None,
        "sections": [{"id": 5, "name": "Секция"}] if has_sections else [],
    }


def test_list_events_preserves_repository_order(service_and_repository):
    service, repository = service_and_repository
    repository.list_events.return_value = [
        Event(id=2, name="Альфа", venue=None, event_sections=[]),
        Event(id=1, name="Бета", venue=None, event_sections=[]),
    ]

    items = asyncio.run(service.list_events())

    assert [item.id for item in items] == [2, 1]


def test_list_events_empty(service_and_repository):
    service, repository = service_and_repository

    assert asyncio.run(service.list_events()) == []
    repository.list_events.assert_awaited_once_with()
