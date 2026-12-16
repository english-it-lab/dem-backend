from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.adapters.api.dependencies import get_certificate_service, get_current_user
from app.schemas import CertificateDashboard, CertificatePreview, CertificatePublish, CertificateRoster
from app.services.certificate import CertificateService

router = APIRouter(tags=["certificates"])
User = Annotated[int, Depends(get_current_user)]
Service = Annotated[CertificateService, Depends(get_certificate_service)]
PDF = {200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}}


def _pdf(data: bytes, filename: str) -> Response:
    return Response(
        data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/me")
async def dashboard(person_id: User, service: Service, response: Response) -> CertificateDashboard:
    response.headers["Cache-Control"] = "private, no-store"
    return await service.dashboard(person_id)


@router.get("/{event_id}/download", response_class=Response, responses=PDF)
async def download(event_id: int, person_id: User, service: Service) -> Response:
    return _pdf(await service.download(event_id, person_id), f"certificate-{event_id}")


@router.get("/{event_id}/roster")
async def roster(event_id: int, person_id: User, service: Service, response: Response) -> CertificateRoster:
    response.headers["Cache-Control"] = "private, no-store"
    return await service.roster(event_id, person_id)


@router.post("/{event_id}/preview", response_class=Response, responses=PDF)
async def preview(event_id: int, payload: CertificatePreview, person_id: User, service: Service) -> Response:
    return _pdf(await service.preview(event_id, person_id, payload), "preview")


@router.post("/{event_id}/publish", status_code=204)
async def publish(event_id: int, payload: CertificatePublish, person_id: User, service: Service) -> None:
    await service.publish(event_id, person_id, payload)
