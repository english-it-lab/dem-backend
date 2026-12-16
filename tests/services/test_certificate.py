from contextlib import nullcontext
from datetime import date, timedelta
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.models import CertificatePublication, CertificateResult, Event, Person
from app.schemas import CertificatePreview, CertificatePublish
from app.services.certificate import CertificateService


@pytest.fixture
def repo():
    repo = AsyncMock()
    repo.managed_event.return_value = Event(id=1, name="Форум", event_date=date.today())
    repo.publication.return_value = None
    repo.roster.return_value = [Person(id=4, first_name="Анна", last_name="Петрова")]
    repo.jurors.return_value = [(7, "Иванов", "Иван", "Иванович"), (8, "", "", None)]
    repo.publication_transaction = nullcontext
    repo.publish.return_value = True
    return repo


def payload(**kwargs):
    return CertificatePublish(decisions=[{"person_id": 4, "attended": True, **kwargs}])


@pytest.mark.parametrize("place", [None, 1])
@pytest.mark.anyio
async def test_confirm_one_certificate(repo, place):
    service = CertificateService(repo)
    await service.publish(1, 9, payload(place=place, jury_id=7 if place else None))
    publication = repo.publish.await_args.args[0]
    assert publication.published_by == 9
    [result] = publication.results
    assert (result.person_id, result.recipient, result.place) == (4, "Петрова Анна", place)
    assert result.jury_name == ("Иванов Иван Иванович" if place else None)
    repo.owned_result.return_value = publication, result
    assert (await service.download(1, 4)).startswith(b"%PDF-")
    repo.owned_result.assert_awaited_once_with(1, 4)


@pytest.mark.parametrize(
    ("places", "missing"),
    [
        ([None, None], None),
        ([1, None], None),
        ([2, 1], None),
        ([3, 1, 2], None),
        ([1, 1, 2], None),
        ([2], "1-е место"),
        ([3], "1-е и 2-е места"),
        ([2, 3], "1-е место"),
        ([1, 3], "2-е место"),
        ([2, 2, None], "1-е место"),
    ],
)
@pytest.mark.anyio
async def test_prize_places_must_be_consecutive(repo, places, missing):
    people = [Person(id=i, first_name=f"Участник {i}") for i in range(1, len(places) + 1)]
    repo.roster.return_value = people
    data = CertificatePublish(
        decisions=[
            {"person_id": person.id, "attended": True, "place": place, "jury_id": 7 if place else None}
            for person, place in zip(people, places, strict=True)
        ]
    )
    service = CertificateService(repo)
    if missing:
        with pytest.raises(HTTPException) as error:
            await service.publish(1, 9, data)
        assert error.value.status_code == 422
        assert missing in error.value.detail
        repo.publish.assert_not_awaited()
    else:
        await service.publish(1, 9, data)
        repo.publish.assert_awaited_once()
        assert [r.place for r in repo.publish.await_args.args[0].results] == places


@pytest.mark.anyio
async def test_reject_wrong_organizer_or_invalid_roster(repo):
    service = CertificateService(repo)
    for data in (
        payload(attended=False, place=1),
        payload(person_id=6),
        CertificatePublish(decisions=payload().decisions * 2),
    ):
        with pytest.raises(HTTPException):
            await service.publish(1, 9, data)
    repo.managed_event.return_value.event_date = date.today() + timedelta(days=1)
    with pytest.raises(HTTPException):
        await service.publish(1, 9, payload())
    repo.managed_event.return_value = None
    with pytest.raises(HTTPException) as error:
        await service.publish(1, 8, payload())
    assert error.value.status_code == 404
    repo.publish.assert_not_awaited()


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("place", "jury_id", "message"),
    [
        (None, 7, "только для призового места"),
        (1, 999, "не назначен на это мероприятие"),
        (1, 8, "не назначен на это мероприятие"),
    ],
)
async def test_validate_juror_on_preview_and_publication(repo, place, jury_id, message):
    service = CertificateService(repo)
    preview = CertificatePreview(person_id=4, place=place, jury_id=jury_id)
    for request in (service.preview(1, 9, preview), service.publish(1, 9, payload(place=place, jury_id=jury_id))):
        with pytest.raises(HTTPException) as error:
            await request
        assert error.value.status_code == 422
        assert message in error.value.detail
    repo.publish.assert_not_awaited()


@pytest.mark.anyio
async def test_prize_can_be_previewed_and_issued_without_jury(repo):
    repo.jurors.return_value = []
    service = CertificateService(repo)
    preview = await service.preview(1, 9, CertificatePreview(person_id=4, place=1))
    assert preview.startswith(b"%PDF-")
    await service.publish(1, 9, payload(place=1))
    publication = repo.publish.await_args.args[0]
    [result] = publication.results
    assert result.place == 1 and result.jury_name is None
    repo.owned_result.return_value = publication, result
    assert (await service.download(1, 4)).startswith(b"%PDF-")


@pytest.mark.anyio
async def test_dashboard_and_unavailable_downloads(repo):
    service = CertificateService(repo)
    event = repo.managed_event.return_value
    publication = CertificatePublication(event_name=event.name, event_date=event.event_date)
    absent = CertificateResult(attended=False)
    repo.my_documents.return_value = [
        (event, None, None),
        (event, publication, absent),
        (event, publication, None),
        (event, publication, CertificateResult(attended=True, place=2)),
    ]
    repo.managed_events.return_value = []
    docs = (await service.dashboard(4)).documents
    assert all(d.reason for d in docs[:3])
    assert docs[3].reason is None and docs[3].place == 2
    for record, status in [(None, 404), ((publication, absent), 403)]:
        repo.owned_result.return_value = record
        with pytest.raises(HTTPException) as error:
            await service.download(1, 4)
        assert error.value.status_code == status


@pytest.fixture
def anyio_backend():
    return "asyncio"
