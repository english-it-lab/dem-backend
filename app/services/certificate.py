from datetime import date

from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from app.models import CertificatePublication, CertificateResult, Event
from app.repositories.certificate import CertificateRepository
from app.schemas import (
    CertificateDashboard,
    CertificateEvent,
    CertificateJuror,
    CertificateMember,
    CertificatePreview,
    CertificatePublish,
    CertificateRoster,
    CertificateSettings,
    CertificateStatus,
)
from app.services.certificate_pdf import render_certificate


def _event(event: Event, publication: CertificatePublication | None) -> CertificateEvent:
    return CertificateEvent(
        event_id=event.id,
        event_name=publication.event_name if publication else (event.name or f"Мероприятие №{event.id}"),
        event_date=publication.event_date if publication else event.event_date,
        published_at=publication.published_at if publication else None,
    )


def _reason(publication, result) -> str | None:
    if not publication:
        return "Организатор ещё не подтвердил итоги мероприятия."
    if not result:
        return "Вас нет в итоговом списке. Обратитесь к организатору."
    if not result.attended:
        return "Организатор отметил отсутствие. Сертификат выдают только участникам мероприятия."
    return None


def _jury_name(jurors: dict[int, str], place: int | None, jury_id: int | None) -> str | None:
    if place is None:
        if jury_id is not None:
            raise HTTPException(422, "Члена жюри указывают только для призового места.")
        return None
    if jury_id is None:
        raise HTTPException(422, "Выберите члена жюри для каждого призёра.")
    if jury_id not in jurors:
        raise HTTPException(422, "Выбранный член жюри не назначен на это мероприятие.")
    return jurors[jury_id]


class CertificateService:
    def __init__(self, repository: CertificateRepository):
        self.repository = repository

    async def dashboard(self, person_id: int) -> CertificateDashboard:
        return CertificateDashboard(
            documents=[
                CertificateStatus(
                    **_event(event, publication).model_dump(),
                    reason=_reason(publication, result),
                    place=result.place if result and result.attended else None,
                    jury_name=result.jury_name if result and result.attended else None,
                )
                for event, publication, result in await self.repository.my_documents(person_id)
            ],
            managed_events=[
                _event(event, publication) for event, publication in await self.repository.managed_events(person_id)
            ],
        )

    async def download(self, event_id: int, person_id: int) -> bytes:
        record = await self.repository.owned_result(event_id, person_id)
        if not record:
            raise HTTPException(404, "Сертификат не найден.")
        publication, result = record
        if reason := _reason(publication, result):
            raise HTTPException(403, reason)
        return await run_in_threadpool(render_certificate, publication, result)

    async def roster(self, event_id: int, person_id: int) -> CertificateRoster:
        event = await self.repository.managed_event(event_id, person_id)
        if not event:
            raise HTTPException(404, "Мероприятие организатора не найдено.")
        publication = await self.repository.publication(event_id)
        info = _event(event, publication).model_dump()
        if publication:
            return CertificateRoster(
                **info,
                **CertificateSettings.model_validate(publication, from_attributes=True).model_dump(),
                members=[CertificateMember.model_validate(r, from_attributes=True) for r in publication.results],
            )
        venue = event.venue
        address = ", ".join(filter(None, (venue.city, venue.street, venue.building))) if venue else ""
        members = [
            CertificateMember(
                person_id=person.id,
                recipient=" ".join(filter(None, (person.last_name, person.first_name, person.middle_name))).strip(),
            )
            for person in await self.repository.roster(event_id)
        ]
        jurors = []
        for jury_id, *parts in await self.repository.jurors(event_id):
            name = " ".join(part.strip() for part in parts if part and part.strip())
            if name:
                jurors.append(CertificateJuror(id=jury_id, name=name))
        return CertificateRoster(**info, venue=address, members=members, jurors=jurors)

    @staticmethod
    def _publication(
        roster: CertificateRoster, person_id: int, settings: CertificateSettings
    ) -> CertificatePublication:
        if roster.published_at:
            raise HTTPException(409, "Итоги уже подтверждены.")
        if not roster.event_date:
            raise HTTPException(422, "Сначала укажите дату мероприятия.")
        return CertificatePublication(
            event_id=roster.event_id,
            event_name=roster.event_name,
            event_date=roster.event_date,
            published_by=person_id,
            **settings.model_dump(include=set(CertificateSettings.model_fields)),
        )

    async def preview(self, event_id: int, person_id: int, payload: CertificatePreview) -> bytes:
        roster = await self.roster(event_id, person_id)
        publication = self._publication(roster, person_id, payload)
        member = next((m for m in roster.members if m.person_id == payload.person_id), None)
        if not member or not member.recipient:
            raise HTTPException(422, "Выберите участника с заполненным ФИО.")
        jurors = {juror.id: juror.name for juror in roster.jurors}
        jury_name = _jury_name(jurors, payload.place, payload.jury_id)
        result = CertificateResult(recipient=member.recipient, place=payload.place, attended=True, jury_name=jury_name)
        return await run_in_threadpool(render_certificate, publication, result, preview=True)

    async def publish(self, event_id: int, person_id: int, payload: CertificatePublish) -> None:
        async with self.repository.publication_transaction():
            roster = await self.roster(event_id, person_id)
            publication = self._publication(roster, person_id, payload)
            if publication.event_date > date.today():
                raise HTTPException(422, "Подтвердить итоги можно только в день мероприятия или позже.")
            members = {m.person_id: m.recipient for m in roster.members}
            decisions = {d.person_id: d for d in payload.decisions}
            if len(decisions) != len(payload.decisions) or members.keys() != decisions.keys():
                raise HTTPException(409, "Список участников изменился. Обновите страницу и проверьте отметки.")
            for key, decision in decisions.items():
                if decision.place is not None and not decision.attended:
                    raise HTTPException(422, "Нельзя присудить место отсутствовавшему.")
                if decision.attended and not members[key]:
                    raise HTTPException(422, "Для всех присутствовавших нужно заполнить ФИО в профиле.")
            places = {d.place for d in decisions.values() if d.place is not None}
            missing = [f"{place}-е" for place in range(1, max(places, default=0)) if place not in places]
            if missing:
                noun = "место" if len(missing) == 1 else "места"
                raise HTTPException(422, f"Призовые места должны идти подряд. Укажите {' и '.join(missing)} {noun}.")
            jurors = {juror.id: juror.name for juror in roster.jurors}
            publication.results = [
                CertificateResult(
                    event_id=event_id,
                    recipient=members[decision.person_id],
                    person_id=decision.person_id,
                    attended=decision.attended,
                    place=decision.place,
                    jury_name=_jury_name(jurors, decision.place, decision.jury_id),
                )
                for decision in decisions.values()
            ]
            if not await self.repository.publish(publication):
                raise HTTPException(409, "Итоги уже подтверждены.")
