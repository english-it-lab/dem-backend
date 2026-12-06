from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.adapters.api.dependencies import get_current_user, get_event_application_service
from app.schemas import EventApplicationCreate, EventApplicationRead
from app.services.event_application import EventApplicationService

router = APIRouter(tags=["event-applications"])


@router.post(
    "/{event_id}/applications",
    response_model=EventApplicationRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_event_application(
    event_id: int,
    payload: EventApplicationCreate,
    service: Annotated[EventApplicationService, Depends(get_event_application_service)],
    person_id: Annotated[int, Depends(get_current_user)],
) -> EventApplicationRead:
    """Submit an application to take part in an event."""
    application = await service.create_application(event_id, person_id, payload)
    return EventApplicationRead.model_validate(application)


@router.get("/applications/mine", response_model=list[EventApplicationRead])
async def get_my_event_applications(
    service: Annotated[EventApplicationService, Depends(get_event_application_service)],
    person_id: Annotated[int, Depends(get_current_user)],
) -> list[EventApplicationRead]:
    """List the current user's event applications."""
    applications = await service.list_my_applications(person_id)
    return [EventApplicationRead.model_validate(application) for application in applications]
