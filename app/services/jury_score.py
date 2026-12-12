from fastapi import HTTPException, status

from app.models import Jury, JuryScore
from app.repositories.jury import JuryRepository
from app.repositories.jury_score import JuryScoreRepository
from app.repositories.organizer import OrganizerRepository
from app.repositories.participant import ParticipantRepository
from app.repositories.section_jury import SectionJuryRepository
from app.schemas import JuryScoreCreate, JuryScoreRead, JuryScoreUpdate, ParticipantScoreSummary


class JuryScoreService:
    """Business logic for jury score operations."""

    def __init__(
        self,
        jury_score_repository: JuryScoreRepository,
        participant_repository: ParticipantRepository,
        jury_repository: JuryRepository,
        section_jury_repository: SectionJuryRepository,
        organizer_repository: OrganizerRepository,
    ) -> None:
        self._score_repo = jury_score_repository
        self._participant_repo = participant_repository
        self._jury_repo = jury_repository
        self._section_jury_repo = section_jury_repository
        self._organizer_repo = organizer_repository

    async def _require_jury_by_person(self, person_id: int) -> Jury:
        """Resolve authenticated person to a jury member or raise 403."""
        jury = await self._jury_repo.get_jury_by_person_id(person_id)
        if jury is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only jury members can perform this action",
            )
        return jury

    async def _require_jury_or_organizer(self, person_id: int) -> None:
        """Ensure the authenticated user is a jury member or an organizer."""
        is_jury = await self._jury_repo.get_jury_by_person_id(person_id) is not None
        is_organizer = await self._organizer_repo.exists_by_person_id(person_id)
        if not (is_jury or is_organizer):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only jury members or organizers can access participant scores",
            )

    async def _require_score_modify_access(self, jury: Jury, participant_id: int, score: JuryScore) -> None:
        """Ensure jury is assigned to participant's section and owns the score or is chairman."""
        participant = await self._participant_repo.get_participant_by_id(participant_id)
        if participant is not None and participant.section_id is not None:
            is_assigned = await self._section_jury_repo.is_jury_assigned_to_section(
                jury_id=jury.id,
                section_id=participant.section_id,
            )
            if not is_assigned:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Jury member {jury.id} is not assigned to section {participant.section_id}",
                )

        if score.jury_id != jury.id and not jury.is_chairman:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the score author or section chairman can modify this score",
            )

    async def list_scores_for_participant(self, participant_id: int, person_id: int) -> ParticipantScoreSummary:
        """
        Retrieve all scores for a participant with calculated average.

        Args:
            participant_id: ID of the participant
            person_id: ID of the authenticated user

        Returns:
            ParticipantScoreSummary with scores and average

        Raises:
            HTTPException: 403 if forbidden, 404 if participant not found
        """
        await self._require_jury_or_organizer(person_id)

        # Validate participant exists
        participant = await self._participant_repo.get_participant_by_id(participant_id)
        if participant is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Participant with id {participant_id} not found",
            )

        # Get all scores for this participant
        scores = await self._score_repo.list_scores_by_participant(participant_id)
        score_reads = [JuryScoreRead.model_validate(s) for s in scores]

        # Calculate average
        average = ParticipantScoreSummary.calculate_average(score_reads)

        return ParticipantScoreSummary(participant_id=participant_id, scores=score_reads, average_score=average)

    async def get_score_by_id(self, participant_id: int, score_id: int, person_id: int) -> JuryScore | None:
        """
        Retrieve a specific jury score.

        Args:
            participant_id: ID of the participant (for validation)
            score_id: ID of the score
            person_id: ID of the authenticated user

        Returns:
            JuryScore instance or None if not found or doesn't belong to participant
        """
        await self._require_jury_or_organizer(person_id)

        score = await self._score_repo.get_score_by_id(score_id)

        # Verify the score belongs to the specified participant
        if score is not None and score.participant_id != participant_id:
            return None

        return score

    async def create_score(self, participant_id: int, payload: JuryScoreCreate, person_id: int) -> JuryScore:
        """
        Create a new jury score with comprehensive validations.

        Validations:
        1. Authenticated user must be a jury member and match payload.jury_id (if provided)
        2. Participant must exist and be assigned to a section
        3. Jury member must be assigned to participant's section
        4. No duplicate scoring (jury_id + participant_id must be unique)
        5. Score range validation (0-4) handled by schema validators

        Raises:
            HTTPException: 403 if forbidden, 404 for missing entities, 422 for validation failures
        """
        jury = await self._require_jury_by_person(person_id)
        if payload.jury_id is not None and payload.jury_id != jury.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot create score on behalf of another jury member",
            )
        payload.jury_id = jury.id

        # Ensure participant_id from payload matches URL
        if payload.participant_id is not None and payload.participant_id != participant_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Participant ID in payload does not match URL parameter",
            )

        # Set participant_id from URL
        payload.participant_id = participant_id

        # 1. Validate participant exists and get their section
        participant = await self._participant_repo.get_participant_by_id(participant_id)
        if participant is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Participant with id {participant_id} not found",
            )

        if participant.section_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Participant {participant_id} is not assigned to any section",
            )

        # 2. Validate jury is assigned to participant's section
        is_assigned = await self._section_jury_repo.is_jury_assigned_to_section(
            jury_id=jury.id, section_id=participant.section_id
        )
        if not is_assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Jury member {jury.id} is not assigned to section {participant.section_id}",
            )

        # 3. Check for duplicate scoring (uniqueness constraint)
        existing_score = await self._score_repo.get_score_by_jury_and_participant(
            jury_id=jury.id, participant_id=participant_id
        )
        if existing_score is not None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Jury member {jury.id} has already scored participant {participant_id}. "
                f"Use PATCH to update existing score (id: {existing_score.id})",
            )

        # All validations passed, create the score
        return await self._score_repo.create_score(payload)

    async def update_score(
        self, participant_id: int, score_id: int, payload: JuryScoreUpdate, person_id: int
    ) -> JuryScore | None:
        """
        Update an existing jury score and create audit trail.
        """
        is_organizer = await self._organizer_repo.exists_by_person_id(person_id)
        jury = await self._jury_repo.get_jury_by_person_id(person_id)
        if not is_organizer and jury is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only jury members or organizers can perform this action",
            )

        score = await self._score_repo.get_score_by_id(score_id)
        if score is None:
            return None

        # Verify the score belongs to the specified participant
        if score.participant_id != participant_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Score {score_id} does not belong to participant {participant_id}",
            )

        if not is_organizer:
            assert jury is not None
            await self._require_score_modify_access(jury, participant_id, score)

        # Update the score
        updated_score = await self._score_repo.update_score(score, payload)

        # Create audit trail entry
        await self._score_repo.create_score_change(
            jury_score_id=updated_score.id,
            jury_id=jury.id if jury is not None else None,
        )

        return updated_score

    async def delete_score(self, participant_id: int, score_id: int, person_id: int) -> bool:
        """
        Delete a jury score.
        """
        is_organizer = await self._organizer_repo.exists_by_person_id(person_id)
        jury = await self._jury_repo.get_jury_by_person_id(person_id)
        if not is_organizer and jury is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only jury members or organizers can perform this action",
            )

        score = await self._score_repo.get_score_by_id(score_id)
        if score is None:
            return False

        # Verify the score belongs to the specified participant
        if score.participant_id != participant_id:
            return False

        if not is_organizer:
            assert jury is not None
            await self._require_score_modify_access(jury, participant_id, score)

        await self._score_repo.delete_score(score)
        return True
