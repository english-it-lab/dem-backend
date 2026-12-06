from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.adapters.api.dependencies import get_event_program_service
from app.main import app

client = TestClient(app)

EVENT_DATA = {
    "id": 1,
    "name": "Студенческая конференция",
    "type": "conference",
    "event_date": "2026-12-10",
    "venue_id": 3,
    "organizer_id": 2,
}
VENUE_DATA = {"id": 3, "city": "Саратов", "street": "Астраханская", "building": "83"}


@pytest.fixture
def mock_event_service():
    service = MagicMock()
    service.list_events = AsyncMock(return_value=[])
    service.create_event = AsyncMock(return_value=EVENT_DATA)
    return service


@pytest.fixture(autouse=True)
def override_dependencies(mock_event_service):
    app.dependency_overrides[get_event_program_service] = lambda: mock_event_service
    yield
    app.dependency_overrides.clear()


def test_list_events_with_venue_and_sections(mock_event_service):
    sections = [{"id": 5, "name": "Межкультурная коммуникация"}, {"id": 8, "name": "Лингвистика"}]
    mock_event_service.list_events.return_value = [
        {
            **EVENT_DATA,
            "venue": VENUE_DATA,
            "sections": [{**section, "lecture_hall": "101"} for section in sections],
        }
    ]

    response = client.get("/api/v1/events/")

    assert response.status_code == 200
    assert response.json() == [{**EVENT_DATA, "venue": VENUE_DATA, "sections": sections}]
    mock_event_service.list_events.assert_awaited_once_with()


def test_list_events_without_venue_or_sections(mock_event_service):
    event = {**EVENT_DATA, "venue_id": None, "venue": None, "sections": []}
    mock_event_service.list_events.return_value = [event]

    response = client.get("/api/v1/events/")

    assert response.status_code == 200
    assert response.json() == [event]


@pytest.mark.parametrize("missing_field", ["city", "street", "building"])
def test_list_events_preserves_null_address_parts(mock_event_service, missing_field):
    venue = {**VENUE_DATA, missing_field: None}
    mock_event_service.list_events.return_value = [{**EVENT_DATA, "venue": venue, "sections": []}]

    response = client.get("/api/v1/events/")

    assert response.status_code == 200
    assert response.json() == [{**EVENT_DATA, "venue": venue, "sections": []}]


def test_list_events_empty(mock_event_service):
    response = client.get("/api/v1/events/")

    assert response.status_code == 200
    assert response.json() == []
    mock_event_service.list_events.assert_awaited_once_with()


def test_create_event_keeps_existing_response_contract(mock_event_service):
    payload = {key: value for key, value in EVENT_DATA.items() if key != "id"}

    response = client.post("/api/v1/events/", json=payload)

    assert response.status_code == 201
    assert response.json() == EVENT_DATA
    mock_event_service.create_event.assert_awaited_once()
    assert mock_event_service.create_event.call_args.args[0].model_dump(mode="json") == payload


def test_events_openapi_uses_separate_list_schema():
    response = client.get("/openapi.json")

    assert response.status_code == 200
    operations = response.json()["paths"]["/api/v1/events/"]
    list_schema = operations["get"]["responses"]["200"]["content"]["application/json"]["schema"]
    create_schema = operations["post"]["responses"]["201"]["content"]["application/json"]["schema"]
    assert list_schema["items"]["$ref"] == "#/components/schemas/EventListRead"
    assert create_schema["$ref"] == "#/components/schemas/EventRead"
