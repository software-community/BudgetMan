import io
import os
from pathlib import Path
from typing import Dict, List, Optional
from urllib import error, parse, request
from xml.sax.saxutils import quoteattr

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


PAGE_WIDTH, PAGE_HEIGHT = A4
BASE_DIR = Path(__file__).resolve().parent.parent
BOST_LOGO_PATH = "/static/bost.png"


def _currency_prefix(items: List[Dict]) -> str:
    for item in items:
        url = str(item.get("url", "")).lower()
        if "amazon.in" in url or "robu" in url or "robocraze" in url:
            return "Rs. "
        if "amazon.co.uk" in url:
            return "GBP "
        if any(domain in url for domain in ["amazon.de", "amazon.fr", "conrad"]):
            return "EUR "
    return "USD "


def _money(prefix: str, value: float) -> str:
    return f"{prefix}{value:,.2f}"


def _coerce_float(value) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _coerce_int(value, fallback: int = 1) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def _resolve_image_bytes(image_ref: str) -> Optional[bytes]:
    if not image_ref:
        return None

    parsed = parse.urlparse(image_ref)
    local_path = None

    if parsed.scheme in {"http", "https"}:
        if parsed.path.startswith("/static/"):
            local_path = BASE_DIR / parsed.path.lstrip("/")
        else:
            try:
                with request.urlopen(image_ref, timeout=4.0) as response:
                    if response.status != 200:
                        return None
                    return response.read()
            except (error.URLError, TimeoutError, ValueError):
                return None
    elif image_ref.startswith("/"):
        local_path = BASE_DIR / image_ref.lstrip("/")
    else:
        possible_path = Path(image_ref)
        if possible_path.is_absolute():
            local_path = possible_path
        else:
            local_path = BASE_DIR / image_ref

    if local_path and local_path.exists():
        try:
            return local_path.read_bytes()
        except OSError:
            return None

    return None


def _fit_image(image: Image, max_width: float, max_height: float) -> Image:
    width = float(getattr(image, "imageWidth", 0) or 0)
    height = float(getattr(image, "imageHeight", 0) or 0)

    if width <= 0 or height <= 0:
        image.drawWidth = max_width
        image.drawHeight = max_height
        return image

    scale = min(max_width / width, max_height / height, 1.0)
    image.drawWidth = width * scale
    image.drawHeight = height * scale
    return image


def _load_logo(image_ref: str, max_width_cm: float, max_height_cm: float):
    raw = _resolve_image_bytes(image_ref)
    if not raw:
        return Spacer(1, max_height_cm * cm)

    try:
        stream = io.BytesIO(raw)
        logo = _fit_image(Image(stream), max_width_cm * cm, max_height_cm * cm)
        logo.hAlign = "CENTER"
        return logo
    except (OSError, TypeError, ValueError):
        return Spacer(1, max_height_cm * cm)


def _draw_page_background(canvas, _doc):
    canvas.saveState()
    canvas.setFillColor(colors.white)
    canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)
    canvas.restoreState()


def _officer_block(title: str, officer: Dict, heading_style: ParagraphStyle, body_style: ParagraphStyle):
    lines = [
        f"<u><b>{title}</b></u>",
        str(officer.get("name") or "").strip(),
        str(officer.get("roll_no") or officer.get("entry_number") or officer.get("entry_no") or "").strip(),
        str(officer.get("phone") or officer.get("phone_number") or officer.get("contact") or "").strip(),
    ]
    lines = [line for line in lines if line]
    body = Paragraph("<br/>".join(lines) if lines else "-", body_style)

    box = Table([[body]], colWidths=[5.4 * cm], rowHeights=[2.2 * cm])
    box.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 1.0, colors.black),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F7F7F7")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )

    return [box]


def _build_cover_page(story: List, styles, club_profile: Dict):
    center_logo_ref = str(club_profile.get("club_logo_url") or "")
    left_logo_ref = BOST_LOGO_PATH
    right_logo_ref = BOST_LOGO_PATH
    left_logo = _load_logo(left_logo_ref, 2.8, 2.8)
    center_logo = _load_logo(center_logo_ref, 4.5, 4.5)
    right_logo = _load_logo(right_logo_ref, 2.8, 2.8)

    logo_table = Table([[left_logo, center_logo, right_logo]], colWidths=[4.5 * cm, 7.0 * cm, 4.5 * cm])
    logo_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )

    club_name = str(club_profile.get("club_name") or "Club Name").strip()
    details = "Under the Board of Science & Technology \nIndian Institute of Technology (IIT) Ropar"
    if isinstance(details, str):
        details = [line.strip() for line in details.splitlines() if line.strip()]
    detail_text = "<br/>".join(str(line) for line in details if str(line).strip())
    project_title = str(club_profile.get("project_title") or "Project").strip()

    cover_title = ParagraphStyle(
        "CoverTitle",
        parent=styles["Heading1"],
        alignment=1,
        fontSize=20,
        spaceAfter=8,
        textColor=colors.black,
    )
    cover_subtitle = ParagraphStyle(
        "CoverSubtitle",
        parent=styles["Normal"],
        alignment=1,
        fontSize=10.5,
        leading=14,
        textColor=colors.black,
    )
    project_style = ParagraphStyle(
        "ProjectTitle",
        parent=styles["Heading2"],
        alignment=1,
        fontSize=22,
        spaceBefore=12,
        spaceAfter=16,
        textColor=colors.black,
    )
    officer_heading = ParagraphStyle(
        "OfficerHeading",
        parent=styles["Normal"],
        fontSize=11,
        leading=13,
        textColor=colors.black,
    )
    officer_body = ParagraphStyle(
        "OfficerBody",
        parent=styles["Normal"],
        fontSize=10,
        leading=13,
        textColor=colors.black,
    )

    secretary = club_profile.get("secretary", {}) if isinstance(club_profile.get("secretary"), dict) else {}
    representative = club_profile.get("representative", {}) if isinstance(club_profile.get("representative"), dict) else {}

    left_block = _officer_block(
        str(secretary.get("title") or "Club Secretary"), secretary, officer_heading, officer_body
    )
    right_block = _officer_block(
        str(representative.get("title") or "Club Representative"), representative, officer_heading, officer_body
    )

    officers_table = Table([[left_block, right_block]], colWidths=[8.0 * cm, 8.0 * cm])
    officers_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )

    story.append(Spacer(1, 1.2 * cm))
    story.append(logo_table)
    story.append(Spacer(1, 1.0 * cm))
    story.append(Paragraph(club_name, cover_title))
    story.append(Spacer(1, 1.0 * cm))
    if detail_text:
        story.append(Paragraph(detail_text, cover_subtitle))
        story.append(Spacer(1, 1.0 * cm))
    story.append(Paragraph(project_title, project_style))
    story.append(Spacer(1, 1.0 * cm))
    story.append(officers_table)
    story.append(PageBreak())


def _build_budget_section(story: List, items: List[Dict], styles, currency_prefix: str):
    section_heading = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading1"],
        fontSize=24,
        textColor=colors.black,
        spaceAfter=8,
    )

    story.append(Paragraph("Components", section_heading))
    story.append(Spacer(1, 1.0 * cm))

    table_data: List[List] = [["S.No", "Item", "Cost per Item", "Quantity", "Total Cost", "Link"]]
    grand_total = 0.0

    for row_index, item in enumerate(items, start=1):
        qty = _coerce_int(item.get("quantity"), fallback=1)
        price = _coerce_float(item.get("price"))
        subtotal = (price * qty) if price is not None else None

        if subtotal is not None:
            grand_total += subtotal

        url = str(item.get("url") or "").strip()
        link_cell = (
            Paragraph(
                f'<link href={quoteattr(url)}><u><font color="#1155CC">link</font></u></link>',
                styles["Normal"],
            )
            if url
            else "-"
        )

        table_data.append(
            [
                str(row_index),
                str(item.get("name") or ""),
                f"{price:,.2f}" if price is not None else "-",
                str(qty),
                f"{subtotal:,.2f}" if subtotal is not None else "-",
                link_cell,
            ]
        )

    table_data.append(["", "TOTAL", "", "", _money(currency_prefix, grand_total), ""])

    section_table = Table(
        table_data,
        colWidths=[1.2 * cm, 6.5 * cm, 3.0 * cm, 2.2 * cm, 3.0 * cm, 2.0 * cm],
        repeatRows=1,
    )
    section_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.9, colors.black),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (0, -1), "CENTER"),
                ("ALIGN", (2, 1), (4, -1), "RIGHT"),
                ("ALIGN", (5, 1), (5, -1), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("FONTNAME", (1, -1), (4, -1), "Helvetica-Bold"),
                ("ALIGN", (1, -1), (1, -1), "RIGHT"),
            ]
        )
    )

    story.append(section_table)
    story.append(Spacer(1, 0.9 * cm))

    summary_style = ParagraphStyle(
        "TotalSummary",
        parent=styles["Heading2"],
        fontSize=15,
        leading=24,
        textColor=colors.black,
    )
    story.append(
        Paragraph(
            f"<b>Total Amount = {_money(currency_prefix, grand_total)}/-</b>",
            summary_style,
        )
    )


def _build_screenshot_annex(story: List, items: List[Dict], styles, currency_prefix: str, content_width: float):
    section_heading = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading1"],
        fontSize=24,
        textColor=colors.black,
        spaceAfter=8,
    )
    item_style = ParagraphStyle(
        "AnnexItem",
        parent=styles["Normal"],
        fontSize=11,
        leading=14,
        textColor=colors.black,
    )
    label_style = ParagraphStyle(
        "AnnexLabel",
        parent=styles["Normal"],
        fontSize=10,
        leading=12,
        textColor=colors.black,
    )

    first = True
    for idx, item in enumerate(items, start=1):
        story.append(PageBreak())
        if first:
            story.append(Paragraph("Detailed List of Components", section_heading))
            story.append(Spacer(1, 1.0 * cm))
            first = False

        qty = _coerce_int(item.get("quantity"), fallback=1)
        price = _coerce_float(item.get("price"))
        subtotal = (price * qty) if price is not None else None

        story.append(Paragraph(f"<b>{idx}. {str(item.get('name') or 'Unknown Item')}</b>", item_style))
        detail_rows = [
            ["Unit Price", _money(currency_prefix, price) if price is not None else "-"],
            ["Quantity", str(qty)],
            ["Total Price", _money(currency_prefix, subtotal) if subtotal is not None else "-"]
        ]
        detail_table = Table(detail_rows, colWidths=[3.2 * cm, content_width - (3.2 * cm)])
        detail_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.8, colors.black),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                    ("ALIGN", (0, 0), (0, -1), "LEFT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(Spacer(1, 0.15 * cm))
        story.append(detail_table)
        story.append(Spacer(1, 0.35 * cm))

        screenshot_path = item.get("screenshot_path")
        if screenshot_path and os.path.exists(screenshot_path):
            image = _fit_image(Image(screenshot_path), content_width, 10.0 * cm)
            image.hAlign = "CENTER"
            story.append(image)
        else:
            story.append(Paragraph("[No screenshot captured]", label_style))

        story.append(Spacer(1, 0.5 * cm))


def generate_pdf(
    items: List[Dict],
    output_path: str,
    club_profile: Optional[Dict] = None,
    project_name: Optional[str] = None,
):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=1.4 * cm,
        rightMargin=1.4 * cm,
        topMargin=1.4 * cm,
        bottomMargin=1.4 * cm,
        title="Proposed Budget",
    )

    styles = getSampleStyleSheet()
    profile = dict(club_profile or {})
    clean_project_name = str(project_name or "").strip()
    if clean_project_name:
        profile["project_title"] = clean_project_name

    story: List = []
    _build_cover_page(story, styles, profile)

    currency_prefix = _currency_prefix(items)
    _build_budget_section(story, items, styles, currency_prefix)
    _build_screenshot_annex(story, items, styles, currency_prefix, doc.width)

    doc.build(story, onFirstPage=_draw_page_background, onLaterPages=_draw_page_background)
