import csv
from asyncio import run
from io import StringIO
from unittest.mock import AsyncMock, MagicMock

from app.repositories.participant_ranking import ParticipantRankingRecord
from app.schemas import ParticipantRankingSortField, SortOrder
from app.services.participant_ranking import ParticipantRankingService


# Проверяет строки CSV.
def test_export_rankings_keeps_order_and_ranks():
    rows = [
        ParticipantRankingRecord(1, 1, "Анна", "Белова", "Ивановна", 3, 'Секция, "А"', None, 9.876, 1, 2),
        ParticipantRankingRecord(2, 2, "Иван", "Яковлев", None, 3, "=1+1", None, 12.5, 2, 1),
    ]
    repository = MagicMock()
    repository.list_rankings = AsyncMock(return_value=(rows, len(rows)))
    service = ParticipantRankingService(repository)
    params = {
        "section_id": 3,
        "jury_id": 7,
        "sort_by": ParticipantRankingSortField.LAST_NAME,
        "sort_order": SortOrder.ASC,
    }

    content = run(service.export_rankings(**params))

    assert list(csv.reader(StringIO(content))) == [
        ["Место", "Участник", "Секция", "Итоговый балл"],
        ["2", "Белова Анна Ивановна", 'Секция, "А"', "9.88"],
        ["1", "Яковлев Иван", "'=1+1", "12.5"],
    ]
    repository.list_rankings.assert_awaited_once_with(page=1, page_size=None, **params)
