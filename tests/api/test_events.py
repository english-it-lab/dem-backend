from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.adapters.api.dependencies import get_event_program_service
from app.main import app

client = TestClient(app)

mock_event = {
    "id": 5,
    "venue_id": 2,
    "organizer_id": 3,
    "name": "Конференция по английскому",
    "type": "conference",
    "event_date": "2026-05-01",
}


@pytest.fixture
def mock_event_program_service():
    service = MagicMock()
    service.get_event = AsyncMock(return_value=mock_event)
    return service


@pytest.fixture(autouse=True)
def override_dependencies(mock_event_program_service):
    app.dependency_overrides[get_event_program_service] = lambda: mock_event_program_service
    yield
    app.dependency_overrides.clear()


# ---------- GET /api/v1/events/{event_id} ----------
def test_get_event(mock_event_program_service):
    response = client.get("/api/v1/events/5")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == 5
    assert body["name"] == "Конференция по английскому"
    assert body["type"] == "conference"
    assert body["event_date"] == "2026-05-01"
    mock_event_program_service.get_event.assert_called_once_with(5)


def test_get_event_not_found(mock_event_program_service):
    mock_event_program_service.get_event.side_effect = ValueError("Мероприятие 404 не найдено")

    response = client.get("/api/v1/events/404")

    assert response.status_code == 404
    assert response.json()["detail"] == "Мероприятие 404 не найдено"
