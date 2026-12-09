from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.adapters.api.dependencies import get_current_user, get_event_application_service
from app.main import app
from app.schemas import EventApplicationCreate

client = TestClient(app)

mock_application = {
    "id": 1,
    "event_id": 7,
    "event_name": "Конференция по английскому",
    "full_name": "Иван Иванов",
    "email": "ivan@example.com",
    "faculty_id": 1,
    "course_id": 2,
    "teacher": "Петров Петр Петрович",
    "presentation_section": "Лингвистика",
    "presentation_topic": "Machine translation",
    "english_level": "B2",
    "needs_translator": False,
    "has_translator_education": False,
    "created_at": "2026-11-30T10:00:00+00:00",
}

valid_payload = {
    "full_name": "Иван Иванов",
    "email": "ivan@example.com",
    "faculty_id": 1,
    "course_id": 2,
    "teacher": "Петров Петр Петрович",
    "presentation_section": "Лингвистика",
    "presentation_topic": "Machine translation",
}

mock_participation = {
    "id": 1,
    "type": "application",
    "event_id": 7,
    "event_name": "Конференция по английскому",
    "presentation_topic": "Machine translation",
    "presentation_section": "Лингвистика",
    "english_level": "B2",
    "needs_translator": False,
    "created_at": "2026-11-30T10:00:00+00:00",
}


@pytest.fixture
def mock_event_application_service():
    service = MagicMock()
    service.create_application = AsyncMock(return_value=mock_application)
    service.list_my_participations = AsyncMock(return_value=[mock_participation])
    return service


@pytest.fixture
def mock_user_id():
    return 1


@pytest.fixture(autouse=True)
def override_dependencies(mock_event_application_service, mock_user_id):
    app.dependency_overrides[get_event_application_service] = lambda: mock_event_application_service
    app.dependency_overrides[get_current_user] = lambda: mock_user_id
    yield
    app.dependency_overrides.clear()


# ---------- POST /api/v1/events/{event_id}/applications ----------
def test_create_event_application(mock_event_application_service, mock_user_id):
    response = client.post("/api/v1/events/7/applications", json=valid_payload)

    assert response.status_code == 201
    assert response.json()["id"] == 1
    assert response.json()["event_id"] == 7
    mock_event_application_service.create_application.assert_called_once_with(
        7,
        mock_user_id,
        EventApplicationCreate(**valid_payload),
    )


def test_create_event_application_applies_defaults(mock_event_application_service):
    response = client.post("/api/v1/events/7/applications", json=valid_payload)

    assert response.status_code == 201
    payload = mock_event_application_service.create_application.call_args.args[2]
    assert payload.english_level is None
    assert payload.needs_translator is False
    assert payload.has_translator_education is False


def test_create_event_application_requires_fields(mock_event_application_service):
    response = client.post("/api/v1/events/7/applications", json={"full_name": "Иван Иванов"})

    assert response.status_code == 422
    mock_event_application_service.create_application.assert_not_called()


@pytest.mark.parametrize("email", ["not-an-email", ""])
def test_create_event_application_validates_email(mock_event_application_service, email):
    response = client.post("/api/v1/events/7/applications", json={**valid_payload, "email": email})

    assert response.status_code == 422
    mock_event_application_service.create_application.assert_not_called()


@pytest.mark.parametrize("teacher", ["O'Neil Jane-Marie", "Иванов И.И.", "Dr. Smith (Jr.)"])
def test_create_event_application_accepts_name_punctuation(teacher):
    response = client.post("/api/v1/events/7/applications", json={**valid_payload, "teacher": teacher})

    assert response.status_code == 201


@pytest.mark.parametrize("teacher", ["Иванов🙂", "Иванов/Петров"])
def test_create_event_application_rejects_unsupported_name_characters(mock_event_application_service, teacher):
    response = client.post("/api/v1/events/7/applications", json={**valid_payload, "teacher": teacher})

    assert response.status_code == 422
    mock_event_application_service.create_application.assert_not_called()


def test_create_event_application_event_not_found(mock_event_application_service):
    mock_event_application_service.create_application.side_effect = HTTPException(404, "Мероприятие не найдено")

    response = client.post("/api/v1/events/404/applications", json=valid_payload)

    assert response.status_code == 404
    assert response.json()["detail"] == "Мероприятие не найдено"


def test_create_event_application_unauthorized():
    async def raise_401():
        raise HTTPException(status_code=401, detail="missing token")

    app.dependency_overrides[get_current_user] = raise_401
    response = client.post("/api/v1/events/7/applications", json=valid_payload)
    assert response.status_code == 401
    app.dependency_overrides[get_current_user] = lambda: 1


# ---------- POST /api/v1/person/applications ----------
def test_get_my_event_applications(mock_event_application_service, mock_user_id):
    response = client.post("/api/v1/person/applications")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["id"] == 1
    assert body[0]["type"] == "application"
    assert body[0]["event_name"] == "Конференция по английскому"
    mock_event_application_service.list_my_participations.assert_called_once_with(mock_user_id)


def test_get_my_event_applications_empty(mock_event_application_service):
    mock_event_application_service.list_my_participations = AsyncMock(return_value=[])

    response = client.post("/api/v1/person/applications")

    assert response.status_code == 200
    assert response.json() == []


def test_get_my_event_applications_unauthorized():
    async def raise_401():
        raise HTTPException(status_code=401, detail="missing token")

    app.dependency_overrides[get_current_user] = raise_401
    response = client.post("/api/v1/person/applications")
    assert response.status_code == 401
    app.dependency_overrides[get_current_user] = lambda: 1
