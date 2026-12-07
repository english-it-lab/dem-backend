from typing import Annotated

from fastapi import APIRouter, Depends

from app.adapters.api.dependencies import get_event_registration_options_service
from app.schemas import EventRegistrationOptions
from app.services.event_registration_options import EventRegistrationOptionsService

router = APIRouter(tags=["event-registration-options"])


@router.get("/", response_model=EventRegistrationOptions)
async def get_event_registration_options(
    service: Annotated[EventRegistrationOptionsService, Depends(get_event_registration_options_service)],
) -> EventRegistrationOptions:
    return await service.get_options()
