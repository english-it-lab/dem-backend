from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.adapters.api.dependencies import get_participant_ranking_service
from app.main import app
from app.schemas import ParticipantRankingSortField, SortOrder

client = TestClient(app)
EXPORT_URL = "/api/v1/participant-rankings/export"


# Подменяет сервис рейтинга.
@pytest.fixture(autouse=True)
def ranking_service():
    service = MagicMock()
    service.export_rankings = AsyncMock(return_value="Место,Участник,Секция,Итоговый балл\r\n")
    app.dependency_overrides[get_participant_ranking_service] = lambda: service
    yield service
    app.dependency_overrides.clear()


# Проверяет скачивание CSV.
def test_export_participant_rankings(ranking_service):
    response = client.get(EXPORT_URL)

    assert response.status_code == 200
    assert response.headers["Content-Type"] == "text/csv; charset=utf-8"
    assert response.headers["Content-Disposition"] == 'attachment; filename="participant-rankings.csv"'
    assert response.text == ranking_service.export_rankings.return_value
    ranking_service.export_rankings.assert_awaited_once_with(
        section_id=None,
        jury_id=None,
        sort_by=ParticipantRankingSortField.TOTAL_SCORE,
        sort_order=SortOrder.DESC,
    )


# Проверяет параметры экспорта.
def test_export_forwards_filters_and_sorting(ranking_service):
    response = client.get(
        EXPORT_URL,
        params={"section_id": 3, "jury_id": 7, "sort_by": "last_name", "sort_order": "asc"},
    )

    assert response.status_code == 200
    ranking_service.export_rankings.assert_awaited_once_with(
        section_id=3,
        jury_id=7,
        sort_by=ParticipantRankingSortField.LAST_NAME,
        sort_order=SortOrder.ASC,
    )
