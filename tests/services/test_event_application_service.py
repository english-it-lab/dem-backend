import asyncio
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from app.services.event_application import EventApplicationService


def make_service():
    app_repo = MagicMock()
    part_repo = MagicMock()
    event_repo = MagicMock()
    service = EventApplicationService(app_repo, event_repo, part_repo)
    return service, app_repo, part_repo


def test_list_my_participations_deduplicates_by_event_preferring_participant():
    service, app_repo, part_repo = make_service()

    participant = SimpleNamespace(
        id=2,
        section=SimpleNamespace(
            name="Лингвистика",
            event_links=[SimpleNamespace(event_id=7, event=SimpleNamespace(id=7, name="Event A"))],
        ),
        presentation_topic="Topic P",
        is_translator_participant=True,
    )
    application_dup = SimpleNamespace(
        id=1,
        event_id=7,
        event_name="Event A",
        presentation_topic="Topic A",
        presentation_section=None,
        english_level="B2",
        needs_translator=False,
        created_at=datetime(2026, 11, 30),
    )
    application_other = SimpleNamespace(
        id=3,
        event_id=9,
        event_name="Event B",
        presentation_topic="Topic B",
        presentation_section="Секция",
        english_level="C1",
        needs_translator=True,
        created_at=datetime(2026, 12, 1),
    )
    app_repo.list_by_person = AsyncMock(return_value=[application_dup, application_other])
    part_repo.list_by_person_with_events = AsyncMock(return_value=[participant])

    items = asyncio.run(service.list_my_participations(42))

    pairs = {(item.type.value, item.event_id) for item in items}
    assert pairs == {("participant", 7), ("application", 9)}


def test_list_my_participations_empty():
    service, app_repo, part_repo = make_service()
    app_repo.list_by_person = AsyncMock(return_value=[])
    part_repo.list_by_person_with_events = AsyncMock(return_value=[])

    items = asyncio.run(service.list_my_participations(42))

    assert items == []
