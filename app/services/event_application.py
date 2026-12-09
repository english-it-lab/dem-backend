from datetime import datetime

from fastapi import HTTPException, status

from app.models import EventApplication
from app.repositories.event import EventRepository
from app.repositories.event_application import EventApplicationRepository
from app.repositories.event_registration_options import EventRegistrationOptionsRepository
from app.repositories.participant import ParticipantRepository
from app.schemas import EventApplicationCreate, EventParticipationItem, EventParticipationType
from app.services.event_registration_options import EventRegistrationOptionsService


class EventApplicationService:
    """Business logic for event applications."""

    def __init__(
        self,
        application_repository: EventApplicationRepository,
        event_repository: EventRepository,
        participant_repository: ParticipantRepository,
        registration_options_repository: EventRegistrationOptionsRepository | None = None,
    ) -> None:
        self._application_repository = application_repository
        self._event_repository = event_repository
        self._participant_repository = participant_repository
        self._registration_options_repository = registration_options_repository

    async def create_application(
        self, event_id: int, person_id: int, payload: EventApplicationCreate
    ) -> EventApplication:
        if not await self._event_repository.exists_by_id(event_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Мероприятие не найдено")
        if self._registration_options_repository is not None:
            options_service = EventRegistrationOptionsService(
                self._registration_options_repository,
                self._event_repository,
            )
            await options_service.validate_application_options(event_id, payload.faculty_id, payload.course_id)
        return await self._application_repository.create(event_id, person_id, payload)

    async def list_my_participations(self, person_id: int) -> list[EventParticipationItem]:
        """List the user's applications and participants, deduplicated by event.

        A participant is preferred over an application for the same event.
        """
        applications = await self._application_repository.list_by_person(person_id)
        participants = await self._participant_repository.list_by_person_with_events(person_id)

        covered_event_ids = {link.event_id for participant in participants for link in participant.section.event_links}

        items = [self._participant_to_item(participant) for participant in participants]

        for application in applications:
            if application.event_id in covered_event_ids:
                continue
            items.append(
                EventParticipationItem(
                    id=application.id,
                    type=EventParticipationType.APPLICATION,
                    event_id=application.event_id,
                    event_name=application.event_name,
                    presentation_topic=application.presentation_topic,
                    presentation_section=application.presentation_section,
                    english_level=application.english_level,
                    needs_translator=application.needs_translator,
                    created_at=application.created_at,
                )
            )

        items.sort(key=lambda item: item.created_at or datetime.min, reverse=True)
        return items

    def _participant_to_item(self, participant) -> EventParticipationItem:
        first_event = participant.section.event_links[0].event if participant.section.event_links else None
        return EventParticipationItem(
            id=participant.id,
            type=EventParticipationType.PARTICIPANT,
            event_id=first_event.id if first_event else None,
            event_name=first_event.name if first_event else None,
            presentation_topic=participant.presentation_topic,
            presentation_section=participant.section.name if participant.section else None,
            needs_translator=participant.is_translator_participant,
        )
