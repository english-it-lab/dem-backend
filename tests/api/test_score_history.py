from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.adapters.api.dependencies import get_current_user, get_score_history_service
from app.main import app

client = TestClient(app)

mock_person_id = 7
mock_score_history_data = {"id": 1, "jury_scores_id": 10, "jury_id": 2, "update_time": None}
mock_score_history_list = [
    {"id": 1, "jury_scores_id": 10, "jury_id": 2, "update_time": None},
    {"id": 2, "jury_scores_id": 10, "jury_id": 3, "update_time": None},
]


@pytest.fixture
def mock_score_history_service():
    service = MagicMock()
    service.list_history = AsyncMock(return_value=mock_score_history_list)
    service.get_history_by_id = AsyncMock(return_value=mock_score_history_data)
    return service


@pytest.fixture(autouse=True)
def override_score_history_dependencies(mock_score_history_service):
    app.dependency_overrides[get_score_history_service] = lambda: mock_score_history_service
    app.dependency_overrides[get_current_user] = lambda: mock_person_id
    yield
    app.dependency_overrides.clear()


def test_list_score_history(mock_score_history_service):
    response = client.get("/api/v1/score-history/?jury_scores_id=10&jury_id=2")

    assert response.status_code == 200
    assert len(response.json()) == 2
    assert response.json()[0]["jury_scores_id"] == 10
    mock_score_history_service.list_history.assert_called_once_with(
        person_id=mock_person_id,
        jury_scores_id=10,
        jury_id=2,
    )


def test_get_score_history(mock_score_history_service):
    response = client.get("/api/v1/score-history/1")

    assert response.status_code == 200
    assert response.json()["id"] == 1
    mock_score_history_service.get_history_by_id.assert_called_once_with(1, person_id=mock_person_id)


def test_score_history_requires_auth():
    app.dependency_overrides.pop(get_current_user, None)
    response = client.get("/api/v1/score-history/")

    assert response.status_code in (401, 403)


def test_score_history_is_read_only():
    assert client.post("/api/v1/score-history/", json={"jury_scores_id": 10, "jury_id": 2}).status_code == 405
    assert client.patch("/api/v1/score-history/1", json={"jury_id": 3}).status_code == 405
    assert client.delete("/api/v1/score-history/1").status_code == 405


def test_get_score_history_not_found(mock_score_history_service):
    mock_score_history_service.get_history_by_id = AsyncMock(return_value=None)

    response = client.get("/api/v1/score-history/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Score history entry with id 999 not found"
