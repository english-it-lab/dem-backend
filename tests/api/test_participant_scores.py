from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.adapters.api.dependencies import get_current_user, get_jury_score_service
from app.main import app
from app.schemas import JuryScoreCreate, JuryScoreUpdate

client = TestClient(app)

mock_person_id = 42
mock_score_data = {
    "id": 1,
    "jury_id": 5,
    "participant_id": 10,
    "organization_score": 8.0,
    "content": 9.0,
    "visuals": 8.5,
    "mechanics": 9.0,
    "delivery": 8.0,
    "comment": "Good work",
}
mock_summary_data = {
    "participant_id": 10,
    "scores": [mock_score_data],
    "average_score": 8.5,
}


@pytest.fixture
def mock_jury_score_service():
    service = MagicMock()
    service.list_scores_for_participant = AsyncMock(return_value=mock_summary_data)
    service.get_score_by_id = AsyncMock(return_value=mock_score_data)
    service.create_score = AsyncMock(return_value=mock_score_data)
    service.update_score = AsyncMock(return_value=mock_score_data)
    service.delete_score = AsyncMock(return_value=True)
    return service


@pytest.fixture(autouse=True)
def override_dependencies(mock_jury_score_service):
    app.dependency_overrides[get_jury_score_service] = lambda: mock_jury_score_service
    app.dependency_overrides[get_current_user] = lambda: mock_person_id
    yield
    app.dependency_overrides.clear()


def test_list_participant_scores(mock_jury_score_service):
    response = client.get("/api/v1/participants/10/scores/")

    assert response.status_code == 200
    assert response.json()["participant_id"] == 10
    mock_jury_score_service.list_scores_for_participant.assert_awaited_once_with(10, mock_person_id)


def test_create_participant_score_passes_person_id(mock_jury_score_service):
    payload = {"organization_score": 8.0, "content": 9.0}

    response = client.post("/api/v1/participants/10/scores/", json=payload)

    assert response.status_code == 201
    mock_jury_score_service.create_score.assert_awaited_once_with(10, JuryScoreCreate(**payload), mock_person_id)


def test_update_participant_score_uses_person_id_not_header(mock_jury_score_service):
    payload = {"content": 9.5}

    response = client.patch("/api/v1/participants/10/scores/1", json=payload)

    assert response.status_code == 200
    mock_jury_score_service.update_score.assert_awaited_once_with(10, 1, JuryScoreUpdate(**payload), mock_person_id)


def test_delete_participant_score_passes_person_id(mock_jury_score_service):
    response = client.delete("/api/v1/participants/10/scores/1")

    assert response.status_code == 204
    mock_jury_score_service.delete_score.assert_awaited_once_with(10, 1, mock_person_id)


def test_participant_scores_require_auth():
    app.dependency_overrides.pop(get_current_user, None)

    assert client.get("/api/v1/participants/10/scores/").status_code in (401, 403)
    assert client.post("/api/v1/participants/10/scores/", json={}).status_code in (401, 403)
    assert client.patch("/api/v1/participants/10/scores/1", json={}).status_code in (401, 403)
    assert client.delete("/api/v1/participants/10/scores/1").status_code in (401, 403)
