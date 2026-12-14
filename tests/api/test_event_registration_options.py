from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.adapters.api.dependencies import get_current_user, get_event_registration_options_service
from app.main import app
from app.schemas import EventRegistrationOptions, RegistrationOption

client = TestClient(app)
options = EventRegistrationOptions(
    faculties=[RegistrationOption(id=1, value="Факультет", label="Факультет")],
    courses=[RegistrationOption(id=2, value="2", label="2")],
)


@pytest.fixture
def service():
    mock = MagicMock()
    mock.get_options = AsyncMock(return_value=options)
    mock.set_event_options = AsyncMock(return_value=options)
    mock.ensure_organizer = AsyncMock()
    app.dependency_overrides[get_event_registration_options_service] = lambda: mock
    app.dependency_overrides[get_current_user] = lambda: 10
    yield mock
    app.dependency_overrides.clear()


def test_updating_registration_options_requires_login():
    async def unauthorized():
        raise HTTPException(401, "missing token")

    app.dependency_overrides[get_current_user] = unauthorized
    response = client.put(
        "/api/v1/events/7/registration-options",
        json={"faculty_ids": [], "course_ids": []},
    )
    assert response.status_code == 401
    app.dependency_overrides.clear()


def test_non_organizer_cannot_read_options(service):
    response = client.get("/api/v1/events/7/registration-options")
    assert response.status_code == 200
    service.ensure_organizer.assert_not_awaited()


def test_get_event_options(service):
    response = client.get("/api/v1/events/7/registration-options")
    assert response.status_code == 200
    assert response.json()["faculties"][0]["id"] == 1
    service.get_options.assert_awaited_once_with(7)


def test_set_event_options(service):
    response = client.put(
        "/api/v1/events/7/registration-options",
        json={"faculty_ids": [1], "course_ids": [2]},
    )
    assert response.status_code == 200
    service.set_event_options.assert_awaited_once()
    assert service.set_event_options.await_args.args[0] == 7
    assert service.set_event_options.await_args.args[1].faculty_ids == [1]


def test_non_organizer_cannot_update_options(service):
    service.ensure_organizer.side_effect = HTTPException(403, "Только организатор")
    response = client.put(
        "/api/v1/events/7/registration-options",
        json={"faculty_ids": [1], "course_ids": [2]},
    )
    assert response.status_code == 403
    service.set_event_options.assert_not_awaited()


def test_set_event_options_rejects_invalid_payload(service):
    response = client.put("/api/v1/events/7/registration-options", json={"faculty_ids": ["bad"]})
    assert response.status_code == 422
    service.set_event_options.assert_not_awaited()


def test_get_options_propagates_missing_event(service):
    service.get_options.side_effect = HTTPException(404, "Мероприятие не найдено")
    response = client.get("/api/v1/events/404/registration-options")
    assert response.status_code == 404
