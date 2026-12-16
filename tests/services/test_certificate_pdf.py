from datetime import date

import pytest
from reportlab.pdfbase.pdfmetrics import stringWidth

from app.models import CertificatePublication, CertificateResult
from app.services.certificate_pdf import PALETTES, _fit, _fonts, render_certificate


@pytest.mark.parametrize("template", PALETTES)
@pytest.mark.parametrize("place", [None, 1, 2, 3])
def test_repeatable_pdf(template, place):
    publication = CertificatePublication(
        template=template,
        event_name="Конференция",
        event_date=date(2026, 12, 10),
        organization="Университет",
        venue="Москва",
        event_time="14:00",
    )
    result = CertificateResult(recipient="Александра Иванова", attended=True, place=place)
    pdf = render_certificate(publication, result)
    assert pdf.startswith(b"%PDF-")
    assert pdf == render_certificate(publication, result)
    assert pdf != render_certificate(publication, result, preview=True)


def test_frames_and_jury_are_visible_in_prize_pdf():
    publication = CertificatePublication(
        template="violet",
        event_name="Конференция",
        event_date=date(2026, 12, 10),
        organization="Университет",
        venue="Москва",
        event_time="14:00",
    )
    result = CertificateResult(recipient="Александра Иванова", attended=True, place=1)
    legacy = render_certificate(publication, result)
    result.jury_name = "Иван Иванович Иванов"
    assert legacy != render_certificate(publication, result)
    frames = set()
    for frame in ("classic", "ornate", "minimal", "none"):
        publication.frame = frame
        frames.add(render_certificate(publication, result))
    assert len(frames) == 4
    result.place = None
    participation = render_certificate(publication, result)
    result.jury_name = None
    assert participation == render_certificate(publication, result)


@pytest.mark.parametrize(("length", "height"), [(302, 86), (255, 85), (160, 51), (255, 48)])
def test_long_unbroken_text_fits(length, height):
    font = _fonts()[1]
    text = "Ш" * length
    size, lines = _fit(text, font, 33, 695, height)
    assert "".join(lines) == text
    assert len(lines) * size * 1.25 <= height
    assert all(stringWidth(line, font, size) <= 695 for line in lines)
