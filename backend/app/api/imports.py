import json
from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.import_validation import validate_import_rows


router = APIRouter(prefix="/imports", tags=["imports"])

ALLOWED_EXTENSIONS = {".xlsx", ".xls"}
SUBSCRIPTION_COLUMNS = {
    "Subscription_No",
    "Receipt_No",
    "Subscription_Type",
    "Renewal_No",
    "Language",
    "Title",
    "FName",
    "MName",
    "LName",
    "Address",
    "Center",
    "City",
    "State",
    "Country",
    "Pin",
    "Contact_Person",
    "PhoneNo",
    "MobileNo",
    "Booked_at_center",
    "Subscription_No_of_year",
    "Sub_StartDate",
    "Sub_ExpDate",
    "Sub_NoOfCopies",
    "Copy_Issued",
    "Comments",
    "Remarks",
    "ACC",
    "Remarks2",
    "Remarks3",
    "DeliveredAt",
    "DeliveredFrom",
    "Transport",
    "AbbL",
    "AbblLastCopy",
    "SubStopStatus",
    "SubStopComment",
    "ReceiptDate",
    "LoginUser",
    "LastUpdatedDate",
    "SadhakEmailid",
    "MCCordName",
    "MCCordPhno",
    "MCCordEmailid",
    "DataVerificationLogin",
    "DataVerificationDate",
}
SUBSCRIPTION_COLUMN_LIST = list(SUBSCRIPTION_COLUMNS)


def clean_cell_value(value: Any) -> Any:
    if pd.isna(value):
        return None

    if hasattr(value, "isoformat"):
        return value.isoformat()

    if hasattr(value, "item"):
        return value.item()

    return value


def dataframe_preview(df: pd.DataFrame) -> list[dict[str, Any]]:
    preview_rows = []
    for row in df.head(50).to_dict(orient="records"):
        preview_rows.append({str(key): clean_cell_value(value) for key, value in row.items()})
    return preview_rows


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


def parse_mapping(mapping: str, excel_columns: list[str]) -> dict[str, str]:
    try:
        raw_mapping = json.loads(mapping)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Mapping must be valid JSON") from exc

    if not isinstance(raw_mapping, dict):
        raise HTTPException(status_code=400, detail="Mapping must be a JSON object")

    available_columns = set(excel_columns)
    clean_mapping: dict[str, str] = {}
    invalid_fields: list[str] = []
    invalid_columns: list[str] = []

    for field, column in raw_mapping.items():
        field_name = str(field)
        column_name = str(column) if column else ""

        if field_name not in SUBSCRIPTION_COLUMNS:
            invalid_fields.append(field_name)
            continue

        if column_name and column_name not in available_columns:
            invalid_columns.append(column_name)
            continue

        clean_mapping[field_name] = column_name

    if invalid_fields:
        raise HTTPException(status_code=400, detail=f"Unsupported subscription fields: {', '.join(invalid_fields)}")

    if invalid_columns:
        raise HTTPException(status_code=400, detail=f"Mapped Excel columns not found: {', '.join(invalid_columns)}")

    return clean_mapping


def normalize_commit_value(value: Any) -> Any:
    if value == "":
        return None
    return value


def clean_commit_data(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Row values must be an object")

    cleaned: dict[str, Any] = {}
    for key, value in data.items():
        field = str(key)
        if field in SUBSCRIPTION_COLUMNS:
            cleaned[field] = normalize_commit_value(value)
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


def enforce_existing_renewal_subscriptions(validation: Any, db: Session) -> None:
    for row in validation.rows:
        if row.get("status") != "Renewal":
            continue

        subscription_no = row.get("cleaned_data", {}).get("Subscription_No")
        if subscription_no is None or str(subscription_no).strip() == "":
            row["status"] = "Review Required"
            row.setdefault("errors", []).append("Subscription_No is required before marking row as Renewal")
            continue

        if not row_exists(db, str(subscription_no).strip()):
            row["status"] = "Review Required"
            row.setdefault("errors", []).append(
                f"Subscription_No {subscription_no} does not exist in database, so this row cannot be marked as Renewal"
            )

    validation.summary = {
        "total_rows": len(validation.rows),
        "review_required_rows": sum(1 for row in validation.rows if row.get("status") == "Review Required"),
        "new_rows": sum(1 for row in validation.rows if row.get("status") == "New"),
        "renewal_rows": sum(1 for row in validation.rows if row.get("status") == "Renewal"),
    }


@router.post("/preview")
async def preview_import(file: UploadFile = File(...)) -> dict[str, Any]:
    content = await file.read()
    df = read_excel_file(file, content)

    return {
        "filename": file.filename,
        "columns": [str(column) for column in df.columns.tolist()],
        "rows": dataframe_preview(df),
        "total_rows": int(len(df)),
        "preview_rows": int(min(len(df), 50)),
    }


@router.post("/read")
async def read_import(file: UploadFile = File(...)) -> dict[str, Any]:
    content = await file.read()
    df = read_excel_file(file, content)

    rows = []
    for row in df.to_dict(orient="records"):
        rows.append({str(key): clean_cell_value(value) for key, value in row.items()})

    return {
        "filename": file.filename,
        "columns": [str(column) for column in df.columns.tolist()],
        "rows": rows,
        "total_rows": int(len(df)),
    }


@router.get("/subscriptions/{subscription_no}/exists")
def subscription_exists(subscription_no: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"subscription_no": subscription_no, "exists": row_exists(db, subscription_no)}


@router.post("/validate")
async def validate_import(
    file: UploadFile = File(...),
    mapping: str = Form(...),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    content = await file.read()
    df = read_excel_file(file, content)
    clean_mapping = parse_mapping(mapping, [str(column) for column in df.columns.tolist()])
    validation = validate_import_rows(df, clean_mapping)
    enforce_existing_renewal_subscriptions(validation, db)

    return {
        "filename": file.filename,
        "mapping": clean_mapping,
        "summary": validation.summary,
        "rows": validation.rows,
        "checks_followed": validation.checks_followed,
    }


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
