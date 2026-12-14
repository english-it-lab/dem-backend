from typing import Annotated

from fastapi import APIRouter, Depends

from app.adapters.api.dependencies import get_current_user, get_event_registration_options_service
from app.schemas import EventRegistrationOptions, EventRegistrationOptionsUpdate
from app.services.event_registration_options import EventRegistrationOptionsService

router = APIRouter(tags=["event-registration-options"])


@router.get("/{event_id}/registration-options", response_model=EventRegistrationOptions)
async def get_event_registration_options(
    event_id: int,
    service: Annotated[EventRegistrationOptionsService, Depends(get_event_registration_options_service)],
) -> EventRegistrationOptions:
    return await service.get_options(event_id)


@router.put("/{event_id}/registration-options", response_model=EventRegistrationOptions)
async def set_event_registration_options(
    event_id: int,
    person_id: Annotated[int, Depends(get_current_user)],
    payload: EventRegistrationOptionsUpdate,
    service: Annotated[EventRegistrationOptionsService, Depends(get_event_registration_options_service)],
) -> EventRegistrationOptions:
    await service.ensure_organizer(person_id)
    return await service.set_event_options(event_id, payload)
