from functools import lru_cache
from io import BytesIO
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from app.models import CertificatePublication, CertificateResult

# Landscape A4 and the first three palettes follow gramota-app.
PALETTES = {
    "classic": ("#fffdf6", "#8b6914", "#b8860b"),
    "azure": ("#f7fbff", "#1e4d8c", "#5b8fc7"),
    "emerald": ("#f6fbf7", "#1f6b4a", "#3d9b6e"),
    "imperial": ("#fff8f6", "#7a1f2b", "#aa8146"),
    "wine": ("#fff7f9", "#6b2140", "#a84d6d"),
    "graphite": ("#f7f8fa", "#404b5c", "#8a94a6"),
    "violet": ("#faf7ff", "#513389", "#9377c9"),
}


def _draw_frame(pdf: Canvas, width: float, height: float, frame: str, ink: str, accent: str) -> None:
    if frame == "none":
        return

    def outline(margin: float, weight: float, color: str) -> None:
        pdf.setStrokeColor(HexColor(color))
        pdf.setLineWidth(weight)
        pdf.rect(margin, margin, width - 2 * margin, height - 2 * margin)

    if frame == "minimal":
        outline(24, 1.25, ink)
        return

    outline(21, 3, ink)
    outline(29, 0.8, accent)
    pdf.setFillColor(HexColor(accent))
    for x, sx in ((29, 1), (width - 29, -1)):
        for y, sy in ((29, 1), (height - 29, -1)):
            pdf.saveState()
            pdf.translate(x, y)
            if frame == "ornate":
                pdf.scale(sx, sy)
                pdf.setLineWidth(1.2)
                pdf.line(4, 4, 40, 4)
                pdf.line(4, 4, 4, 40)
                pdf.bezier(4, 26, 12, 26, 26, 12, 26, 4)
                pdf.circle(10, 10, 2.3, stroke=0, fill=1)
            else:
                pdf.rotate(45)
                pdf.rect(-6, -6, 12, 12, fill=1, stroke=0)
            pdf.restoreState()
    if frame == "ornate":
        pdf.setDash(2, 3)
        outline(35, 0.6, accent)
        pdf.setDash()


@lru_cache
def _fonts() -> tuple[str, str]:
    for directory, normal, bold in (
        ("/usr/share/fonts/truetype/dejavu", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
        ("/usr/share/fonts/ttf/dejavu", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
        ("C:/Windows/Fonts", "arial.ttf", "arialbd.ttf"),
        ("/System/Library/Fonts/Supplemental", "Arial.ttf", "Arial Bold.ttf"),
    ):
        if all((Path(directory) / filename).is_file() for filename in (normal, bold)):
            for name, filename in (("Certificate", normal), ("CertificateBold", bold)):
                pdfmetrics.registerFont(TTFont(name, str(Path(directory) / filename)))
            return "Certificate", "CertificateBold"
    raise RuntimeError("Install DejaVu Sans or Arial to render Cyrillic certificates")


def _fit(text: str, font: str, size: int, width: float, height: float) -> tuple[int, list[str]]:
    """Wrap at words, then split oversized tokens. Never draw outside the assigned band."""
    words = " ".join(text.split())
    for pt in range(size, 3, -1):
        lines = []
        for line in simpleSplit(words, font, pt, width):
            part = ""
            for char in line:
                if pdfmetrics.stringWidth(part + char, font, pt) > width:
                    lines.append(part)
                    part = ""
                part += char
            lines.append(part)
        if len(lines) * pt * 1.25 <= height:
            return pt, lines
    raise ValueError("Текст не помещается на сертификате")


def render_certificate(
    publication: CertificatePublication, result: CertificateResult, *, preview: bool = False
) -> bytes:
    normal, bold = _fonts()
    buffer = BytesIO()
    width, height = landscape(A4)
    pdf = Canvas(buffer, pagesize=(width, height), invariant=1)
    pdf.setTitle("Сертификат")
    paper, ink, accent = PALETTES[publication.template]
    pdf.setFillColor(HexColor(paper))
    pdf.rect(0, 0, width, height, stroke=0, fill=1)
    frame = publication.frame or "classic"
    _draw_frame(pdf, width, height, frame, ink, accent)

    def block(text: str, y: float, band: int, size: int, font: str = normal, color: str = "#20334a"):
        pt, lines = _fit(text, font, size, width - 145, band)
        pdf.setFillColor(HexColor(color))
        pdf.setFont(font, pt)
        baseline = y + (len(lines) - 1) * pt * 0.625 - pt * 0.33
        for i, line in enumerate(lines):
            pdf.drawCentredString(width / 2, baseline - i * pt * 1.25, line)

    block(publication.organization, 524, 51, 15, bold, ink)
    block("СЕРТИФИКАТ", 448, 78, 56, bold, ink)
    block("Настоящим подтверждается, что", 391, 26, 15)
    block(result.recipient, 331, 86, 33, bold)
    achievement = (
        "принял(а) участие в мероприятии"
        if result.place is None
        else f"занял(а) {result.place}-е место на мероприятии"
    )
    block(achievement, 262, 38, 20, bold, ink)
    block(publication.event_name, 193, 85, 24, bold)
    pdf.setStrokeColor(HexColor(accent))
    pdf.line(width / 2 - 66, 140, width / 2 + 66, 140)
    block(
        "  ·  ".join(filter(None, (publication.event_date.strftime("%d.%m.%Y"), publication.event_time))),
        118,
        26,
        15,
        bold,
        ink,
    )
    if result.place is not None and result.jury_name:
        block(publication.venue, 89, 30, 13)
        block(f"Член жюри: {result.jury_name}", 56, 32, 13, bold, ink)
    else:
        block(publication.venue, 78, 48, 13)
    if preview:
        pdf.translate(width / 2, height / 2)
        pdf.rotate(25)
        pdf.setFillColor(HexColor(ink))
        pdf.setFillAlpha(0.16)
        pdf.setFont(bold, 82)
        pdf.drawCentredString(0, -28, "ОБРАЗЕЦ")
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
