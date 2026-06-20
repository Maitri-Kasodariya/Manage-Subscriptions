from __future__ import annotations

from collections import Counter
from datetime import date, datetime
from io import BytesIO
import re
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db


router = APIRouter(prefix="/reports", tags=["reports"])

PAGE_SIZE = landscape(A4)
PAGE_WIDTH, PAGE_HEIGHT = PAGE_SIZE
LEFT_MARGIN = 28
RIGHT_MARGIN = 28
TOP_MARGIN = 24
BOTTOM_MARGIN = 22
ROW_HEIGHT = 24
MAX_ROWS_PER_PAGE = 16
DEFAULT_ABBL_LABELS = ["E", "G", "H", "M"]
SPECIAL_END_DATE_LABELS = {"LAST COPY", "1 COPY REMAIN", "2 COPY REMAIN"}


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    value_text = str(value).strip()
    if value_text.upper() == "NULL":
        return ""
    return value_text


def filename_slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "report"


def parse_date_value(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    value_text = clean_text(value)
    if not value_text:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(value_text[:19], fmt).date()
        except ValueError:
            continue
    return None


def format_report_date(value: date | None) -> str:
    if value is None:
        return ""
    return value.strftime("%d-%m-%Y")


def format_generated_date(value: date) -> str:
    return value.strftime("%d-%B-%Y")


def month_difference(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + (end.month - start.month)


def format_end_date(expiry_date: date | None, cutoff_date: date) -> str:
    if expiry_date is None:
        return ""
    if expiry_date == cutoff_date:
        return "LAST COPY"

    months = month_difference(cutoff_date, expiry_date)
    if months == 2:
        return "1 COPY REMAIN"
    if months == 4:
        return "2 COPY REMAIN"

    return format_report_date(expiry_date)


def subscription_sort_key(row: dict[str, Any]) -> tuple[int, Any]:
    subscription_no = clean_text(row.get("Subscription_No"))
    try:
        return (0, int(subscription_no))
    except ValueError:
        return (1, subscription_no)


def subscriber_name(row: dict[str, Any]) -> str:
    parts = [
        clean_text(row.get("Title")),
        clean_text(row.get("FName")),
        clean_text(row.get("MName")),
        clean_text(row.get("LName")),
    ]
    return " ".join(part for part in parts if part)


def contact_values(row: dict[str, Any]) -> tuple[str, str]:
    first = clean_text(row.get("PhoneNo"))
    second = clean_text(row.get("MobileNo"))
    if first and second:
        return first, second
    if first:
        return first, ""
    if second:
        return second, ""
    return "0", ""


def chunks(rows: list[dict[str, Any]], size: int) -> list[list[dict[str, Any]]]:
    if not rows:
        return [[]]
    return [rows[index : index + size] for index in range(0, len(rows), size)]


def load_centers(db: Session, delivered_from: str) -> list[dict[str, Any]]:
    rows = db.execute(
        text(
            """
            SELECT [Center], [DeliveredAt], [DeliveredFrom], [Transport]
            FROM [dbo].[CenterMaster]
            WHERE COALESCE([DeliveredFrom], '') LIKE :delivered_from
            ORDER BY [Center]
            """
        ),
        {"delivered_from": f"%{delivered_from}%"},
    ).mappings().all()
    return [dict(row) for row in rows]


def load_subscriptions_for_centers(
    db: Session,
    centers: list[dict[str, Any]],
    cutoff_date: date,
) -> list[dict[str, Any]]:
    rows = db.execute(
        text(
            """
            SELECT
                [Subscription_No],
                [Language],
                [Title],
                [FName],
                [MName],
                [LName],
                [Sub_ExpDate],
                [PhoneNo],
                [MobileNo],
                [AbbL],
                [Center]
            FROM [dbo].[Subscription_New]
            """
        )
    ).mappings().all()
    center_keys = {clean_text(center.get("Center")).lower() for center in centers if clean_text(center.get("Center"))}
    filtered_rows = []
    for row in rows:
        row_dict = dict(row)
        expiry_date = parse_date_value(row_dict.get("Sub_ExpDate"))
        subscription_center = clean_text(row_dict.get("Center")).lower()
        if expiry_date is None or expiry_date < cutoff_date:
            continue
        if subscription_center in center_keys:
            filtered_rows.append(row_dict)
            continue
        if any(center_key and center_key in subscription_center for center_key in center_keys):
            filtered_rows.append(row_dict)
    return sorted(filtered_rows, key=subscription_sort_key)


def group_subscriptions_by_center(
    centers: list[dict[str, Any]],
    subscriptions: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    exact_map: dict[str, list[dict[str, Any]]] = {}
    for row in subscriptions:
        center_key = clean_text(row.get("Center")).lower()
        exact_map.setdefault(center_key, []).append(row)

    grouped: dict[str, list[dict[str, Any]]] = {}
    for center in centers:
        center_name = clean_text(center.get("Center"))
        center_key = center_name.lower()
        rows = exact_map.get(center_key)
        if rows is None:
            rows = [row for row in subscriptions if center_key and center_key in clean_text(row.get("Center")).lower()]
        grouped[center_name] = rows
    return grouped


def draw_text(
    pdf: canvas.Canvas,
    x: float,
    y: float,
    text_value: str,
    size: int = 9,
    bold: bool = False,
    italic: bool = False,
    align: str = "left",
) -> None:
    font = "Times-Roman"
    if bold and italic:
        font = "Times-BoldItalic"
    elif bold:
        font = "Times-Bold"
    elif italic:
        font = "Times-Italic"
    pdf.setFont(font, size)
    if align == "center":
        pdf.drawCentredString(x, y, text_value)
    elif align == "right":
        pdf.drawRightString(x, y, text_value)
    else:
        pdf.drawString(x, y, text_value)


def draw_wrapped_text(
    pdf: canvas.Canvas,
    x: float,
    y: float,
    text_value: str,
    max_width: float,
    size: int = 8,
    bold: bool = False,
    max_lines: int = 2,
) -> None:
    words = clean_text(text_value).split()
    lines: list[str] = []
    current = ""
    font = "Times-Bold" if bold else "Times-Roman"
    for word in words:
        candidate = f"{current} {word}".strip()
        if pdf.stringWidth(candidate, font, size) <= max_width:
            current = candidate
            continue
        if current:
            lines.append(current)
        current = word
        if len(lines) == max_lines - 1:
            break
    if current and len(lines) < max_lines:
        lines.append(current)

    for index, line in enumerate(lines[:max_lines]):
        draw_text(pdf, x, y - (index * 9), line, size=size, bold=bold)


def draw_center_page(
    pdf: canvas.Canvas,
    center: dict[str, Any],
    rows: list[dict[str, Any]],
    all_center_rows: list[dict[str, Any]],
    report_period: str,
    cutoff_date: date,
    generated_date: date,
    page_number: int,
    total_pages: int,
) -> None:
    pdf.setPageSize(PAGE_SIZE)
    pdf.setStrokeColor(colors.black)
    pdf.setLineWidth(0.8)

    center_name = clean_text(center.get("Center"))
    delivered_from = clean_text(center.get("DeliveredFrom"))
    delivered_at = clean_text(center.get("DeliveredAt"))
    transport = clean_text(center.get("Transport"))
    abb_counts = Counter(clean_text(row.get("AbbL")) or "Blank" for row in all_center_rows)

    x_left = LEFT_MARGIN
    x_right = PAGE_WIDTH - RIGHT_MARGIN
    y_top = PAGE_HEIGHT - TOP_MARGIN

    count_y = y_top - 4
    count_labels = DEFAULT_ABBL_LABELS + sorted(
        label for label in abb_counts if label not in {*DEFAULT_ABBL_LABELS, "Blank"}
    )
    if abb_counts.get("Blank"):
        count_labels.append("Blank")

    for label in count_labels:
        draw_text(pdf, x_left + 10, count_y, f"{label}:-", size=9, bold=True)
        draw_text(pdf, x_left + 82, count_y, str(abb_counts.get(label, 0)), size=9)
        pdf.line(x_left + 10, count_y - 3, x_left + 130, count_y - 3)
        count_y -= 16
    draw_text(pdf, x_left + 10, count_y - 2, "Total:-", size=9, bold=True)
    draw_text(pdf, x_left + 82, count_y - 2, str(len(all_center_rows)), size=9)

    draw_text(pdf, PAGE_WIDTH / 2, y_top - 46, "!!! JAI BABA SWAMI !!!", size=11, bold=True, align="center")
    draw_text(
        pdf,
        PAGE_WIDTH / 2,
        y_top - 72,
        f"MadhuChaitanya Subscriber's list - {report_period.upper()}",
        size=12,
        bold=True,
        italic=True,
        align="center",
    )

    draw_text(pdf, x_right - 225, y_top - 6, delivered_from, size=10, bold=True)
    draw_text(pdf, x_right - 225, y_top - 28, delivered_at, size=10, bold=True)
    draw_text(pdf, x_right - 225, y_top - 50, transport, size=10, bold=True)
    draw_text(pdf, x_right, y_top - 75, format_generated_date(generated_date), size=10, align="right")

    center_header_y = y_top - 88
    pdf.rect(x_left, center_header_y - 28, 145, 28)
    draw_text(pdf, x_left + 4, center_header_y - 18, "CENTRE NAME:-", size=10, bold=True)
    draw_text(pdf, x_left + 150, center_header_y - 18, center_name, size=10, bold=True)
    draw_text(pdf, x_right, center_header_y - 20, f"Page {page_number} of {total_pages}", size=10, align="right")
    pdf.line(x_left, center_header_y - 30, x_right, center_header_y - 30)

    table_top = center_header_y - 32
    col_widths = [45, 65, 70, 215, 90, 115, 95, 90]
    headers = ["Sr.No", "Sub No.", "Language", "Name", "End Date", "Contact No", "", "Sign"]
    x_positions = [x_left]
    for width in col_widths:
        x_positions.append(x_positions[-1] + width)

    header_y = table_top - 20
    for index, header in enumerate(headers):
        draw_text(
            pdf,
            x_positions[index] + col_widths[index] / 2,
            header_y,
            header,
            size=10,
            bold=True,
            align="center",
        )

    y = table_top - 32
    pdf.setDash(2, 4)
    for row_index, row in enumerate(rows, start=1 + ((page_number - 1) * MAX_ROWS_PER_PAGE)):
        pdf.line(x_left, y + 8, x_right, y + 8)
        for x in x_positions[1:-1]:
            pdf.line(x, y + 8, x, y - ROW_HEIGHT + 8)

        expiry_date = parse_date_value(row.get("Sub_ExpDate"))
        end_date_text = format_end_date(expiry_date, cutoff_date)
        phone_no, mobile_no = contact_values(row)
        draw_text(pdf, x_positions[0] + col_widths[0] - 6, y - 8, str(row_index), size=8, bold=True, align="right")
        draw_text(pdf, x_positions[1] + 4, y - 8, clean_text(row.get("Subscription_No")), size=8, bold=True)
        draw_text(pdf, x_positions[2] + 4, y - 8, clean_text(row.get("Language")), size=8, bold=True)
        draw_wrapped_text(pdf, x_positions[3] + 4, y - 8, subscriber_name(row), col_widths[3] - 8, size=8, bold=True)
        if end_date_text in SPECIAL_END_DATE_LABELS:
            pdf.setDash()
            pdf.setFillColor(colors.lightgrey)
            pdf.rect(x_positions[4], y - ROW_HEIGHT + 8, col_widths[4], ROW_HEIGHT, stroke=0, fill=1)
            pdf.setFillColor(colors.black)
            pdf.setDash(2, 4)

        draw_text(
            pdf,
            x_positions[4] + col_widths[4] / 2,
            y - 8,
            end_date_text,
            size=8,
            bold=True,
            align="center",
        )
        draw_text(pdf, x_positions[5] + 4, y - 8, phone_no, size=8, bold=True)
        draw_text(pdf, x_positions[6] + 4, y - 8, mobile_no, size=8, bold=True)
        y -= ROW_HEIGHT

    pdf.line(x_left, y + 8, x_right, y + 8)
    pdf.setDash()
    pdf.showPage()


def build_center_listing_pdf(
    db: Session,
    delivered_from: str,
    report_period: str,
    subscription_end_date: date,
    generated_date: date,
) -> bytes:
    centers = load_centers(db, delivered_from)
    if not centers:
        raise HTTPException(status_code=404, detail=f"No centers found for DeliveredFrom containing {delivered_from}")

    subscriptions = load_subscriptions_for_centers(db, centers, subscription_end_date)
    grouped_subscriptions = group_subscriptions_by_center(centers, subscriptions)

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=PAGE_SIZE)
    rendered_centers = 0

    for center in centers:
        center_rows = grouped_subscriptions.get(clean_text(center.get("Center")), [])
        if len(center_rows) == 0:
            continue

        rendered_centers += 1
        row_chunks = chunks(center_rows, MAX_ROWS_PER_PAGE)
        total_pages = len(row_chunks)
        for page_index, page_rows in enumerate(row_chunks, start=1):
            draw_center_page(
                pdf,
                center,
                page_rows,
                center_rows,
                report_period,
                subscription_end_date,
                generated_date,
                page_index,
                total_pages,
            )

    if rendered_centers == 0:
        raise HTTPException(
            status_code=404,
            detail="No report generated because all matching centers have zero eligible subscriptions.",
        )

    pdf.save()
    return buffer.getvalue()


@router.get("/center-listing/pdf")
def center_listing_report_pdf(
    delivered_from: str = Query(..., min_length=1),
    report_period: str = Query(default="MAY JUNE 2026", min_length=1),
    subscription_end_date: date = Query(...),
    generated_date: date | None = Query(default=None),
    disposition: str = Query(default="inline", pattern="^(inline|attachment)$"),
    db: Session = Depends(get_db),
) -> Response:
    try:
        pdf_bytes = build_center_listing_pdf(
            db=db,
            delivered_from=delivered_from.strip(),
            report_period=report_period.strip(),
            subscription_end_date=subscription_end_date,
            generated_date=generated_date or date.today(),
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=500, detail=f"Database error while generating report: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unable to generate report: {exc}") from exc

    filename = f"{filename_slug(delivered_from)}-{filename_slug(report_period)}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="{quote(filename)}"',
            "Cache-Control": "no-store",
        },
    )
