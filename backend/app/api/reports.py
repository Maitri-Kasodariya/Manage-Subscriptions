from __future__ import annotations

from collections import Counter
from datetime import date, datetime
from io import BytesIO
import json
import re
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db


router = APIRouter(prefix="/reports", tags=["reports"])

# Report page sizes are in PDF points.
# Change these constants to adjust generated PDF page dimensions.
LISTING_REPORT_PAGE_WIDTH, LISTING_REPORT_PAGE_HEIGHT = landscape(A4)
SUMMARY_REPORT_PAGE_WIDTH, SUMMARY_REPORT_PAGE_HEIGHT = 1008, 612
LABEL_REPORT_PAGE_WIDTH, LABEL_REPORT_PAGE_HEIGHT = A4

LISTING_REPORT_PAGE_SIZE = (LISTING_REPORT_PAGE_WIDTH, LISTING_REPORT_PAGE_HEIGHT)
SUMMARY_REPORT_PAGE_SIZE = (SUMMARY_REPORT_PAGE_WIDTH, SUMMARY_REPORT_PAGE_HEIGHT)
LABEL_REPORT_PAGE_SIZE = (LABEL_REPORT_PAGE_WIDTH, LABEL_REPORT_PAGE_HEIGHT)
LABEL_WIDTH = 63.5 * mm
LABEL_HEIGHT = 46.6 * mm
LABEL_PRINT_INSET = 1.4 * mm
LEFT_MARGIN = 28
RIGHT_MARGIN = 28
TOP_MARGIN = 24
BOTTOM_MARGIN = 22
ROW_HEIGHT = 20
MAX_ROWS_PER_PAGE = 20
DEFAULT_ABBL_LABELS = ["E", "G", "H", "M"]
SPECIAL_END_DATE_LABELS = {"LAST COPY", "1 COPY REMAIN", "2 COPY REMAIN"}
HAND_DELIVERY_LANGUAGES = ["HINDI", "ENGLISH", "GUJARATI", "MARATHI"]
OS_TRANSPORT_FILTER = "MRS. SEEMA"
CENTER_LISTING_EXCLUDED_TRANSPORTS = [
    {"condition": "AND", "operator": "not_equals", "value": f"POST,{OS_TRANSPORT_FILTER}"},
]
HAND_DELIVERY_ROWS_PER_PAGE = 14
COURIER_SUMMARY_ROWS_PER_PAGE = 16
POST_SUMMARY_ROWS_PER_PAGE = 15
OS_SUMMARY_ROWS_PER_PAGE = 15
LABELS_PER_PAGE = 18
LABEL_COLUMNS = 3
LABEL_ROWS = 6
LABEL_GAP_X = (LABEL_REPORT_PAGE_WIDTH - (LABEL_COLUMNS * LABEL_WIDTH)) / (LABEL_COLUMNS + 1)
LABEL_GAP_Y = (LABEL_REPORT_PAGE_HEIGHT - (LABEL_ROWS * LABEL_HEIGHT)) / (LABEL_ROWS + 1)
OS_LABEL_COLUMNS = 2
OS_LABEL_ROWS = 6
OS_LABELS_PER_PAGE = OS_LABEL_COLUMNS * OS_LABEL_ROWS
OS_LABEL_SLOT_WIDTH = 100 * mm
OS_LABEL_SLOT_HEIGHT = 44.15 * mm
OS_LABEL_WIDTH = 97 * mm
OS_LABEL_HEIGHT = 42 * mm
OS_LABEL_GAP_X = 4 * mm
OS_LABEL_GAP_Y = 2 * mm
OS_LABEL_MARGIN_X = (LABEL_REPORT_PAGE_WIDTH - (OS_LABEL_COLUMNS * OS_LABEL_SLOT_WIDTH) - OS_LABEL_GAP_X) / 2
OS_LABEL_MARGIN_Y = (
    LABEL_REPORT_PAGE_HEIGHT
    - (OS_LABEL_ROWS * OS_LABEL_SLOT_HEIGHT)
    - (OS_LABEL_GAP_Y * (OS_LABEL_ROWS - 1))
) / 2
POST_LABEL_COLUMNS = 2
POST_LABEL_ROWS = 6
POST_LABELS_PER_PAGE = POST_LABEL_COLUMNS * POST_LABEL_ROWS
POST_LABEL_SLOT_WIDTH = 100 * mm
POST_LABEL_SLOT_HEIGHT = 44.15 * mm
POST_LABEL_WIDTH = 97 * mm
POST_LABEL_HEIGHT = 42 * mm
POST_LABEL_GAP_X = 4 * mm
POST_LABEL_GAP_Y = 2 * mm
POST_LABEL_MARGIN_X = (LABEL_REPORT_PAGE_WIDTH - (POST_LABEL_COLUMNS * POST_LABEL_SLOT_WIDTH) - POST_LABEL_GAP_X) / 2
POST_LABEL_MARGIN_Y = (
    LABEL_REPORT_PAGE_HEIGHT
    - (POST_LABEL_ROWS * POST_LABEL_SLOT_HEIGHT)
    - (POST_LABEL_GAP_Y * (POST_LABEL_ROWS - 1))
) / 2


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


def load_centers(
    db: Session,
    delivered_from: str,
    transport_filters: list[dict[str, str]] | None = None,
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"delivered_from": delivered_from.strip()}
    transport_where_clause = build_transport_where_clause(transport_filters or [], params)
    transport_sql = f" AND ({transport_where_clause})" if transport_where_clause else ""
    rows = db.execute(
        text(
            f"""
            SELECT c.[Center], c.[DeliveredAt], c.[DeliveredFrom], c.[Transport]
            FROM [dbo].[CenterMaster] c
            WHERE UPPER(LTRIM(RTRIM(COALESCE(c.[DeliveredFrom], '')))) = UPPER(:delivered_from)
              {transport_sql}
            ORDER BY c.[Center]
            """
        ),
        params,
    ).mappings().all()
    return [dict(row) for row in rows]


def load_hand_delivery_centers(db: Session, delivered_from: str) -> list[dict[str, Any]]:
    rows = db.execute(
        text(
            """
            SELECT [Center], [DeliveredAt], [DeliveredFrom], [Transport]
            FROM [dbo].[CenterMaster]
            WHERE UPPER(LTRIM(RTRIM(COALESCE([DeliveredFrom], '')))) = UPPER(:delivered_from)
              AND UPPER(LTRIM(RTRIM(COALESCE([Transport], '')))) = 'HAND DELIVERY'
            ORDER BY [Center]
            """
        ),
        {"delivered_from": delivered_from.strip()},
    ).mappings().all()
    return [dict(row) for row in rows]


def load_hand_delivery_summary_rows(
    db: Session,
    delivered_from: str,
    cutoff_date: date,
) -> list[dict[str, Any]]:
    rows = db.execute(
        text(
            """
            SELECT
                c.[Center],
                c.[DeliveredAt],
                c.[DeliveredFrom],
                SUM(CASE WHEN UPPER(LTRIM(RTRIM(COALESCE(s.[Language], '')))) = 'HINDI' THEN 1 ELSE 0 END) AS HINDI,
                SUM(CASE WHEN UPPER(LTRIM(RTRIM(COALESCE(s.[Language], '')))) = 'ENGLISH' THEN 1 ELSE 0 END) AS ENGLISH,
                SUM(CASE WHEN UPPER(LTRIM(RTRIM(COALESCE(s.[Language], '')))) IN ('GUJRATI', 'GUJARATI') THEN 1 ELSE 0 END) AS GUJARATI,
                SUM(CASE WHEN UPPER(LTRIM(RTRIM(COALESCE(s.[Language], '')))) = 'MARATHI' THEN 1 ELSE 0 END) AS MARATHI
            FROM [dbo].[CenterMaster] c
            INNER JOIN [dbo].[Subscription_New] s
                ON UPPER(LTRIM(RTRIM(COALESCE(s.[Center], '')))) = UPPER(LTRIM(RTRIM(COALESCE(c.[Center], ''))))
            WHERE UPPER(LTRIM(RTRIM(COALESCE(c.[DeliveredFrom], '')))) = UPPER(:delivered_from)
              AND UPPER(LTRIM(RTRIM(COALESCE(c.[Transport], '')))) = 'HAND DELIVERY'
              AND s.[Sub_StartDate] < :cutoff_date
              AND s.[Sub_ExpDate] >= :cutoff_date
            GROUP BY c.[Center], c.[DeliveredAt], c.[DeliveredFrom]
            ORDER BY c.[Center]
            """
        ),
        {"delivered_from": delivered_from.strip(), "cutoff_date": cutoff_date},
    ).mappings().all()
    return [dict(row) for row in rows]


def parse_transport_filters(filters: str | None) -> list[dict[str, str]]:
    if not filters:
        return []

    try:
        raw_filters = json.loads(filters)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="Invalid transport filters JSON") from exc

    if not isinstance(raw_filters, list):
        raise HTTPException(status_code=422, detail="Transport filters must be a JSON array")

    parsed_filters = []
    for index, raw_filter in enumerate(raw_filters):
        if not isinstance(raw_filter, dict):
            raise HTTPException(status_code=422, detail="Each transport filter must be an object")

        value = clean_text(raw_filter.get("value"))
        if not value:
            continue

        operator = clean_text(raw_filter.get("operator")).lower()
        if operator not in {"equals", "not_equals"}:
            raise HTTPException(status_code=422, detail=f"Unsupported transport operator: {operator}")

        condition = clean_text(raw_filter.get("condition")).upper()
        if index == 0:
            condition = "AND"
        elif condition not in {"AND", "OR"}:
            raise HTTPException(status_code=422, detail=f"Unsupported transport condition: {condition}")

        parsed_filters.append({"condition": condition, "operator": operator, "value": value})

    return parsed_filters


def build_transport_where_clause(filters: list[dict[str, str]], params: dict[str, Any]) -> str:
    expression = ""
    for index, filter_item in enumerate(filters):
        values = [value.strip().upper() for value in filter_item["value"].split(",") if value.strip()]
        if not values:
            continue

        param_names = []
        for value_index, value in enumerate(values):
            param_name = f"transport_{index}_{value_index}"
            params[param_name] = value
            param_names.append(f":{param_name}")

        comparison = "IN" if filter_item["operator"] == "equals" else "NOT IN"
        clause = f"UPPER(LTRIM(RTRIM(COALESCE(c.[Transport], '')))) {comparison} ({', '.join(param_names)})"
        if not expression:
            expression = f"({clause})"
        elif filter_item["condition"] == "OR":
            expression = f"({expression} OR ({clause}))"
        else:
            expression = f"({expression} AND ({clause}))"
    return expression


def load_courier_summary_rows(
    db: Session,
    delivered_from: str,
    cutoff_date: date,
    transport_filters: list[dict[str, str]],
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"delivered_from": delivered_from.strip(), "cutoff_date": cutoff_date}
    transport_where_clause = build_transport_where_clause(transport_filters, params)
    transport_sql = f" AND ({transport_where_clause})" if transport_where_clause else ""
    rows = db.execute(
        text(
            f"""
            SELECT
                c.[Center],
                c.[DeliveredAt],
                c.[DeliveredFrom],
                c.[Transport],
                SUM(CASE WHEN UPPER(LTRIM(RTRIM(COALESCE(s.[Language], '')))) = 'HINDI' THEN 1 ELSE 0 END) AS HINDI,
                SUM(CASE WHEN UPPER(LTRIM(RTRIM(COALESCE(s.[Language], '')))) = 'ENGLISH' THEN 1 ELSE 0 END) AS ENGLISH,
                SUM(CASE WHEN UPPER(LTRIM(RTRIM(COALESCE(s.[Language], '')))) IN ('GUJRATI', 'GUJARATI') THEN 1 ELSE 0 END) AS GUJARATI,
                SUM(CASE WHEN UPPER(LTRIM(RTRIM(COALESCE(s.[Language], '')))) = 'MARATHI' THEN 1 ELSE 0 END) AS MARATHI
            FROM [dbo].[CenterMaster] c WITH (NOLOCK)
            INNER JOIN [dbo].[Subscription_New] s WITH (NOLOCK)
                ON s.[Center] = c.[Center]
               AND s.[Sub_StartDate] < :cutoff_date
               AND s.[Sub_ExpDate] >= :cutoff_date
            WHERE UPPER(LTRIM(RTRIM(COALESCE(c.[DeliveredFrom], '')))) = UPPER(:delivered_from)
              {transport_sql}
            GROUP BY c.[Center], c.[DeliveredAt], c.[DeliveredFrom], c.[Transport]
            ORDER BY c.[Center]
            """
        ),
        params,
    ).mappings().all()
    return [dict(row) for row in rows]


def load_os_summary_rows(
    db: Session,
    delivered_from: str | None,
    cutoff_date: date,
    transport: str,
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"transport": transport.strip()}

    delivered_from_clause = ""
    if delivered_from and delivered_from.strip():
        params["delivered_from"] = delivered_from.strip()
        delivered_from_clause = "AND UPPER(LTRIM(RTRIM(COALESCE(c.[DeliveredFrom], '')))) = UPPER(:delivered_from)"

    center_rows = db.execute(
        text(
            f"""
            SELECT
                c.[Center],
                c.[DeliveredAt],
                c.[DeliveredFrom],
                c.[Transport]
            FROM [dbo].[CenterMaster] c
            WHERE UPPER(LTRIM(RTRIM(COALESCE(c.[Transport], '')))) = UPPER(:transport)
              {delivered_from_clause}
            ORDER BY c.[Center]
            """
        ),
        params,
    ).mappings().all()
    center_records = [dict(row) for row in center_rows]
    if not center_records:
        return []

    subscription_params: dict[str, Any] = {"cutoff_date": cutoff_date}
    subscription_placeholders: list[str] = []
    for index, center in enumerate(center_records):
        param_name = f"subscription_center_{index}"
        subscription_params[param_name] = clean_text(center.get("Center"))
        subscription_placeholders.append(f":{param_name}")

    subscription_rows = db.execute(
        text(
            f"""
            SELECT
                s.[Center],
                SUM(CASE WHEN UPPER(LTRIM(RTRIM(COALESCE(s.[Language], '')))) = 'HINDI' THEN 1 ELSE 0 END) AS HINDI,
                SUM(CASE WHEN UPPER(LTRIM(RTRIM(COALESCE(s.[Language], '')))) = 'ENGLISH' THEN 1 ELSE 0 END) AS ENGLISH,
                SUM(CASE WHEN UPPER(LTRIM(RTRIM(COALESCE(s.[Language], '')))) IN ('GUJRATI', 'GUJARATI') THEN 1 ELSE 0 END) AS GUJARATI,
                SUM(CASE WHEN UPPER(LTRIM(RTRIM(COALESCE(s.[Language], '')))) = 'MARATHI' THEN 1 ELSE 0 END) AS MARATHI
            FROM [dbo].[Subscription_New] s
            WHERE s.[Center] IN ({", ".join(subscription_placeholders)})
              AND s.[Sub_StartDate] < :cutoff_date
              AND s.[Sub_ExpDate] >= :cutoff_date
            GROUP BY s.[Center]
            """
        ),
        subscription_params,
    ).mappings().all()
    count_map = {clean_text(row.get("Center")).upper(): dict(row) for row in subscription_rows}

    rows: list[dict[str, Any]] = []
    for center in center_records:
        center_name = clean_text(center.get("Center"))
        counts = count_map.get(center_name.upper(), {})
        rows.append(
            {
                **center,
                "HINDI": counts.get("HINDI", 0),
                "ENGLISH": counts.get("ENGLISH", 0),
                "GUJARATI": counts.get("GUJARATI", 0),
                "MARATHI": counts.get("MARATHI", 0),
            }
        )

    return sorted(rows, key=lambda row: clean_text(row.get("Center")))


def load_os_label_subscriptions(
    db: Session,
    delivered_from: str | None,
    cutoff_date: date,
    transport: str,
) -> list[dict[str, Any]]:
    center_params: dict[str, Any] = {"transport": transport.strip()}

    delivered_from_clause = ""
    if delivered_from and delivered_from.strip():
        center_params["delivered_from"] = delivered_from.strip()
        delivered_from_clause = "AND UPPER(LTRIM(RTRIM(COALESCE(c.[DeliveredFrom], '')))) = UPPER(:delivered_from)"

    center_rows = db.execute(
        text(
            f"""
            SELECT c.[Center]
            FROM [dbo].[CenterMaster] c WITH (NOLOCK)
            WHERE UPPER(LTRIM(RTRIM(COALESCE(c.[Transport], '')))) = UPPER(:transport)
              {delivered_from_clause}
            ORDER BY c.[Center]
            """
        ),
        center_params,
    ).mappings().all()
    center_records = [clean_text(row.get("Center")) for row in center_rows]
    if not center_records:
        return []

    subscription_params: dict[str, Any] = {"cutoff_date": cutoff_date}
    subscription_placeholders: list[str] = []
    for index, center in enumerate(center_records):
        param_name = f"subscription_center_{index}"
        subscription_params[param_name] = center
        subscription_placeholders.append(f":{param_name}")

    rows = db.execute(
        text(
            f"""
            SELECT
                s.[Subscription_No],
                s.[Language],
                s.[Title],
                s.[FName],
                s.[MName],
                s.[LName],
                s.[Sub_StartDate],
                s.[Sub_ExpDate],
                s.[Address],
                s.[City],
                s.[State],
                s.[Country],
                s.[Pin],
                s.[PhoneNo],
                s.[MobileNo],
                s.[AbbL],
                s.[Center]
            FROM [dbo].[Subscription_New] s WITH (NOLOCK)
            WHERE s.[Center] IN ({", ".join(subscription_placeholders)})
              AND s.[Sub_StartDate] < :cutoff_date
              AND s.[Sub_ExpDate] >= :cutoff_date
            """
        ),
        subscription_params,
    ).mappings().all()

    filtered_rows = []
    for row in rows:
        row_dict = dict(row)
        start_date = parse_date_value(row_dict.get("Sub_StartDate"))
        expiry_date = parse_date_value(row_dict.get("Sub_ExpDate"))
        if start_date is None or start_date >= cutoff_date or expiry_date is None or expiry_date < cutoff_date:
            continue
        filtered_rows.append(row_dict)
    return sorted(filtered_rows, key=lambda row: (clean_text(row.get("Center")), subscription_sort_key(row)))


def load_subscriptions_for_centers(
    db: Session,
    delivered_from: str,
    cutoff_date: date,
    transport_filters: list[dict[str, str]] | None = None,
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"delivered_from": delivered_from.strip(), "cutoff_date": cutoff_date}
    transport_where_clause = build_transport_where_clause(transport_filters or [], params)
    transport_sql = f" AND ({transport_where_clause})" if transport_where_clause else ""
    rows = db.execute(
        text(
            f"""
            SELECT
                s.[Subscription_No],
                s.[Language],
                s.[Title],
                s.[FName],
                s.[MName],
                s.[LName],
                s.[Sub_StartDate],
                s.[Sub_ExpDate],
                s.[Address],
                s.[City],
                s.[State],
                s.[Country],
                s.[Pin],
                s.[PhoneNo],
                s.[MobileNo],
                s.[AbbL],
                s.[Center]
            FROM [dbo].[Subscription_New] s WITH (NOLOCK)
            INNER JOIN [dbo].[CenterMaster] c WITH (NOLOCK)
                ON s.[Center] = c.[Center]
               AND s.[Sub_StartDate] < :cutoff_date
               AND s.[Sub_ExpDate] >= :cutoff_date
            WHERE UPPER(LTRIM(RTRIM(COALESCE(c.[DeliveredFrom], '')))) = UPPER(:delivered_from)
              {transport_sql}
            """
        ),
        params,
    ).mappings().all()
    filtered_rows = []
    for row in rows:
        row_dict = dict(row)
        start_date = parse_date_value(row_dict.get("Sub_StartDate"))
        expiry_date = parse_date_value(row_dict.get("Sub_ExpDate"))
        if start_date is None or start_date >= cutoff_date or expiry_date is None or expiry_date < cutoff_date:
            continue
        filtered_rows.append(row_dict)
    return sorted(filtered_rows, key=lambda row: (clean_text(row.get("Center")).upper(), subscription_sort_key(row)))


def load_post_label_subscriptions(
    db: Session,
    delivered_from: str,
    cutoff_date: date,
) -> list[dict[str, Any]]:
    rows = db.execute(
        text(
            """
            SELECT
                s.[Subscription_No],
                s.[Language],
                s.[Title],
                s.[FName],
                s.[MName],
                s.[LName],
                s.[Sub_StartDate],
                s.[Sub_ExpDate],
                s.[Address],
                s.[City],
                s.[State],
                s.[Country],
                s.[Pin],
                s.[PhoneNo],
                s.[MobileNo],
                s.[AbbL],
                s.[Center]
            FROM [dbo].[Subscription_New] s
            INNER JOIN [dbo].[CenterMaster] c
                ON LTRIM(RTRIM(COALESCE(s.[Center], ''))) = LTRIM(RTRIM(COALESCE(c.[Center], '')))
            WHERE UPPER(LTRIM(RTRIM(COALESCE(c.[DeliveredFrom], '')))) = UPPER(:delivered_from)
              AND UPPER(LTRIM(RTRIM(COALESCE(c.[Transport], '')))) = 'POST'
              AND s.[Sub_StartDate] < :cutoff_date
              AND s.[Sub_ExpDate] >= :cutoff_date
            """
        ),
        {"delivered_from": delivered_from.strip(), "cutoff_date": cutoff_date},
    ).mappings().all()
    filtered_rows = []
    for row in rows:
        row_dict = dict(row)
        start_date = parse_date_value(row_dict.get("Sub_StartDate"))
        expiry_date = parse_date_value(row_dict.get("Sub_ExpDate"))
        if start_date is None or start_date >= cutoff_date or expiry_date is None or expiry_date < cutoff_date:
            continue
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
        grouped[center_name] = exact_map.get(center_key, [])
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
    line_gap: int = 9,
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
        draw_text(pdf, x, y - (index * line_gap), line, size=size, bold=bold)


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
    pdf.setPageSize(LISTING_REPORT_PAGE_SIZE)
    pdf.setStrokeColor(colors.black)
    pdf.setLineWidth(0.8)

    center_name = clean_text(center.get("Center"))
    delivered_from = clean_text(center.get("DeliveredFrom"))
    delivered_at = clean_text(center.get("DeliveredAt"))
    transport = clean_text(center.get("Transport"))
    abb_counts = Counter(clean_text(row.get("AbbL")) or "Blank" for row in all_center_rows)

    x_left = LEFT_MARGIN
    x_right = LISTING_REPORT_PAGE_WIDTH - RIGHT_MARGIN
    y_top = LISTING_REPORT_PAGE_HEIGHT - TOP_MARGIN

    count_y = y_top - 4
    count_labels = DEFAULT_ABBL_LABELS + sorted(
        label for label in abb_counts if label not in {*DEFAULT_ABBL_LABELS, "Blank"}
    )
    if abb_counts.get("Blank"):
        count_labels.append("Blank")

    for label in count_labels:
        draw_text(pdf, x_left + 10, count_y, f"{label}:-", size=10, bold=True)
        draw_text(pdf, x_left + 82, count_y, str(abb_counts.get(label, 0)), size=10)
        pdf.line(x_left + 10, count_y - 3, x_left + 130, count_y - 3)
        count_y -= 16
    draw_text(pdf, x_left + 10, count_y - 2, "Total:-", size=10, bold=True)
    draw_text(pdf, x_left + 82, count_y - 2, str(len(all_center_rows)), size=10)

    draw_text(
        pdf,
        LISTING_REPORT_PAGE_WIDTH / 2,
        y_top - 46,
        "!!! JAI BABA SWAMI !!!",
        size=12,
        bold=True,
        align="center",
    )
    draw_text(
        pdf,
        LISTING_REPORT_PAGE_WIDTH / 2,
        y_top - 72,
        f"MadhuChaitanya Subscriber's list - {report_period.upper()}",
        size=13,
        bold=True,
        italic=True,
        align="center",
    )

    draw_text(pdf, x_right - 225, y_top - 6, delivered_from, size=11, bold=True)
    draw_text(pdf, x_right - 225, y_top - 28, delivered_at, size=11, bold=True)
    draw_text(pdf, x_right - 225, y_top - 50, transport, size=11, bold=True)
    draw_text(pdf, x_right, y_top - 75, format_generated_date(generated_date), size=11, align="right")

    center_header_y = y_top - 88
    pdf.rect(x_left, center_header_y - 28, 145, 28)
    draw_text(pdf, x_left + 4, center_header_y - 18, "CENTRE NAME:-", size=11, bold=True)
    draw_text(pdf, x_left + 150, center_header_y - 18, center_name, size=11, bold=True)
    draw_text(pdf, x_right, center_header_y - 20, f"Page {page_number} of {total_pages}", size=11, align="right")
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
            size=11,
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
        draw_text(pdf, x_positions[0] + col_widths[0] - 6, y - 5, str(row_index), size=8, bold=True, align="right")
        draw_text(pdf, x_positions[1] + 4, y - 5, clean_text(row.get("Subscription_No")), size=8, bold=True)
        draw_text(pdf, x_positions[2] + 4, y - 5, clean_text(row.get("Language")), size=8, bold=True)
        draw_wrapped_text(
            pdf,
            x_positions[3] + 4,
            y - 1,
            subscriber_name(row),
            col_widths[3] - 8,
            size=8,
            bold=True,
            max_lines=2,
            line_gap=8,
        )
        if end_date_text in SPECIAL_END_DATE_LABELS:
            pdf.setDash()
            pdf.setFillColor(colors.lightgrey)
            pdf.rect(x_positions[4], y - ROW_HEIGHT + 8, col_widths[4], ROW_HEIGHT, stroke=0, fill=1)
            pdf.setFillColor(colors.black)
            pdf.setDash(2, 4)

        draw_text(
            pdf,
            x_positions[4] + col_widths[4] / 2,
            y - 5,
            end_date_text,
            size=8,
            bold=True,
            align="center",
        )
        draw_text(pdf, x_positions[5] + 4, y - 5, phone_no, size=8, bold=True)
        draw_text(pdf, x_positions[6] + 4, y - 5, mobile_no, size=8, bold=True)
        y -= ROW_HEIGHT

    pdf.line(x_left, y + 8, x_right, y + 8)
    pdf.setDash()
    pdf.showPage()


def label_address_text(row: dict[str, Any]) -> str:
    address = clean_text(row.get("Address"))
    city = clean_text(row.get("City"))
    pin = clean_text(row.get("Pin"))
    city_pin = f"{city} - {pin}".strip(" -")
    return ", ".join(part for part in [address, city_pin] if part)


def label_state_nation_text(row: dict[str, Any]) -> str:
    state = clean_text(row.get("State"))
    country = clean_text(row.get("Country"))
    return ", ".join(part for part in [state, country] if part)


def draw_label_text(
    pdf: canvas.Canvas,
    x: float,
    y: float,
    text_value: str,
    size: int = 7,
    bold: bool = False,
) -> None:
    draw_text(pdf, x, y, text_value, size=size, bold=bold)


def draw_label_wrapped_text(
    pdf: canvas.Canvas,
    x: float,
    y: float,
    text_value: str,
    max_width: float,
    size: int = 7,
    bold: bool = False,
    max_lines: int = 2,
    line_gap: int = 9,
) -> int:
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

    for index, line in enumerate(lines):
        draw_label_text(pdf, x, y - (index * line_gap), line, size=size, bold=bold)
    return len(lines)


def draw_subscription_label(
    pdf: canvas.Canvas,
    row: dict[str, Any],
    x: float,
    y: float,
    width: float,
    height: float,
    label_text: str,
    cutoff_date: date,
) -> None:
    top_center_line = y + height - 18
    top_subscription_line = y + height - 32
    bottom_status_line = y + 26
    bottom_phone_line = y + 10

    pdf.setLineWidth(0.35)
    pdf.setDash(1, 3)
    pdf.setStrokeColor(colors.black)
    pdf.rect(x, y, width, height)
    pdf.line(x, top_center_line, x + width, top_center_line)
    pdf.line(x, top_subscription_line, x + width, top_subscription_line)
    pdf.line(x, bottom_status_line, x + width, bottom_status_line)
    pdf.line(x, bottom_phone_line, x + width, bottom_phone_line)
    pdf.setDash()
    pdf.setLineWidth(0.8)

    watermark = clean_text(row.get("AbbL"))
    if watermark:
        pdf.saveState()
        pdf.setFillColor(colors.Color(0, 0, 0, alpha=0.28))
        pdf.setFont("Times-Bold", 48)
        pdf.drawCentredString(x + width / 2, y + height / 2 - 18, watermark)
        pdf.restoreState()

    center = clean_text(row.get("Center"))
    subscription_no = clean_text(row.get("Subscription_No"))
    language = clean_text(row.get("Language"))
    expiry_date = parse_date_value(row.get("Sub_ExpDate"))
    phone_no, mobile_no = contact_values(row)

    draw_label_text(pdf, x + 6, y + height - 11, "Center :-", size=7)
    draw_label_text(pdf, x + 46, y + height - 11, center, size=6, bold=True)
    draw_label_text(pdf, x + 10, y + height - 25, f"Sub# {subscription_no}", size=7, bold=True)
    draw_label_text(pdf, x + width / 2 - 20, y + height - 25, f"Lang :- {language}", size=7, bold=True)

    current_y = y + height - 40
    draw_label_wrapped_text(pdf, x + 8, current_y, subscriber_name(row), width - 16, size=6, bold=True, max_lines=1)
    current_y -= 13
    draw_label_wrapped_text(
        pdf,
        x + 8,
        current_y,
        label_address_text(row),
        width - 16,
        size=6,
        bold=True,
        max_lines=3,
        line_gap=7,
    )
    state_nation = label_state_nation_text(row)

    if state_nation:
        draw_label_wrapped_text(pdf, x + 8, y + 32, state_nation, width - 90, size=6, bold=True, max_lines=1)
    draw_label_text(pdf, x + width - 72, y + 32, label_text, size=10)
    draw_label_text(pdf, x + 10, y + 15, f"End:- {format_report_date(expiry_date)}", size=7)
    draw_label_text(pdf, x + width - 82, y + 15, "subscription valid", size=7)
    draw_label_text(pdf, x + 12, y + 3, f"Tel :- {phone_no}", size=6)
    draw_label_text(pdf, x + width / 2 + 4, y + 3, f"Tel :- {mobile_no}", size=6)


def draw_os_subscription_label(
    pdf: canvas.Canvas,
    row: dict[str, Any],
    x: float,
    y: float,
    width: float,
    height: float,
    label_text: str,
) -> None:
    top_center_line = y + height - 15
    top_subscription_line = y + height - 30
    bottom_state_line = y + 34
    bottom_phone_line = y + 17

    pdf.setLineWidth(0.35)
    pdf.setDash(1, 3)
    pdf.setStrokeColor(colors.black)
    pdf.rect(x, y, width, height)
    pdf.line(x, top_center_line, x + width, top_center_line)
    pdf.line(x, top_subscription_line, x + width, top_subscription_line)
    pdf.line(x, bottom_state_line, x + width, bottom_state_line)
    pdf.line(x, bottom_phone_line, x + width, bottom_phone_line)
    pdf.setDash()

    watermark = clean_text(row.get("AbbL"))
    if watermark:
        pdf.saveState()
        pdf.setFillColor(colors.Color(0, 0, 0, alpha=0.35))
        pdf.setFont("Times-BoldItalic", 46)
        pdf.drawCentredString(x + width / 2, y + height / 2 - 24, watermark)
        pdf.restoreState()

    center = clean_text(row.get("Center"))
    subscription_no = clean_text(row.get("Subscription_No"))
    language = clean_text(row.get("Language"))
    expiry_date = parse_date_value(row.get("Sub_ExpDate"))
    phone_no, mobile_no = contact_values(row)
    address = clean_text(row.get("Address"))
    city = clean_text(row.get("City"))
    pin = clean_text(row.get("Pin"))
    city_pin = f"{city} - {pin}".strip(" -")
    state_nation = label_state_nation_text(row)

    draw_label_text(pdf, x + 5, y + height - 10, "Center:-", size=6)
    draw_label_text(pdf, x + 43, y + height - 10, center, size=6, bold=True)
    draw_label_text(pdf, x + 6, y + height - 24, f"Sub# :- {subscription_no}", size=6)
    draw_label_text(pdf, x + width / 2 - 16, y + height - 24, label_text, size=8, bold=True)
    draw_label_text(pdf, x + width - 88, y + height - 24, f"Lang :- {language}", size=6)

    current_y = y + height - 42
    draw_label_wrapped_text(pdf, x + 7, current_y, subscriber_name(row), width - 14, size=6, bold=True, max_lines=1)
    current_y -= 14
    draw_label_wrapped_text(pdf, x + 7, current_y, address, width - 14, size=6, bold=True, max_lines=2, line_gap=8)
    current_y -= 16
    if city_pin:
        draw_label_wrapped_text(pdf, x + 7, current_y, city_pin, width - 14, size=6, bold=True, max_lines=1)

    draw_label_text(pdf, x + 7, y + 38, state_nation, size=6, bold=True)
    draw_label_text(pdf, x + 7, y + 23, f"End :- {format_report_date(expiry_date)}", size=6)
    draw_label_text(pdf, x + width - 88, y + 23, "SUBSCRIPTION VALID", size=6)
    draw_label_text(pdf, x + 7, y + 6, f"Tel :- {phone_no}", size=6)
    draw_label_text(pdf, x + width / 2 + 4, y + 6, f"Tel :- {mobile_no}", size=6)


def draw_post_subscription_label(
    pdf: canvas.Canvas,
    row: dict[str, Any],
    x: float,
    y: float,
    width: float,
    height: float,
    label_text: str,
) -> None:
    top_center_line = y + height - 15
    top_subscription_line = y + height - 30
    bottom_state_line = y + 34
    bottom_phone_line = y + 17

    pdf.setLineWidth(0.35)
    pdf.setDash(1, 3)
    pdf.setStrokeColor(colors.black)
    pdf.rect(x, y, width, height)
    pdf.line(x, top_center_line, x + width, top_center_line)
    pdf.line(x, top_subscription_line, x + width, top_subscription_line)
    pdf.line(x, bottom_state_line, x + width, bottom_state_line)
    pdf.line(x, bottom_phone_line, x + width, bottom_phone_line)
    pdf.setDash()

    watermark = clean_text(row.get("AbbL"))
    if watermark:
        pdf.saveState()
        pdf.setFillColor(colors.Color(0, 0, 0, alpha=0.35))
        pdf.setFont("Times-BoldItalic", 46)
        pdf.drawCentredString(x + width / 2, y + height / 2 - 24, watermark)
        pdf.restoreState()

    center = clean_text(row.get("Center"))
    subscription_no = clean_text(row.get("Subscription_No"))
    language = clean_text(row.get("Language"))
    expiry_date = parse_date_value(row.get("Sub_ExpDate"))
    phone_no, mobile_no = contact_values(row)
    address = clean_text(row.get("Address"))
    city = clean_text(row.get("City"))
    pin = clean_text(row.get("Pin"))
    city_pin = f"{city} - {pin}".strip(" -")
    state_nation = label_state_nation_text(row)

    draw_label_text(pdf, x + 5, y + height - 10, "Center:-", size=6)
    draw_label_text(pdf, x + 43, y + height - 10, center, size=6, bold=True)
    draw_label_text(pdf, x + 6, y + height - 24, f"Sub# :- {subscription_no}", size=6)
    draw_label_text(pdf, x + width / 2 - 16, y + height - 24, label_text, size=8, bold=True)
    draw_label_text(pdf, x + width - 88, y + height - 24, f"Lang :- {language}", size=6)

    current_y = y + height - 42
    draw_label_wrapped_text(pdf, x + 7, current_y, subscriber_name(row), width - 14, size=6, bold=True, max_lines=1)
    current_y -= 14
    draw_label_wrapped_text(pdf, x + 7, current_y, address, width - 14, size=6, bold=True, max_lines=2, line_gap=8)
    current_y -= 16
    if city_pin:
        draw_label_wrapped_text(pdf, x + 7, current_y, city_pin, width - 14, size=6, bold=True, max_lines=1)

    draw_label_text(pdf, x + 7, y + 38, state_nation, size=6, bold=True)
    draw_label_text(pdf, x + 7, y + 23, f"End :- {format_report_date(expiry_date)}", size=6)
    draw_label_text(pdf, x + width - 88, y + 23, "SUBSCRIPTION VALID", size=6)
    draw_label_text(pdf, x + 7, y + 6, f"Tel :- {phone_no}", size=6)
    draw_label_text(pdf, x + width / 2 + 4, y + 6, f"Tel :- {mobile_no}", size=6)


def hand_delivery_language_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    counts = {language: 0 for language in HAND_DELIVERY_LANGUAGES}
    for row in rows:
        language = clean_text(row.get("Language")).upper()
        if language == "GUJRATI":
            language = "GUJARATI"
        if language in counts:
            counts[language] += 1
    return counts


def draw_hand_delivery_page(
    pdf: canvas.Canvas,
    rows: list[dict[str, Any]],
    totals: dict[str, int],
    delivered_from: str,
    report_period: str,
    generated_date: date,
    page_number: int,
    total_pages: int,
) -> None:
    pdf.setPageSize(SUMMARY_REPORT_PAGE_SIZE)
    pdf.setStrokeColor(colors.black)
    pdf.setFillColor(colors.black)

    x_left = LEFT_MARGIN
    x_right = SUMMARY_REPORT_PAGE_WIDTH - RIGHT_MARGIN
    y_top = SUMMARY_REPORT_PAGE_HEIGHT - TOP_MARGIN

    draw_text(pdf, x_left, y_top - 8, format_generated_date(generated_date), size=8)
    draw_text(
        pdf,
        SUMMARY_REPORT_PAGE_WIDTH / 2,
        y_top - 8,
        f"MADHUCHAITANYA SUMMARY LIST {report_period.upper()}",
        size=10,
        bold=True,
        align="center",
    )
    draw_text(
        pdf,
        x_right - 80,
        y_top - 8,
        f"{delivered_from.upper()} HAND DELIVERY",
        size=10,
        bold=True,
        align="center",
    )

    table_top = y_top - 16
    col_widths = [178, 34, 32, 40, 42, 46, 54, 72, 100, 100, 85]
    headers = [
        "CENTER NAME",
        "BOX NO",
        "HINDI",
        "ENGLISH",
        "GUJARATI",
        "MARATHI",
        "TOTAL VALID\nSUB",
        "SENT BY POST /\nHAND DELIVERY",
        "NAME AND SIGNATURE",
        "DELIVERED TO",
        "DELIVERED\nFROM",
    ]
    x_positions = [x_left]
    for width in col_widths:
        x_positions.append(x_positions[-1] + width)

    header_height = 28
    row_height = 28
    y = table_top

    pdf.setLineWidth(0.45)
    pdf.setDash(2, 3)
    pdf.rect(x_left, y - header_height, x_right - x_left, header_height)
    for x in x_positions[1:-1]:
        pdf.line(x, y, x, y - header_height)
    for index, header in enumerate(headers):
        header_lines = header.split("\n")
        for line_index, line in enumerate(header_lines):
            draw_text(
                pdf,
                x_positions[index] + col_widths[index] / 2,
                y - 12 - (line_index * 8),
                line,
                size=6,
                bold=True,
                align="center",
            )

    y -= header_height
    for row in rows:
        pdf.rect(x_left, y - row_height, x_right - x_left, row_height)
        for x in x_positions[1:-1]:
            pdf.line(x, y, x, y - row_height)

        draw_text(pdf, x_positions[0] + 5, y - 17, clean_text(row["center"].get("Center")), size=8)
        language_counts = row["language_counts"]
        numeric_values = [
            language_counts.get("HINDI", 0),
            language_counts.get("ENGLISH", 0),
            language_counts.get("GUJARATI", 0),
            language_counts.get("MARATHI", 0),
            row["total"],
        ]
        for value_index, value in enumerate(numeric_values, start=2):
            draw_text(
                pdf,
                x_positions[value_index] + col_widths[value_index] - 5,
                y - 17,
                str(value),
                size=8,
                align="right",
            )

        draw_wrapped_text(pdf, x_positions[7] + 4, y - 10, "HAND DELIVERY", col_widths[7] - 8, size=7, max_lines=2)
        draw_text(pdf, x_positions[9] + 5, y - 17, clean_text(row["center"].get("DeliveredAt")), size=8)
        draw_text(pdf, x_positions[10] + 5, y - 17, clean_text(row["center"].get("DeliveredFrom")), size=8)
        y -= row_height

    if page_number == total_pages:
        pdf.rect(x_left, y - 22, x_right - x_left, 22)
        for x in x_positions[1:-1]:
            pdf.line(x, y, x, y - 22)
        total_values = [
            totals.get("HINDI", 0),
            totals.get("ENGLISH", 0),
            totals.get("GUJARATI", 0),
            totals.get("MARATHI", 0),
            totals.get("TOTAL", 0),
        ]
        for value_index, value in enumerate(total_values, start=2):
            draw_text(
                pdf,
                x_positions[value_index] + col_widths[value_index] - 5,
                y - 14,
                str(value),
                size=8,
                align="right",
            )

    pdf.setDash(1, 5)
    pdf.setStrokeColor(colors.red)
    pdf.line(x_left, BOTTOM_MARGIN + 20, x_right, BOTTOM_MARGIN + 20)
    pdf.setStrokeColor(colors.black)
    pdf.setDash()
    draw_text(pdf, x_right, BOTTOM_MARGIN + 5, f"Page {page_number} of {total_pages}", size=8, align="right")
    pdf.showPage()


def draw_courier_summary_page(
    pdf: canvas.Canvas,
    rows: list[dict[str, Any]],
    totals: dict[str, int],
    delivered_from: str,
    report_period: str,
    top_right_text: str,
    generated_date: date,
    page_number: int,
    total_pages: int,
) -> None:
    pdf.setPageSize(SUMMARY_REPORT_PAGE_SIZE)
    pdf.setStrokeColor(colors.black)
    pdf.setFillColor(colors.black)

    x_left = LEFT_MARGIN
    x_right = SUMMARY_REPORT_PAGE_WIDTH - RIGHT_MARGIN
    y_top = SUMMARY_REPORT_PAGE_HEIGHT - TOP_MARGIN

    draw_text(pdf, SUMMARY_REPORT_PAGE_WIDTH / 2, y_top + 4, "!!! JAI BABA SWAMI !!!", size=9, bold=True, align="center")
    draw_text(pdf, x_left, y_top - 14, format_generated_date(generated_date), size=8)
    draw_text(
        pdf,
        SUMMARY_REPORT_PAGE_WIDTH / 2,
        y_top - 14,
        f"MADHUCHAITANYA SUMMARY LIST {report_period.upper()}",
        size=10,
        bold=True,
        align="center",
    )
    draw_text(pdf, x_right - 90, y_top - 14, top_right_text.upper(), size=10, bold=True, align="center")

    table_top = y_top - 20
    col_widths = [175, 100, 36, 42, 34, 42, 44, 48, 58, 80, 50, 76]
    headers = [
        "CENTER NAME",
        "DELIVERED TO",
        "BOX NO",
        "RECEIPT\nBOOK",
        "HINDI",
        "ENGLISH",
        "GUJARATI",
        "MARATHI",
        "TOTAL VALID\nSUB",
        "SENT BY POST /\nHAND DELIVERY",
        "SIGNATURE",
        "DELIVERED\nFROM",
    ]
    x_positions = [x_left]
    for width in col_widths:
        x_positions.append(x_positions[-1] + width)

    header_height = 30
    row_height = 25
    y = table_top

    pdf.setLineWidth(0.45)
    pdf.setDash(2, 3)
    pdf.rect(x_left, y - header_height, x_right - x_left, header_height)
    for x in x_positions[1:-1]:
        pdf.line(x, y, x, y - header_height)
    for index, header in enumerate(headers):
        for line_index, line in enumerate(header.split("\n")):
            draw_text(
                pdf,
                x_positions[index] + col_widths[index] / 2,
                y - 12 - (line_index * 8),
                line,
                size=6,
                bold=True,
                align="center",
            )

    y -= header_height
    for row in rows:
        pdf.rect(x_left, y - row_height, x_right - x_left, row_height)
        for x in x_positions[1:-1]:
            pdf.line(x, y, x, y - row_height)

        center = row["center"]
        draw_text(pdf, x_positions[0] + 4, y - 17, clean_text(center.get("Center")), size=8)
        draw_wrapped_text(pdf, x_positions[1] + 4, y - 9, clean_text(center.get("DeliveredAt")), col_widths[1] - 8, size=7)

        language_counts = row["language_counts"]
        numeric_values = [
            language_counts.get("HINDI", 0),
            language_counts.get("ENGLISH", 0),
            language_counts.get("GUJARATI", 0),
            language_counts.get("MARATHI", 0),
            row["total"],
        ]
        for value_index, value in enumerate(numeric_values, start=4):
            draw_text(
                pdf,
                x_positions[value_index] + col_widths[value_index] - 5,
                y - 17,
                str(value),
                size=8,
                align="right",
            )

        draw_wrapped_text(
            pdf,
            x_positions[9] + 4,
            y - 10,
            clean_text(center.get("Transport")),
            col_widths[9] - 8,
            size=7,
            max_lines=2,
        )
        draw_wrapped_text(
            pdf,
            x_positions[11] + 4,
            y - 9,
            clean_text(center.get("DeliveredFrom")),
            col_widths[11] - 8,
            size=7,
            max_lines=2,
        )
        y -= row_height

    if page_number == total_pages:
        pdf.rect(x_left, y - 22, x_right - x_left, 22)
        for x in x_positions[1:-1]:
            pdf.line(x, y, x, y - 22)
        total_values = [
            totals.get("HINDI", 0),
            totals.get("ENGLISH", 0),
            totals.get("GUJARATI", 0),
            totals.get("MARATHI", 0),
            totals.get("TOTAL", 0),
        ]
        for value_index, value in enumerate(total_values, start=4):
            draw_text(
                pdf,
                x_positions[value_index] + col_widths[value_index] - 5,
                y - 14,
                str(value),
                size=8,
                align="right",
            )

    pdf.setDash(1, 5)
    pdf.setStrokeColor(colors.red)
    pdf.line(x_left, BOTTOM_MARGIN + 20, x_right, BOTTOM_MARGIN + 20)
    pdf.setStrokeColor(colors.black)
    pdf.setDash()
    draw_text(pdf, x_right, BOTTOM_MARGIN + 5, f"Page {page_number} of {total_pages}", size=8, align="right")
    pdf.showPage()


def draw_post_summary_page(
    pdf: canvas.Canvas,
    rows: list[dict[str, Any]],
    totals: dict[str, int],
    delivered_from: str,
    report_period: str,
    generated_date: date,
    page_number: int,
    total_pages: int,
) -> None:
    pdf.setPageSize(SUMMARY_REPORT_PAGE_SIZE)
    pdf.setStrokeColor(colors.black)
    pdf.setFillColor(colors.black)

    x_left = LEFT_MARGIN
    x_right = SUMMARY_REPORT_PAGE_WIDTH - RIGHT_MARGIN
    y_top = SUMMARY_REPORT_PAGE_HEIGHT - TOP_MARGIN

    draw_text(pdf, SUMMARY_REPORT_PAGE_WIDTH / 2, y_top + 4, "!!! JAI BABA SWAMI !!!", size=10, bold=True, align="center")
    draw_text(pdf, x_left, y_top - 16, format_generated_date(generated_date), size=8)
    draw_text(
        pdf,
        SUMMARY_REPORT_PAGE_WIDTH / 2,
        y_top - 16,
        f"MADHUCHAITANYA SUMMARY LIST {report_period.upper()}",
        size=10,
        bold=True,
        align="center",
    )
    draw_text(pdf, x_right - 90, y_top - 16, f"{delivered_from.upper()} POST", size=13, bold=True, align="center")

    table_top = y_top - 22
    col_widths = [175, 34, 42, 44, 44, 56, 80, 54, 78, 94, 84]
    headers = [
        "CENTER NAME",
        "HINDI",
        "ENGLISH",
        "GUJARATI",
        "MARATHI",
        "TOTAL VALID\nSUB",
        "SENT BY POST /\nHAND DELIVERY",
        "SIGNATURE",
        "VERIFIED BY &\nREMARKS",
        "DELIVERED TO",
        "DELIVERED\nFROM",
    ]
    x_positions = [x_left]
    for width in col_widths:
        x_positions.append(x_positions[-1] + width)

    header_height = 30
    row_height = 28
    y = table_top

    pdf.setLineWidth(0.45)
    pdf.setDash(2, 3)
    pdf.rect(x_left, y - header_height, x_right - x_left, header_height)
    for x in x_positions[1:-1]:
        pdf.line(x, y, x, y - header_height)
    for index, header in enumerate(headers):
        for line_index, line in enumerate(header.split("\n")):
            draw_text(
                pdf,
                x_positions[index] + col_widths[index] / 2,
                y - 12 - (line_index * 8),
                line,
                size=6,
                bold=True,
                align="center",
            )

    y -= header_height
    for row in rows:
        pdf.rect(x_left, y - row_height, x_right - x_left, row_height)
        for x in x_positions[1:-1]:
            pdf.line(x, y, x, y - row_height)

        center = row["center"]
        draw_text(pdf, x_positions[0] + 5, y - 17, clean_text(center.get("Center")), size=8)
        language_counts = row["language_counts"]
        numeric_values = [
            language_counts.get("HINDI", 0),
            language_counts.get("ENGLISH", 0),
            language_counts.get("GUJARATI", 0),
            language_counts.get("MARATHI", 0),
            row["total"],
        ]
        for value_index, value in enumerate(numeric_values, start=1):
            draw_text(
                pdf,
                x_positions[value_index] + col_widths[value_index] - 5,
                y - 17,
                str(value),
                size=8,
                align="right",
            )

        draw_text(pdf, x_positions[6] + 5, y - 17, "POST", size=8)
        draw_text(pdf, x_positions[9] + 5, y - 17, "BY POST", size=8)
        draw_wrapped_text(
            pdf,
            x_positions[10] + 4,
            y - 9,
            clean_text(center.get("DeliveredFrom")),
            col_widths[10] - 8,
            size=7,
            max_lines=2,
        )
        y -= row_height

    if page_number == total_pages:
        pdf.rect(x_left, y - 22, x_right - x_left, 22)
        for x in x_positions[1:-1]:
            pdf.line(x, y, x, y - 22)
        total_values = [
            totals.get("HINDI", 0),
            totals.get("ENGLISH", 0),
            totals.get("GUJARATI", 0),
            totals.get("MARATHI", 0),
            totals.get("TOTAL", 0),
        ]
        for value_index, value in enumerate(total_values, start=1):
            draw_text(
                pdf,
                x_positions[value_index] + col_widths[value_index] - 5,
                y - 14,
                str(value),
                size=8,
                align="right",
            )

    pdf.setDash(1, 5)
    pdf.setStrokeColor(colors.red)
    pdf.line(x_left, BOTTOM_MARGIN + 20, x_right, BOTTOM_MARGIN + 20)
    pdf.setStrokeColor(colors.black)
    pdf.setDash()
    draw_text(pdf, x_right, BOTTOM_MARGIN + 5, f"Page {page_number} of {total_pages}", size=8, align="right")
    pdf.showPage()


def draw_os_summary_page(
    pdf: canvas.Canvas,
    rows: list[dict[str, Any]],
    totals: dict[str, int],
    report_period: str,
    generated_date: date,
    page_number: int,
    total_pages: int,
) -> None:
    pdf.setPageSize(SUMMARY_REPORT_PAGE_SIZE)
    pdf.setStrokeColor(colors.black)
    pdf.setFillColor(colors.black)

    x_left = LEFT_MARGIN
    x_right = SUMMARY_REPORT_PAGE_WIDTH - RIGHT_MARGIN
    y_top = SUMMARY_REPORT_PAGE_HEIGHT - TOP_MARGIN

    draw_text(pdf, SUMMARY_REPORT_PAGE_WIDTH / 2, y_top + 4, "!!! JAI BABA SWAMI !!!", size=10, bold=True, align="center")
    draw_text(pdf, x_left - 20, y_top - 16, format_generated_date(generated_date), size=8)
    draw_text(
        pdf,
        SUMMARY_REPORT_PAGE_WIDTH / 2,
        y_top - 16,
        f"MADHUCHAITANYA SUMMARY LIST {report_period.upper()}",
        size=10,
        bold=True,
        align="center",
    )
    draw_text(pdf, x_right - 80, y_top - 16, "OS SUMMARY", size=11, bold=True, align="center")

    table_top = y_top - 22
    col_widths = [190, 34, 34, 42, 44, 44, 56, 78, 54, 78, 100, 75]
    headers = [
        "CENTER NAME",
        "BOX\nNO",
        "HINDI",
        "ENGLISH",
        "GUJARATI",
        "MARATHI",
        "TOTAL VALID\nSUB",
        "SENT BY POST /\nHAND DELIVERY",
        "SIGNATURE",
        "VERIFIED BY\n& REMARKS",
        "DELIVERED TO",
        "DELIVERED\nFROM",
    ]
    x_positions = [x_left - 20]
    for width in col_widths:
        x_positions.append(x_positions[-1] + width)

    header_height = 30
    row_height = 27
    y = table_top

    pdf.setLineWidth(0.45)
    pdf.setDash(2, 3)
    pdf.rect(x_positions[0], y - header_height, sum(col_widths), header_height)
    for x in x_positions[1:-1]:
        pdf.line(x, y, x, y - header_height)
    for index, header in enumerate(headers):
        for line_index, line in enumerate(header.split("\n")):
            draw_text(
                pdf,
                x_positions[index] + col_widths[index] / 2,
                y - 12 - (line_index * 8),
                line,
                size=6,
                bold=True,
                align="center",
            )

    y -= header_height
    for row in rows:
        pdf.rect(x_positions[0], y - row_height, sum(col_widths), row_height)
        for x in x_positions[1:-1]:
            pdf.line(x, y, x, y - row_height)

        center = row["center"]
        draw_text(pdf, x_positions[0] + 5, y - 17, clean_text(center.get("Center")), size=8)
        language_counts = row["language_counts"]
        numeric_values = [
            language_counts.get("HINDI", 0),
            language_counts.get("ENGLISH", 0),
            language_counts.get("GUJARATI", 0),
            language_counts.get("MARATHI", 0),
            row["total"],
        ]
        for value_index, value in enumerate(numeric_values, start=2):
            draw_text(
                pdf,
                x_positions[value_index] + col_widths[value_index] - 5,
                y - 17,
                str(value),
                size=8,
                align="right",
            )

        draw_wrapped_text(
            pdf,
            x_positions[7] + 4,
            y - 9,
            clean_text(center.get("Transport")),
            col_widths[7] - 8,
            size=7,
            max_lines=2,
        )
        draw_wrapped_text(
            pdf,
            x_positions[10] + 5,
            y - 9,
            clean_text(center.get("DeliveredAt")),
            col_widths[10] - 10,
            size=7,
            max_lines=2,
        )
        draw_wrapped_text(
            pdf,
            x_positions[11] + 4,
            y - 9,
            clean_text(center.get("DeliveredFrom")),
            col_widths[11] - 8,
            size=7,
            max_lines=2,
        )
        y -= row_height

    if page_number == total_pages:
        pdf.rect(x_positions[0], y - 22, sum(col_widths), 22)
        for x in x_positions[1:-1]:
            pdf.line(x, y, x, y - 22)
        total_values = [
            totals.get("HINDI", 0),
            totals.get("ENGLISH", 0),
            totals.get("GUJARATI", 0),
            totals.get("MARATHI", 0),
            totals.get("TOTAL", 0),
        ]
        for value_index, value in enumerate(total_values, start=2):
            draw_text(
                pdf,
                x_positions[value_index] + col_widths[value_index] - 5,
                y - 14,
                str(value),
                size=8,
                align="right",
            )

    pdf.setDash(1, 5)
    pdf.setStrokeColor(colors.red)
    pdf.line(x_positions[0], BOTTOM_MARGIN + 20, x_positions[0] + sum(col_widths), BOTTOM_MARGIN + 20)
    pdf.setStrokeColor(colors.black)
    pdf.setDash()
    draw_text(pdf, x_right, BOTTOM_MARGIN + 5, f"Page {page_number} of {total_pages}", size=8, align="right")
    pdf.showPage()


def build_center_labels_pdf(
    db: Session,
    delivered_from: str,
    subscription_end_date: date,
    label_text: str,
) -> bytes:
    centers = load_centers(db, delivered_from, CENTER_LISTING_EXCLUDED_TRANSPORTS)
    if not centers:
        raise HTTPException(status_code=404, detail=f"No centers found for DeliveredFrom {delivered_from}")

    subscriptions = load_subscriptions_for_centers(
        db,
        delivered_from,
        subscription_end_date,
        CENTER_LISTING_EXCLUDED_TRANSPORTS,
    )
    if not subscriptions:
        raise HTTPException(status_code=404, detail="No valid subscription records found for these filters.")

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=LABEL_REPORT_PAGE_SIZE)

    for index, row in enumerate(subscriptions):
        slot = index % LABELS_PER_PAGE
        if index > 0 and slot == 0:
            pdf.showPage()
        column = slot % LABEL_COLUMNS
        row_index = slot // LABEL_COLUMNS
        slot_x = LABEL_GAP_X + column * (LABEL_WIDTH + LABEL_GAP_X)
        slot_y = (
            LABEL_REPORT_PAGE_HEIGHT
            - LABEL_GAP_Y
            - LABEL_HEIGHT
            - row_index * (LABEL_HEIGHT + LABEL_GAP_Y)
        )
        draw_subscription_label(
            pdf,
            row,
            slot_x + LABEL_PRINT_INSET,
            slot_y + LABEL_PRINT_INSET,
            LABEL_WIDTH - (LABEL_PRINT_INSET * 2),
            LABEL_HEIGHT - (LABEL_PRINT_INSET * 2),
            label_text,
            subscription_end_date,
        )

    pdf.save()
    return buffer.getvalue()


def build_center_listing_pdf(
    db: Session,
    delivered_from: str,
    report_period: str,
    subscription_end_date: date,
    generated_date: date,
) -> bytes:
    centers = load_centers(db, delivered_from, CENTER_LISTING_EXCLUDED_TRANSPORTS)
    if not centers:
        raise HTTPException(status_code=404, detail=f"No centers found for DeliveredFrom {delivered_from}")

    subscriptions = load_subscriptions_for_centers(
        db,
        delivered_from,
        subscription_end_date,
        CENTER_LISTING_EXCLUDED_TRANSPORTS,
    )
    grouped_subscriptions = group_subscriptions_by_center(centers, subscriptions)

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=LISTING_REPORT_PAGE_SIZE)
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


def build_hand_delivery_pdf(
    db: Session,
    delivered_from: str,
    report_period: str,
    subscription_end_date: date,
    generated_date: date,
) -> bytes:
    summary_rows = load_hand_delivery_summary_rows(db, delivered_from, subscription_end_date)
    report_rows: list[dict[str, Any]] = []
    totals = {language: 0 for language in HAND_DELIVERY_LANGUAGES}
    totals["TOTAL"] = 0

    for row in summary_rows:
        language_counts = {language: int(row.get(language) or 0) for language in HAND_DELIVERY_LANGUAGES}
        row_total = sum(language_counts.values())
        if row_total == 0:
            continue

        for language, count in language_counts.items():
            totals[language] += count
        totals["TOTAL"] += row_total
        report_rows.append(
            {
                "center": row,
                "language_counts": language_counts,
                "total": row_total,
            }
        )

    if not report_rows:
        raise HTTPException(
            status_code=404,
            detail="No hand delivery report generated because matching centers have zero eligible subscriptions.",
        )

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=SUMMARY_REPORT_PAGE_SIZE)
    row_chunks = chunks(report_rows, HAND_DELIVERY_ROWS_PER_PAGE)
    total_pages = len(row_chunks)
    for page_index, page_rows in enumerate(row_chunks, start=1):
        draw_hand_delivery_page(
            pdf,
            page_rows,
            totals,
            delivered_from,
            report_period,
            generated_date,
            page_index,
            total_pages,
        )

    pdf.save()
    return buffer.getvalue()


def build_courier_summary_pdf(
    db: Session,
    delivered_from: str,
    report_period: str,
    subscription_end_date: date,
    transport_filters: list[dict[str, str]],
    top_right_text: str,
    generated_date: date,
) -> bytes:
    summary_rows = load_courier_summary_rows(
        db,
        delivered_from,
        subscription_end_date,
        transport_filters,
    )
    report_rows: list[dict[str, Any]] = []
    totals = {language: 0 for language in HAND_DELIVERY_LANGUAGES}
    totals["TOTAL"] = 0

    for row in summary_rows:
        language_counts = {language: int(row.get(language) or 0) for language in HAND_DELIVERY_LANGUAGES}
        row_total = sum(language_counts.values())
        if row_total == 0:
            continue

        for language, count in language_counts.items():
            totals[language] += count
        totals["TOTAL"] += row_total
        report_rows.append({"center": row, "language_counts": language_counts, "total": row_total})

    if not report_rows:
        raise HTTPException(
            status_code=404,
            detail="No courier summary generated because matching centers have zero eligible subscriptions.",
        )

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=SUMMARY_REPORT_PAGE_SIZE)
    row_chunks = chunks(report_rows, COURIER_SUMMARY_ROWS_PER_PAGE)
    total_pages = len(row_chunks)
    for page_index, page_rows in enumerate(row_chunks, start=1):
        draw_courier_summary_page(
            pdf,
            page_rows,
            totals,
            delivered_from,
            report_period,
            top_right_text,
            generated_date,
            page_index,
            total_pages,
        )

    pdf.save()
    return buffer.getvalue()


def build_post_summary_pdf(
    db: Session,
    delivered_from: str,
    report_period: str,
    subscription_end_date: date,
    generated_date: date,
) -> bytes:
    summary_rows = load_courier_summary_rows(
        db,
        delivered_from,
        subscription_end_date,
        [{"condition": "AND", "operator": "equals", "value": "POST"}],
    )
    report_rows: list[dict[str, Any]] = []
    totals = {language: 0 for language in HAND_DELIVERY_LANGUAGES}
    totals["TOTAL"] = 0

    for row in summary_rows:
        language_counts = {language: int(row.get(language) or 0) for language in HAND_DELIVERY_LANGUAGES}
        row_total = sum(language_counts.values())
        if row_total == 0:
            continue

        for language, count in language_counts.items():
            totals[language] += count
        totals["TOTAL"] += row_total
        report_rows.append({"center": row, "language_counts": language_counts, "total": row_total})

    if not report_rows:
        raise HTTPException(
            status_code=404,
            detail="No post report generated because matching centers have zero eligible subscriptions.",
        )

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=SUMMARY_REPORT_PAGE_SIZE)
    row_chunks = chunks(report_rows, POST_SUMMARY_ROWS_PER_PAGE)
    total_pages = len(row_chunks)
    for page_index, page_rows in enumerate(row_chunks, start=1):
        draw_post_summary_page(
            pdf,
            page_rows,
            totals,
            delivered_from,
            report_period,
            generated_date,
            page_index,
            total_pages,
        )

    pdf.save()
    return buffer.getvalue()


def build_post_labels_pdf(
    db: Session,
    delivered_from: str,
    subscription_end_date: date,
    label_text: str,
) -> bytes:
    subscriptions = load_post_label_subscriptions(db, delivered_from, subscription_end_date)
    if not subscriptions:
        raise HTTPException(status_code=404, detail="No post label records found for these filters.")

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=LABEL_REPORT_PAGE_SIZE)

    for index, row in enumerate(subscriptions):
        slot = index % POST_LABELS_PER_PAGE
        if index > 0 and slot == 0:
            pdf.showPage()
        column = slot % POST_LABEL_COLUMNS
        row_index = slot // POST_LABEL_COLUMNS
        slot_x = (
            POST_LABEL_MARGIN_X
            + column * (POST_LABEL_SLOT_WIDTH + POST_LABEL_GAP_X)
            + ((POST_LABEL_SLOT_WIDTH - POST_LABEL_WIDTH) / 2)
        )
        slot_y = (
            LABEL_REPORT_PAGE_HEIGHT
            - POST_LABEL_MARGIN_Y
            - POST_LABEL_SLOT_HEIGHT
            - row_index * (POST_LABEL_SLOT_HEIGHT + POST_LABEL_GAP_Y)
            + ((POST_LABEL_SLOT_HEIGHT - POST_LABEL_HEIGHT) / 2)
        )
        draw_post_subscription_label(
            pdf,
            row,
            slot_x,
            slot_y,
            POST_LABEL_WIDTH,
            POST_LABEL_HEIGHT,
            label_text,
        )

    pdf.save()
    return buffer.getvalue()


def build_os_summary_pdf(
    db: Session,
    delivered_from: str | None,
    report_period: str,
    subscription_end_date: date,
    transport: str,
    generated_date: date,
) -> bytes:
    summary_rows = load_os_summary_rows(db, delivered_from, subscription_end_date, transport)
    report_rows: list[dict[str, Any]] = []
    totals = {language: 0 for language in HAND_DELIVERY_LANGUAGES}
    totals["TOTAL"] = 0

    for row in summary_rows:
        language_counts = {language: int(row.get(language) or 0) for language in HAND_DELIVERY_LANGUAGES}
        row_total = sum(language_counts.values())
        if row_total == 0:
            continue

        for language, count in language_counts.items():
            totals[language] += count
        totals["TOTAL"] += row_total
        report_rows.append({"center": row, "language_counts": language_counts, "total": row_total})

    if not report_rows:
        raise HTTPException(
            status_code=404,
            detail="No OS summary generated because matching centers have zero eligible subscriptions.",
        )

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=SUMMARY_REPORT_PAGE_SIZE)
    row_chunks = chunks(report_rows, OS_SUMMARY_ROWS_PER_PAGE)
    total_pages = len(row_chunks)
    for page_index, page_rows in enumerate(row_chunks, start=1):
        draw_os_summary_page(
            pdf,
            page_rows,
            totals,
            report_period,
            generated_date,
            page_index,
            total_pages,
        )

    pdf.save()
    return buffer.getvalue()


def build_os_labels_pdf(
    db: Session,
    delivered_from: str | None,
    subscription_end_date: date,
    transport: str,
    label_text: str,
) -> bytes:
    subscriptions = load_os_label_subscriptions(db, delivered_from, subscription_end_date, transport)
    if not subscriptions:
        raise HTTPException(status_code=404, detail="No OS label records found for these filters.")

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=LABEL_REPORT_PAGE_SIZE)

    for index, row in enumerate(subscriptions):
        slot = index % OS_LABELS_PER_PAGE
        if index > 0 and slot == 0:
            pdf.showPage()
        column = slot % OS_LABEL_COLUMNS
        row_index = slot // OS_LABEL_COLUMNS
        slot_x = (
            OS_LABEL_MARGIN_X
            + column * (OS_LABEL_SLOT_WIDTH + OS_LABEL_GAP_X)
            + ((OS_LABEL_SLOT_WIDTH - OS_LABEL_WIDTH) / 2)
        )
        slot_y = (
            LABEL_REPORT_PAGE_HEIGHT
            - OS_LABEL_MARGIN_Y
            - OS_LABEL_SLOT_HEIGHT
            - row_index * (OS_LABEL_SLOT_HEIGHT + OS_LABEL_GAP_Y)
            + ((OS_LABEL_SLOT_HEIGHT - OS_LABEL_HEIGHT) / 2)
        )
        draw_os_subscription_label(
            pdf,
            row,
            slot_x,
            slot_y,
            OS_LABEL_WIDTH,
            OS_LABEL_HEIGHT,
            label_text,
        )

    pdf.save()
    return buffer.getvalue()


@router.get("/center-listing/pdf")
def center_listing_report_pdf(
    delivered_from: str = Query(..., min_length=1),
    report_period: str = Query(..., min_length=1),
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


@router.get("/post/pdf")
def post_report_pdf(
    delivered_from: str = Query(..., min_length=1),
    report_period: str = Query(..., min_length=1),
    subscription_end_date: date = Query(...),
    generated_date: date | None = Query(default=None),
    disposition: str = Query(default="inline", pattern="^(inline|attachment)$"),
    db: Session = Depends(get_db),
) -> Response:
    try:
        pdf_bytes = build_post_summary_pdf(
            db=db,
            delivered_from=delivered_from.strip(),
            report_period=report_period.strip(),
            subscription_end_date=subscription_end_date,
            generated_date=generated_date or date.today(),
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=500, detail=f"Database error while generating post report: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unable to generate post report: {exc}") from exc

    filename = f"{filename_slug(delivered_from)}-post-{filename_slug(report_period)}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="{quote(filename)}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/post-labels/pdf")
def post_labels_report_pdf(
    delivered_from: str = Query(..., min_length=1),
    subscription_end_date: date = Query(...),
    label_text: str = Query(default="MJ26", min_length=1),
    disposition: str = Query(default="inline", pattern="^(inline|attachment)$"),
    db: Session = Depends(get_db),
) -> Response:
    try:
        pdf_bytes = build_post_labels_pdf(
            db=db,
            delivered_from=delivered_from.strip(),
            subscription_end_date=subscription_end_date,
            label_text=label_text.strip(),
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=500, detail=f"Database error while generating post labels: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unable to generate post labels: {exc}") from exc

    filename = f"{filename_slug(delivered_from)}-post-labels-{filename_slug(label_text)}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="{quote(filename)}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/os-summary/pdf")
def os_summary_report_pdf(
    delivered_from: str | None = Query(default=None),
    report_period: str = Query(..., min_length=1),
    subscription_end_date: date = Query(...),
    generated_date: date | None = Query(default=None),
    disposition: str = Query(default="inline", pattern="^(inline|attachment)$"),
    db: Session = Depends(get_db),
) -> Response:
    try:
        pdf_bytes = build_os_summary_pdf(
            db=db,
            delivered_from=delivered_from.strip() if delivered_from and delivered_from.strip() else None,
            report_period=report_period.strip(),
            subscription_end_date=subscription_end_date,
            transport=OS_TRANSPORT_FILTER,
            generated_date=generated_date or date.today(),
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=500, detail=f"Database error while generating OS summary: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unable to generate OS summary: {exc}") from exc

    filename_prefix = delivered_from.strip() if delivered_from and delivered_from.strip() else "os"
    filename = f"{filename_slug(filename_prefix)}-summary-{filename_slug(report_period)}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="{quote(filename)}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/os-labels/pdf")
def os_labels_report_pdf(
    delivered_from: str | None = Query(default=None),
    subscription_end_date: date = Query(...),
    label_text: str = Query(..., min_length=1),
    disposition: str = Query(default="inline", pattern="^(inline|attachment)$"),
    db: Session = Depends(get_db),
) -> Response:
    try:
        pdf_bytes = build_os_labels_pdf(
            db=db,
            delivered_from=delivered_from.strip() if delivered_from and delivered_from.strip() else None,
            subscription_end_date=subscription_end_date,
            transport=OS_TRANSPORT_FILTER,
            label_text=label_text.strip(),
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=500, detail=f"Database error while generating OS labels: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unable to generate OS labels: {exc}") from exc

    filename_prefix = delivered_from.strip() if delivered_from and delivered_from.strip() else "os"
    filename = f"{filename_slug(filename_prefix)}-labels-{filename_slug(label_text)}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="{quote(filename)}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/courier-summary/pdf")
def courier_summary_report_pdf(
    delivered_from: str = Query(..., min_length=1),
    report_period: str = Query(..., min_length=1),
    subscription_end_date: date = Query(...),
    top_right_text: str = Query(..., min_length=1),
    transport_filters: str | None = Query(default=None),
    generated_date: date | None = Query(default=None),
    disposition: str = Query(default="inline", pattern="^(inline|attachment)$"),
    db: Session = Depends(get_db),
) -> Response:
    try:
        pdf_bytes = build_courier_summary_pdf(
            db=db,
            delivered_from=delivered_from.strip(),
            report_period=report_period.strip(),
            subscription_end_date=subscription_end_date,
            transport_filters=parse_transport_filters(transport_filters),
            top_right_text=top_right_text.strip(),
            generated_date=generated_date or date.today(),
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=500, detail=f"Database error while generating courier summary: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unable to generate courier summary: {exc}") from exc

    filename = f"{filename_slug(delivered_from)}-courier-summary-{filename_slug(report_period)}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="{quote(filename)}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/hand-delivery/pdf")
def hand_delivery_report_pdf(
    delivered_from: str = Query(..., min_length=1),
    report_period: str = Query(..., min_length=1),
    subscription_end_date: date = Query(...),
    generated_date: date | None = Query(default=None),
    disposition: str = Query(default="inline", pattern="^(inline|attachment)$"),
    db: Session = Depends(get_db),
) -> Response:
    try:
        pdf_bytes = build_hand_delivery_pdf(
            db=db,
            delivered_from=delivered_from.strip(),
            report_period=report_period.strip(),
            subscription_end_date=subscription_end_date,
            generated_date=generated_date or date.today(),
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=500, detail=f"Database error while generating hand delivery report: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unable to generate hand delivery report: {exc}") from exc

    filename = f"{filename_slug(delivered_from)}-hand-delivery-{filename_slug(report_period)}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="{quote(filename)}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/center-labels/pdf")
def center_labels_report_pdf(
    delivered_from: str = Query(..., min_length=1),
    subscription_end_date: date = Query(...),
    label_text: str = Query(default="MJ26", min_length=1),
    disposition: str = Query(default="inline", pattern="^(inline|attachment)$"),
    db: Session = Depends(get_db),
) -> Response:
    try:
        pdf_bytes = build_center_labels_pdf(
            db=db,
            delivered_from=delivered_from.strip(),
            subscription_end_date=subscription_end_date,
            label_text=label_text.strip(),
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=500, detail=f"Database error while generating labels: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unable to generate labels: {exc}") from exc

    filename = f"{filename_slug(delivered_from)}-labels-{filename_slug(label_text)}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="{quote(filename)}"',
            "Cache-Control": "no-store",
        },
    )
