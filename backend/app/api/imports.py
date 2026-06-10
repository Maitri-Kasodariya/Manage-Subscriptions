import json
from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import APIRouter, File, Form, HTTPException, UploadFile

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


@router.post("/validate")
async def validate_import(file: UploadFile = File(...), mapping: str = Form(...)) -> dict[str, Any]:
    content = await file.read()
    df = read_excel_file(file, content)
    clean_mapping = parse_mapping(mapping, [str(column) for column in df.columns.tolist()])
    validation = validate_import_rows(df, clean_mapping)

    return {
        "filename": file.filename,
        "mapping": clean_mapping,
        "summary": validation.summary,
        "rows": validation.rows,
        "checks_followed": validation.checks_followed,
    }
