from typing import Annotated

from fastapi import APIRouter, Depends

from app.adapters.api.dependencies import get_current_user, get_event_registration_options_service
from app.schemas import EventRegistrationOptions
from app.services.event_registration_options import EventRegistrationOptionsService

router = APIRouter(tags=["event-registration-options"])


@router.get("/", response_model=EventRegistrationOptions)
async def get_event_registration_options(
    person_id: Annotated[int, Depends(get_current_user)],
    service: Annotated[EventRegistrationOptionsService, Depends(get_event_registration_options_service)],
) -> EventRegistrationOptions:
    await service.ensure_organizer(person_id)
    return await service.get_options()
