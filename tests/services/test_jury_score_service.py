import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.models import Jury, JuryScore, Participant
from app.schemas import JuryScoreCreate, JuryScoreUpdate
from app.services.jury_score import JuryScoreService


def _make_service(
    *,
    jury: Jury | None = None,
    is_organizer: bool = False,
    participant: Participant | None = None,
    is_assigned: bool = True,
    existing_score: JuryScore | None = None,
) -> tuple[JuryScoreService, MagicMock]:
    score_repo = MagicMock()
    score_repo.get_score_by_id = AsyncMock(return_value=existing_score)
    score_repo.get_score_by_jury_and_participant = AsyncMock(return_value=None)
    score_repo.create_score = AsyncMock(side_effect=lambda data: JuryScore(id=1, **data.model_dump()))
    score_repo.update_score = AsyncMock(side_effect=lambda score, _payload: score)
    score_repo.create_score_change = AsyncMock()
    score_repo.delete_score = AsyncMock()

    participant_repo = MagicMock()
    participant_repo.get_participant_by_id = AsyncMock(return_value=participant)

    jury_repo = MagicMock()
    jury_repo.get_jury_by_person_id = AsyncMock(return_value=jury)

    section_jury_repo = MagicMock()
    section_jury_repo.is_jury_assigned_to_section = AsyncMock(return_value=is_assigned)

    organizer_repo = MagicMock()
    organizer_repo.exists_by_person_id = AsyncMock(return_value=is_organizer)

    service = JuryScoreService(
        jury_score_repository=score_repo,
        participant_repository=participant_repo,
        jury_repository=jury_repo,
        section_jury_repository=section_jury_repo,
        organizer_repository=organizer_repo,
    )
    return service, score_repo


def test_create_score_rejects_non_jury():
    service, _ = _make_service(jury=None)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(service.create_score(10, JuryScoreCreate(content=3.0), person_id=99))

    assert exc.value.status_code == 403


def test_create_score_rejects_impersonating_another_jury():
    jury = Jury(id=5, person_id=42, is_chairman=False)
    service, _ = _make_service(jury=jury)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(service.create_score(10, JuryScoreCreate(jury_id=7, content=3.0), person_id=42))

    assert exc.value.status_code == 403


def test_create_score_sets_jury_id_from_authenticated_user():
    jury = Jury(id=5, person_id=42, is_chairman=False)
    participant = Participant(id=10, section_id=3)
    service, _ = _make_service(jury=jury, participant=participant, is_assigned=True)

    created = asyncio.run(service.create_score(10, JuryScoreCreate(content=3.0), person_id=42))

    assert created.jury_id == 5
    assert created.participant_id == 10


def test_update_score_rejects_non_author_non_chairman():
    jury = Jury(id=5, person_id=42, is_chairman=False)
    participant = Participant(id=10, section_id=3)
    score = JuryScore(id=1, jury_id=9, participant_id=10)
    service, _ = _make_service(jury=jury, participant=participant, is_assigned=True, existing_score=score)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(service.update_score(10, 1, JuryScoreUpdate(content=4.0), person_id=42))

    assert exc.value.status_code == 403


def test_update_score_rejects_chairman_from_other_section():
    chairman = Jury(id=5, person_id=42, is_chairman=True)
    participant = Participant(id=10, section_id=3)
    score = JuryScore(id=1, jury_id=9, participant_id=10)
    service, _ = _make_service(jury=chairman, participant=participant, is_assigned=False, existing_score=score)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(service.update_score(10, 1, JuryScoreUpdate(content=4.0), person_id=42))

    assert exc.value.status_code == 403


def test_update_score_allows_section_chairman_and_logs_audit():
    chairman = Jury(id=5, person_id=42, is_chairman=True)
    participant = Participant(id=10, section_id=3)
    score = JuryScore(id=1, jury_id=9, participant_id=10)
    service, score_repo = _make_service(jury=chairman, participant=participant, is_assigned=True, existing_score=score)

    updated = asyncio.run(service.update_score(10, 1, JuryScoreUpdate(content=4.0), person_id=42))

    assert updated is not None
    score_repo.create_score_change.assert_awaited_once_with(jury_score_id=1, jury_id=5)


def test_delete_score_rejects_other_jury():
    jury = Jury(id=5, person_id=42, is_chairman=False)
    participant = Participant(id=10, section_id=3)
    score = JuryScore(id=1, jury_id=9, participant_id=10)
    service, _ = _make_service(jury=jury, participant=participant, is_assigned=True, existing_score=score)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(service.delete_score(10, 1, person_id=42))

    assert exc.value.status_code == 403
