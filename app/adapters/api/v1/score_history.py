from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.adapters.api.dependencies import get_current_user, get_score_history_service
from app.schemas import ScoreHistoryRead
from app.services.score_history import ScoreHistoryService

router = APIRouter(tags=["score-history"])


@router.get("/", response_model=list[ScoreHistoryRead])
async def list_score_history(
    person_id: Annotated[int, Depends(get_current_user)],
    service: Annotated[ScoreHistoryService, Depends(get_score_history_service)],
    jury_scores_id: Annotated[int | None, Query()] = None,
    jury_id: Annotated[int | None, Query()] = None,
) -> list[ScoreHistoryRead]:
    history = await service.list_history(person_id=person_id, jury_scores_id=jury_scores_id, jury_id=jury_id)
    return [ScoreHistoryRead.model_validate(item) for item in history]


@router.get("/{history_id}", response_model=ScoreHistoryRead)
async def get_score_history(
    history_id: int,
    person_id: Annotated[int, Depends(get_current_user)],
    service: Annotated[ScoreHistoryService, Depends(get_score_history_service)],
) -> ScoreHistoryRead:
    history = await service.get_history_by_id(history_id, person_id=person_id)
    if history is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Score history entry with id {history_id} not found",
        )
    return ScoreHistoryRead.model_validate(history)
