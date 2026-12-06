from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.adapters.api.dependencies import (
    get_current_user,
    get_event_application_service,
    get_person_service,
)
from app.schemas import EventParticipationItem, PersonMyselfUpdate, PersonRead, PersonUpdate
from app.services.event_application import EventApplicationService
from app.services.person import PersonService

router = APIRouter(tags=["person"])


@router.put("/", response_model=PersonRead, status_code=status.HTTP_200_OK)
async def put_person(
    payload: PersonUpdate,
    service: Annotated[PersonService, Depends(get_person_service)],
    _person_id: Annotated[int, Depends(get_current_user)],
) -> PersonRead:
    return await service.put_person(payload)


@router.post("/", response_model=PersonRead, status_code=status.HTTP_200_OK)
async def create_person(
    payload: PersonUpdate,
    service: Annotated[PersonService, Depends(get_person_service)],
    _person_id: Annotated[int, Depends(get_current_user)],
) -> PersonRead:
    return await service.create_person(payload)


@router.patch("/", response_model=PersonRead, status_code=status.HTTP_200_OK)
async def update_yours_person_data(
    payload: PersonMyselfUpdate,
    service: Annotated[PersonService, Depends(get_person_service)],
    _person_id: Annotated[int, Depends(get_current_user)],
) -> PersonRead:
    data = payload.model_dump()
    data["id"] = _person_id
    return await service.update_person(PersonUpdate(**data))


@router.get("/", response_model=PersonRead, status_code=status.HTTP_200_OK)
async def get_person_by_id(
    person_id: int,
    service: Annotated[PersonService, Depends(get_person_service)],
    _person_id: Annotated[int, Depends(get_current_user)],
) -> PersonRead:
    return await service.get_person_by_id(person_id)


@router.get("/me", response_model=PersonRead, status_code=status.HTTP_200_OK)
async def get_person_data_from_jwt(
    service: Annotated[PersonService, Depends(get_person_service)],
    _person_id: Annotated[int, Depends(get_current_user)],
) -> PersonRead:
    return await service.get_person_by_id(_person_id)


@router.post("/applications", response_model=list[EventParticipationItem], status_code=status.HTTP_200_OK)
async def get_my_event_applications(
    service: Annotated[EventApplicationService, Depends(get_event_application_service)],
    person_id: Annotated[int, Depends(get_current_user)],
) -> list[EventParticipationItem]:
    """List the current user's applications and participants, deduplicated by event."""
    return await service.list_my_participations(person_id)
