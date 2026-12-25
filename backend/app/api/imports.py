import base64
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.styles import PatternFill
from openpyxl.styles.colors import COLOR_INDEX
import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import DateTime, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.subscription import Subscription


router = APIRouter(prefix="/imports", tags=["imports"])

ALLOWED_EXTENSIONS = {".xlsx", ".xls"}
SUBSCRIPTION_COLUMN_LIST = [column.name for column in Subscription.__table__.columns]
SUBSCRIPTION_COLUMNS = set(SUBSCRIPTION_COLUMN_LIST)
SUBSCRIPTION_DATETIME_COLUMNS = {
    column.name for column in Subscription.__table__.columns if isinstance(column.type, DateTime)
}

STATUS_ROW_FILLS = {
    "committed": PatternFill(start_color="E2F0D9", end_color="E2F0D9", fill_type="solid"),
    "issue": PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid"),
    "failed": PatternFill(start_color="FFE4E1", end_color="FFE4E1", fill_type="solid"),
}

STATUS_LABELS = {
    "committed": "Committed",
    "issue": "Validation Issue",
    "failed": "Failed",
    "pending": "Pending",
}


class RenewalStatusExportRequest(BaseModel):
    filename: str | None = None
    columns: list[str]
    rows: list[dict[str, Any]]
    row_statuses: list[str] = []


def clean_cell_value(value: Any) -> Any:
    if pd.isna(value):
        return None

    if hasattr(value, "isoformat"):
        return value.isoformat()

    if hasattr(value, "item"):
        return value.item()

    return value


def read_excel_file(file: UploadFile, content: bytes) -> pd.DataFrame:
    extension = Path(file.filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only .xlsx and .xls files are supported")

    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    try:
        df = pd.read_excel(BytesIO(content))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to read Excel file: {exc}") from exc

    df.columns = [str(column) for column in df.columns.tolist()]
    return df


def normalize_commit_value(value: Any) -> Any:
    if value == "":
        return None
    return value


def normalize_commit_date(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if isinstance(value, str):
        text_val = value.strip()
        if not text_val:
            return None
        try:
            return datetime.fromisoformat(text_val.replace("Z", "+00:00"))
        except ValueError:
            pass
        for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y %H:%M:%S", "%d/%m/%Y %H:%M:%S"):
            try:
                return datetime.strptime(text_val, fmt)
            except ValueError:
                continue
        raise ValueError(f"Invalid date value '{value}'")
    raise ValueError(f"Invalid date value '{value}'")


def clean_commit_data(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Row values must be an object")

    cleaned: dict[str, Any] = {}
    for key, value in data.items():
        field = str(key)
        if field in SUBSCRIPTION_COLUMNS:
            normalized = normalize_commit_value(value)
            if field in SUBSCRIPTION_DATETIME_COLUMNS:
                normalized = normalize_commit_date(normalized)
            cleaned[field] = normalized
    return cleaned


def require_subscription_no(values: dict[str, Any]) -> str:
    subscription_no = values.get("Subscription_No")
    if subscription_no is None or str(subscription_no).strip() == "":
        raise ValueError("Subscription_No is required to commit this row")
    return str(subscription_no).strip()


def row_exists(db: Session, subscription_no: str) -> bool:
    existing = db.execute(
        text("SELECT 1 FROM [dbo].[Subscription_New] WHERE [Subscription_No] = :subscription_no"),
        {"subscription_no": subscription_no},
    ).scalar_one_or_none()
    return existing is not None


def insert_subscription(db: Session, values: dict[str, Any]) -> None:
    subscription_no = require_subscription_no(values)
    if row_exists(db, subscription_no):
        raise ValueError(f"Subscription_No {subscription_no} already exists")

    columns = [column for column in SUBSCRIPTION_COLUMN_LIST if column in values]
    quoted_columns = ", ".join(f"[{column}]" for column in columns)
    placeholders = ", ".join(f":{column}" for column in columns)
    db.execute(
        text(f"INSERT INTO [dbo].[Subscription_New] ({quoted_columns}) VALUES ({placeholders})"),
        {column: values.get(column) for column in columns},
    )


def update_subscription(db: Session, values: dict[str, Any]) -> None:
    subscription_no = require_subscription_no(values)
    if not row_exists(db, subscription_no):
        raise ValueError(f"Subscription_No {subscription_no} was not found for renewal update")

    update_columns = [column for column in SUBSCRIPTION_COLUMN_LIST if column in values and column != "Subscription_No"]
    if not update_columns:
        raise ValueError("No editable values were provided for update")

    assignments = ", ".join(f"[{column}] = :{column}" for column in update_columns)
    params = {column: values.get(column) for column in update_columns}
    params["Subscription_No"] = subscription_no
    db.execute(
        text(f"UPDATE [dbo].[Subscription_New] SET {assignments} WHERE [Subscription_No] = :Subscription_No"),
        params,
    )


def classify_rgb_hex(rgb_hex: str) -> str | None:
    cleaned = rgb_hex.strip().upper()
    if cleaned == "00000000":
        return None
    if len(cleaned) == 8:
        cleaned = cleaned[2:]
    if len(cleaned) != 6:
        return None
    try:
        r = int(cleaned[0:2], 16)
        g = int(cleaned[2:4], 16)
        b = int(cleaned[4:6], 16)
    except ValueError:
        return None

    if r >= 180 and g >= 180 and abs(r - g) <= 65 and min(r, g) - b >= 25:
        return "yellow"
    if g >= 100 and (g - r) >= 10 and (g - b) >= 15:
        return "green"
    return None


def classify_cell_fill(cell: Any) -> str | None:
    fill = getattr(cell, "fill", None)
    if not fill or not fill.fill_type or fill.fill_type == "none":
        return None

    color = fill.start_color or fill.fgColor
    if not color:
        return None

    if color.type == "rgb" and color.rgb:
        return classify_rgb_hex(str(color.rgb))
    if color.type == "indexed" and color.indexed is not None:
        if 0 <= color.indexed < len(COLOR_INDEX):
            return classify_rgb_hex(COLOR_INDEX[color.indexed])
        return None
    if color.type == "theme" and color.theme is not None:
        if color.theme == 7:
            return "yellow"
        if color.theme == 9:
            return "green"
    return None


def extract_excel_row_colors(
    filename: str | None,
    content: bytes,
    row_count: int,
    col_count: int,
) -> list[str | None]:
    if row_count <= 0:
        return []
    if Path(filename or "").suffix.lower() != ".xlsx":
        return [None] * row_count

    workbook = load_workbook(BytesIO(content), data_only=True)
    try:
        worksheet = workbook.active
        if worksheet is None:
            return [None] * row_count

        colors: list[str | None] = []
        max_col = max(col_count, 1)
        for row in worksheet.iter_rows(min_row=2, max_row=row_count + 1, min_col=1, max_col=max_col):
            yellow_count = 0
            green_count = 0
            for cell in row:
                cell_color = classify_cell_fill(cell)
                if cell_color == "yellow":
                    yellow_count += 1
                elif cell_color == "green":
                    green_count += 1

            if yellow_count == 0 and green_count == 0:
                colors.append(None)
            elif yellow_count >= green_count:
                colors.append("yellow")
            else:
                colors.append("green")

        while len(colors) < row_count:
            colors.append(None)
        return colors[:row_count]
    finally:
        workbook.close()


@router.post("/read")
async def read_import(file: UploadFile = File(...)) -> dict[str, Any]:
    content = await file.read()
    df = read_excel_file(file, content)

    rows = []
    for row in df.to_dict(orient="records"):
        rows.append({str(key): clean_cell_value(value) for key, value in row.items()})

    row_colors = extract_excel_row_colors(file.filename, content, len(rows), len(df.columns))

    return {
        "filename": file.filename,
        "columns": [str(column) for column in df.columns.tolist()],
        "rows": rows,
        "row_colors": row_colors,
        "total_rows": int(len(df)),
    }


@router.get("/subscriptions/{subscription_no}/exists")
def subscription_exists(subscription_no: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"subscription_no": subscription_no, "exists": row_exists(db, subscription_no)}


@router.post("/commit")
def commit_import(payload: dict[str, Any], db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = payload.get("rows")
    if not isinstance(rows, list):
        raise HTTPException(status_code=400, detail="rows must be a list")

    results: list[dict[str, Any]] = []
    success_count = 0
    failed_count = 0

    for row in rows:
        row_number = row.get("row_number") if isinstance(row, dict) else None
        status = str(row.get("status", "")).strip() if isinstance(row, dict) else ""

        try:
            if not isinstance(row, dict):
                raise ValueError("Row must be an object")
            if status not in {"New", "Renewal"}:
                raise ValueError("Only New and Renewal rows can be committed")

            values = clean_commit_data(row.get("values"))
            with db.begin_nested():
                if status == "New":
                    insert_subscription(db, values)
                    action = "created"
                else:
                    update_subscription(db, values)
                    action = "updated"

            success_count += 1
            results.append({"row_number": row_number, "status": "success", "action": action, "error": None})
        except (ValueError, SQLAlchemyError) as exc:
            failed_count += 1
            results.append({"row_number": row_number, "status": "failed", "action": None, "error": str(exc)})

    if success_count > 0:
        db.commit()
    else:
        db.rollback()

    return {
        "summary": {
            "requested_rows": len(rows),
            "success_count": success_count,
            "failed_count": failed_count,
        },
        "results": results,
    }


@router.post("/export-status-excel")
def export_renewal_status_excel(payload: RenewalStatusExportRequest) -> dict[str, str]:
    if not payload.columns:
        raise HTTPException(status_code=400, detail="At least one column is required to export Excel")

    export_columns = [*payload.columns]
    if "Renewal_Status" not in export_columns:
        export_columns.append("Renewal_Status")

    normalized_statuses = [
        (payload.row_statuses[index].strip().lower() if index < len(payload.row_statuses) and payload.row_statuses[index] else "pending")
        for index in range(len(payload.rows))
    ]
    export_rows = [
        {**row, "Renewal_Status": STATUS_LABELS.get(normalized_statuses[index], "Pending")}
        for index, row in enumerate(payload.rows)
    ]

    stem = Path(payload.filename or "renewal-import").stem or "renewal-import"
    output_filename = f"{stem}_renewal_status.xlsx"

    buffer = BytesIO()
    dataframe = pd.DataFrame(export_rows, columns=export_columns)
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        dataframe.to_excel(writer, index=False, sheet_name="Sheet1")
        worksheet = writer.sheets["Sheet1"]
        for row_idx, status in enumerate(normalized_statuses, start=2):
            fill = STATUS_ROW_FILLS.get(status)
            if not fill:
                continue
            for col_idx in range(1, len(export_columns) + 1):
                worksheet.cell(row=row_idx, column=col_idx).fill = fill

    return {
        "filename": output_filename,
        "content_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "base64": base64.b64encode(buffer.getvalue()).decode("ascii"),
    }
