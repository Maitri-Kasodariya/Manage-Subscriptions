from __future__ import annotations

import base64
from io import BytesIO
import json
from pathlib import Path
import re
from typing import Any

import pandas as pd
from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.api.imports import ALLOWED_EXTENSIONS, clean_cell_value


router = APIRouter(prefix="/excel-management", tags=["excel-management"])

NEW_COLUMNS = [
    "Subscription_no",
    "Receipt_No",
    "Subscription_Type",
    "Renewal_No",
    "Language",
    "Title",
    "FNAME",
    "MNAME",
    "LNAME",
    "Address",
    "Center",
    "City",
    "State",
    "Country",
    "Pin",
    "Contact_Person",
    "PhoneNo",
    "MobileNo",
    "Booked_At_Center",
    "Subscription_No_of_year",
    "Sub_StartDate",
    "Sub_ExpDate",
    "Sub_NoOfCopies",
    "Copy_Issued",
    "Comments",
    "Remarks",
    "ACC",
]

RENEWAL_COLUMNS = [
    "subscription_no",
    "ReceiptNo",
    "Subscription_Type",
    "center",
    "language",
    "Title",
    "fname",
    "mname",
    "lname",
    "address",
    "pin",
    "City",
    "State",
    "Country",
    "SadhakPhoneNo",
    "SadhakMobileno",
    "NoOf",
    "Copy_Issued",
    "Remarks",
    "ACCOUNTNO",
    "BOOKED AT CENTER",
]

PREVIEW_LIMIT = 100


def normalize_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def normalize_text(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


FIELD_ALIASES: dict[str, list[str]] = {
    "receipt_no": ["receipt no", "receipt number", "receipt"],
    "subscription_type": ["subscription type", "type", "new renewal", "new/renewal"],
    "subscription_years": ["subscription no of year", "subscription_no_of_year", "noof", "no of", "years"],
    "subscription_no": ["subscription no", "subscription number", "sub no", "sub number"],
    "language": ["language", "lang"],
    "title": ["title"],
    "first_name": ["firstname", "first name", "fname", "f name"],
    "middle_name": ["middlename", "middle name", "mname", "m name"],
    "last_name": ["lastname", "last name", "surname", "lname", "l name"],
    "address": ["address", "addr", "unnamed 8"],
    "booked_at_center": ["booked at center", "booked at centre", "booked_at_center", "booked centre"],
    "center": ["centre", "center", "centre name", "center name"],
    "city": ["city"],
    "state": ["state"],
    "country": ["country"],
    "pin": ["pin", "pincode", "postal code", "zip"],
    "phone": ["contact 1", "phone", "phone no", "phoneno", "sadhakphoneno"],
    "mobile": ["contact 2", "mobile", "mobile no", "mobileno", "sadhakmobileno"],
    "start_date": ["sub startdate", "sub_startdate", "start date", "subscription start date"],
    "expiry_date": ["sub expdate", "sub_expdate", "expiry date", "subscription expiry date"],
    "copies": ["sub noofcopies", "sub_noofcopies", "copies", "no of copies"],
    "copy_issued": ["copy issued", "copy_issued"],
    "comments": ["comments"],
    "additional_remarks": ["additional remarks", "additionalremarks", "additional remarks email", "email etc"],
    "remarks": ["remarks", "remarks if any changes"],
    "account": ["account number", "accountno", "account no", "acc"],
    "record_no": ["recordno", "record no"],
}


def find_column(columns: list[str], aliases: list[str]) -> str | None:
    normalized_aliases = [normalize_header(alias) for alias in aliases]
    for column in columns:
        normalized_column = normalize_header(column)
        if normalized_column in normalized_aliases:
            return column
    for column in columns:
        normalized_column = normalize_header(column)
        if any(alias and alias in normalized_column for alias in normalized_aliases):
            return column
    return None


def build_mapping(columns: list[str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    used_columns: set[str] = set()
    for field, aliases in FIELD_ALIASES.items():
        column = find_column([column for column in columns if column not in used_columns], aliases)
        if column:
            mapping[field] = column
            used_columns.add(column)
    return mapping


def row_value(row: dict[str, Any], mapping: dict[str, str], field: str) -> Any:
    column = mapping.get(field)
    if not column:
        return None
    return clean_cell_value(row.get(column))


def combined_remarks(row: dict[str, Any], mapping: dict[str, str]) -> str | None:
    values = [
        normalize_text(row_value(row, mapping, "remarks")),
        normalize_text(row_value(row, mapping, "additional_remarks")),
    ]
    joined = " | ".join(value for value in values if value)
    return joined or None


def uppercase_text_values(row: dict[str, Any]) -> dict[str, Any]:
    return {key: value.upper() if isinstance(value, str) else value for key, value in row.items()}


def normalize_language_value(value: Any) -> Any:
    if isinstance(value, str) and value.strip().casefold() == "gujrati":
        return "GUJARATI"
    return value


def classify_subscription_type(value: Any) -> str | None:
    normalized = normalize_text(value).lower()
    if not normalized:
        return None
    if "renew" in normalized or normalized in {"r", "old"}:
        return "renewal"
    if "new" in normalized or normalized in {"n", "fresh"}:
        return "new"
    return None


def build_new_row(
    row: dict[str, Any],
    mapping: dict[str, str],
    subscription_no_override: str | None = None,
) -> dict[str, Any]:
    subscription_no = (
        subscription_no_override
        if subscription_no_override is not None
        else row_value(row, mapping, "subscription_no")
    )
    return uppercase_text_values(
        {
            "Subscription_no": subscription_no,
            "Receipt_No": row_value(row, mapping, "receipt_no"),
            "Subscription_Type": "NEW",
            "Renewal_No": None,
            "Language": normalize_language_value(row_value(row, mapping, "language")),
            "Title": row_value(row, mapping, "title"),
            "FNAME": row_value(row, mapping, "first_name"),
            "MNAME": row_value(row, mapping, "middle_name"),
            "LNAME": row_value(row, mapping, "last_name"),
            "Address": row_value(row, mapping, "address"),
            "Center": row_value(row, mapping, "center"),
            "City": row_value(row, mapping, "city"),
            "State": row_value(row, mapping, "state"),
            "Country": row_value(row, mapping, "country"),
            "Pin": row_value(row, mapping, "pin"),
            "Contact_Person": None,
            "PhoneNo": row_value(row, mapping, "phone"),
            "MobileNo": row_value(row, mapping, "mobile"),
            "Booked_At_Center": row_value(row, mapping, "booked_at_center"),
            "Subscription_No_of_year": row_value(row, mapping, "subscription_years"),
            "Sub_StartDate": row_value(row, mapping, "start_date"),
            "Sub_ExpDate": row_value(row, mapping, "expiry_date"),
            "Sub_NoOfCopies": row_value(row, mapping, "copies"),
            "Copy_Issued": row_value(row, mapping, "copy_issued"),
            "Comments": row_value(row, mapping, "comments"),
            "Remarks": combined_remarks(row, mapping),
            "ACC": row_value(row, mapping, "account"),
        }
    )


def build_renewal_row(
    row: dict[str, Any],
    mapping: dict[str, str],
    subscription_no_override: str | None = None,
) -> dict[str, Any]:
    subscription_no = (
        subscription_no_override
        if subscription_no_override is not None
        else row_value(row, mapping, "subscription_no")
    )
    return {
        "subscription_no": subscription_no,
        "ReceiptNo": row_value(row, mapping, "receipt_no"),
        "Subscription_Type": "RENEWAL",
        "center": row_value(row, mapping, "center"),
        "language": normalize_language_value(row_value(row, mapping, "language")),
        "Title": row_value(row, mapping, "title"),
        "fname": row_value(row, mapping, "first_name"),
        "mname": row_value(row, mapping, "middle_name"),
        "lname": row_value(row, mapping, "last_name"),
        "address": row_value(row, mapping, "address"),
        "pin": row_value(row, mapping, "pin"),
        "City": row_value(row, mapping, "city"),
        "State": row_value(row, mapping, "state"),
        "Country": row_value(row, mapping, "country"),
        "SadhakPhoneNo": row_value(row, mapping, "phone"),
        "SadhakMobileno": row_value(row, mapping, "mobile"),
        "NoOf": row_value(row, mapping, "subscription_years"),
        "Copy_Issued": row_value(row, mapping, "copy_issued"),
        "Remarks": combined_remarks(row, mapping),
        "ACCOUNTNO": row_value(row, mapping, "account"),
        "BOOKED AT CENTER": row_value(row, mapping, "booked_at_center"),
    }


def excel_file_payload(rows: list[dict[str, Any]], columns: list[str], filename: str) -> dict[str, str]:
    buffer = BytesIO()
    dataframe = pd.DataFrame(rows, columns=columns)
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        dataframe.to_excel(writer, index=False, sheet_name="Sheet1")
    return {
        "filename": filename,
        "content_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "base64": base64.b64encode(buffer.getvalue()).decode("ascii"),
    }


def with_source(row: dict[str, Any], source_file: str, row_number: int) -> dict[str, Any]:
    return {"source_file": source_file, "row_number": row_number, **row}


def parse_default_classification(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip().lower()
    if not normalized:
        return None
    if normalized not in {"new", "renewal"}:
        raise HTTPException(status_code=400, detail="default_classification must be 'new' or 'renewal'")
    return normalized


def parse_row_classifications(raw: str | None) -> dict[str, str]:
    if not raw or not raw.strip():
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="row_classifications must be valid JSON") from exc
    if not isinstance(parsed, dict):
        raise HTTPException(status_code=400, detail="row_classifications must be a JSON object")

    cleaned: dict[str, str] = {}
    for key, value in parsed.items():
        if value is None:
            continue
        normalized = str(value).strip().lower()
        if not normalized:
            continue
        if normalized not in {"new", "renewal"}:
            raise HTTPException(status_code=400, detail=f"Invalid classification '{value}' for row '{key}'")
        cleaned[str(key)] = normalized
    return cleaned


def parse_subscription_no_overrides(raw: str | None) -> dict[str, str]:
    if not raw or not raw.strip():
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="subscription_no_overrides must be valid JSON") from exc
    if not isinstance(parsed, dict):
        raise HTTPException(status_code=400, detail="subscription_no_overrides must be a JSON object")

    cleaned: dict[str, str] = {}
    for key, value in parsed.items():
        if value is None:
            continue
        normalized = str(value).strip()
        if normalized:
            cleaned[str(key)] = normalized
    return cleaned


def build_unclassified_row(
    row_dict: dict[str, Any],
    mapping: dict[str, str],
    source_file: str,
    row_number: int,
    raw_subscription_type: Any,
) -> dict[str, Any]:
    if "subscription_type" not in mapping:
        reason = "missing_column"
    elif not normalize_text(raw_subscription_type):
        reason = "empty"
    else:
        reason = "unrecognized"

    name_parts = [
        normalize_text(row_value(row_dict, mapping, "first_name")),
        normalize_text(row_value(row_dict, mapping, "middle_name")),
        normalize_text(row_value(row_dict, mapping, "last_name")),
    ]
    return {
        "key": f"{source_file}::{row_number}",
        "source_file": source_file,
        "row_number": row_number,
        "subscription_type": raw_subscription_type,
        "reason": reason,
        "subscription_no": row_value(row_dict, mapping, "subscription_no"),
        "receipt_no": row_value(row_dict, mapping, "receipt_no"),
        "name": " ".join(part for part in name_parts if part) or None,
        "center": row_value(row_dict, mapping, "center"),
        "city": row_value(row_dict, mapping, "city"),
        "mobile": row_value(row_dict, mapping, "mobile"),
    }


HEADER_SCAN_LIMIT = 50


def deduplicate_headers(raw_headers: list[Any]) -> list[str]:
    seen: dict[str, int] = {}
    columns: list[str] = []
    for index, raw_header in enumerate(raw_headers):
        base = normalize_text(clean_cell_value(raw_header)) or f"Unnamed: {index}"
        count = seen.get(base, 0)
        seen[base] = count + 1
        columns.append(base if count == 0 else f"{base}.{count}")
    return columns


def read_excel_with_detected_header(file: UploadFile, content: bytes) -> tuple[pd.DataFrame, int]:
    extension = Path(file.filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only .xlsx and .xls files are supported")

    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    try:
        raw_df = pd.read_excel(BytesIO(content), header=None)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to read Excel file: {exc}") from exc

    if raw_df.empty:
        return pd.DataFrame(), 2

    best_idx = 0
    best_score = (-1, -1, -1)
    scan_rows = min(len(raw_df), HEADER_SCAN_LIMIT)
    for idx in range(scan_rows):
        row_values = [normalize_text(clean_cell_value(value)) for value in raw_df.iloc[idx].tolist()]
        non_empty_values = [value for value in row_values if value]
        if len(non_empty_values) < 2:
            continue
        mapping = build_mapping(non_empty_values)
        score = (len(mapping), 1 if "subscription_type" in mapping else 0, len(non_empty_values))
        if score > best_score:
            best_score = score
            best_idx = idx

    header_idx = best_idx if best_score[0] >= 2 else 0
    data_df = raw_df.iloc[header_idx + 1 :].copy()
    data_df.columns = deduplicate_headers(raw_df.iloc[header_idx].tolist())
    return data_df, header_idx + 2


def is_blank_row(row_dict: dict[str, Any]) -> bool:
    return all(value is None or (isinstance(value, str) and not value.strip()) for value in row_dict.values())


@router.post("/new-renewal-segregation")
async def segregate_new_renewal(
    files: list[UploadFile] = File(...),
    default_classification: str | None = Form(None),
    row_classifications: str | None = Form(None),
    subscription_no_overrides: str | None = Form(None),
) -> dict[str, Any]:
    if not files:
        raise HTTPException(status_code=400, detail="Upload at least one Excel file")

    parsed_default = parse_default_classification(default_classification)
    parsed_row_classifications = parse_row_classifications(row_classifications)
    parsed_subscription_no_overrides = parse_subscription_no_overrides(subscription_no_overrides)

    new_rows: list[dict[str, Any]] = []
    renewal_rows: list[dict[str, Any]] = []
    unclassified_rows: list[dict[str, Any]] = []
    source_files: list[dict[str, Any]] = []

    for file in files:
        content = await file.read()
        dataframe, first_data_row_number = read_excel_with_detected_header(file, content)
        columns = [str(column) for column in dataframe.columns.tolist()]
        mapping = build_mapping(columns)
        filename = file.filename or ""

        source_new_count = 0
        source_renewal_count = 0
        source_unclassified_count = 0
        for index, row in enumerate(dataframe.to_dict(orient="records"), start=first_data_row_number):
            row_dict = {str(key): clean_cell_value(value) for key, value in row.items()}
            if is_blank_row(row_dict):
                continue
            raw_subscription_type = row_value(row_dict, mapping, "subscription_type")
            row_key = f"{filename}::{index}"
            subscription_type = (
                parsed_row_classifications.get(row_key)
                or classify_subscription_type(raw_subscription_type)
                or parsed_default
            )
            subscription_no_override = parsed_subscription_no_overrides.get(row_key)
            if subscription_type == "new":
                new_rows.append(
                    with_source(
                        build_new_row(row_dict, mapping, subscription_no_override=subscription_no_override),
                        filename,
                        index,
                    )
                )
                source_new_count += 1
            elif subscription_type == "renewal":
                renewal_row = build_renewal_row(row_dict, mapping, subscription_no_override=subscription_no_override)
                if row_key in parsed_row_classifications:
                    renewal_row = uppercase_text_values(renewal_row)
                renewal_rows.append(with_source(renewal_row, filename, index))
                source_renewal_count += 1
            else:
                unclassified_rows.append(
                    build_unclassified_row(row_dict, mapping, filename, index, raw_subscription_type)
                )
                source_unclassified_count += 1

        source_files.append(
            {
                "filename": file.filename,
                "total_rows": source_new_count + source_renewal_count + source_unclassified_count,
                "new_rows": source_new_count,
                "renewal_rows": source_renewal_count,
                "unclassified_rows": source_unclassified_count,
                "has_subscription_type_column": "subscription_type" in mapping,
            }
        )

    return {
        "summary": {
            "files": len(files),
            "total_rows": sum(file["total_rows"] for file in source_files),
            "new_rows": len(new_rows),
            "renewal_rows": len(renewal_rows),
            "unclassified_rows": len(unclassified_rows),
            "skipped_rows": len(unclassified_rows),
        },
        "source_files": source_files,
        "new": {
            "columns": ["source_file", "row_number", *NEW_COLUMNS],
            "rows": new_rows[:PREVIEW_LIMIT],
            "total_rows": len(new_rows),
            "download": excel_file_payload(new_rows, ["source_file", "row_number", *NEW_COLUMNS], "new-subscriptions.xlsx"),
        },
        "renewal": {
            "columns": ["source_file", "row_number", *RENEWAL_COLUMNS],
            "rows": renewal_rows[:PREVIEW_LIMIT],
            "total_rows": len(renewal_rows),
            "download": excel_file_payload(
                renewal_rows,
                ["source_file", "row_number", *RENEWAL_COLUMNS],
                "renewal-subscriptions.xlsx",
            ),
        },
        "unclassified_rows": unclassified_rows,
        "skipped_rows": unclassified_rows[:PREVIEW_LIMIT],
    }
