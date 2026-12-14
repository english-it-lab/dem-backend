from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.adapters.api.dependencies import get_current_user, get_participant_ranking_service
from app.main import app
from app.schemas import ParticipantRankingSortField, SortOrder

client = TestClient(app)

mock_person_id = 42
mock_ranking_item = {
    "participant_id": 10,
    "person_id": 100,
    "first_name": "Ivan",
    "last_name": "Petrov",
    "middle_name": None,
    "section_id": 2,
    "section_name": "AI",
    "presentation_topic": "LLM",
    "total_score": 42.5,
    "scores_count": 1,
    "rank": 1,
}
mock_ranking_list = {
    "total": 1,
    "page": 1,
    "page_size": 25,
    "pages": 1,
    "has_next": False,
    "has_previous": False,
    "items": [mock_ranking_item],
}


@pytest.fixture
def mock_ranking_service():
    service = MagicMock()
    service.list_rankings = AsyncMock(return_value=mock_ranking_list)
    service.get_ranking = AsyncMock(return_value=mock_ranking_item)
    return service


@pytest.fixture(autouse=True)
def override_dependencies(mock_ranking_service):
    app.dependency_overrides[get_participant_ranking_service] = lambda: mock_ranking_service
    app.dependency_overrides[get_current_user] = lambda: mock_person_id
    yield
    app.dependency_overrides.clear()


def test_list_participant_rankings_passes_person_id(mock_ranking_service):
    response = client.get("/api/v1/participant-rankings/")

    assert response.status_code == 200
    assert response.json()["total"] == 1
    mock_ranking_service.list_rankings.assert_awaited_once_with(
        person_id=mock_person_id,
        section_id=None,
        jury_id=None,
        page=1,
        page_size=25,
        sort_by=ParticipantRankingSortField.TOTAL_SCORE,
        sort_order=SortOrder.DESC,
    )


def test_participant_rankings_require_auth():
    app.dependency_overrides.pop(get_current_user, None)

    assert client.get("/api/v1/participant-rankings/").status_code in (401, 403)
    assert client.get("/api/v1/participant-rankings/10").status_code in (401, 403)
