from __future__ import annotations

import base64
from io import BytesIO
import re
from typing import Any

import pandas as pd
from fastapi import APIRouter, File, HTTPException, UploadFile

from app.api.imports import clean_cell_value, read_excel_file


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
    "RecordNo",
    "subscription_no",
    "ReceiptNo",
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
    "subscription_no": ["subscription no", "subscription number", "sub no", "sub number"],
    "language": ["language", "lang"],
    "title": ["title"],
    "first_name": ["firstname", "first name", "fname", "f name"],
    "middle_name": ["middlename", "middle name", "mname", "m name"],
    "last_name": ["lastname", "last name", "surname", "lname", "l name"],
    "address": ["address", "addr", "unnamed 8"],
    "center": ["centre", "center", "centre name", "center name"],
    "city": ["city"],
    "state": ["state"],
    "country": ["country"],
    "pin": ["pin", "pincode", "postal code", "zip"],
    "phone": ["contact 1", "phone", "phone no", "phoneno", "sadhakphoneno"],
    "mobile": ["contact 2", "mobile", "mobile no", "mobileno", "sadhakmobileno"],
    "booked_at_center": ["booked at center", "booked at centre", "booked_at_center", "booked centre"],
    "subscription_years": ["subscription no of year", "subscription_no_of_year", "noof", "no of", "years"],
    "start_date": ["sub startdate", "sub_startdate", "start date", "subscription start date"],
    "expiry_date": ["sub expdate", "sub_expdate", "expiry date", "subscription expiry date"],
    "copies": ["sub noofcopies", "sub_noofcopies", "copies", "no of copies"],
    "copy_issued": ["copy issued", "copy_issued"],
    "comments": ["comments"],
    "remarks": ["remarks", "remarks if any changes"],
    "additional_remarks": ["additional remarks", "additionalremarks", "additional remarks email", "email etc"],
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


def classify_subscription_type(value: Any) -> str | None:
    normalized = normalize_text(value).lower()
    if not normalized:
        return None
    if "renew" in normalized or normalized in {"r", "old"}:
        return "renewal"
    if "new" in normalized or normalized in {"n", "fresh"}:
        return "new"
    return None


def build_new_row(row: dict[str, Any], mapping: dict[str, str]) -> dict[str, Any]:
    return uppercase_text_values(
        {
            "Subscription_no": row_value(row, mapping, "subscription_no"),
            "Receipt_No": row_value(row, mapping, "receipt_no"),
            "Subscription_Type": "NEW",
            "Renewal_No": None,
            "Language": row_value(row, mapping, "language"),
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


def build_renewal_row(row: dict[str, Any], mapping: dict[str, str]) -> dict[str, Any]:
    return {
        "RecordNo": row_value(row, mapping, "record_no"),
        "subscription_no": row_value(row, mapping, "subscription_no"),
        "ReceiptNo": row_value(row, mapping, "receipt_no"),
        "center": row_value(row, mapping, "center"),
        "language": row_value(row, mapping, "language"),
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


@router.post("/new-renewal-segregation")
async def segregate_new_renewal(files: list[UploadFile] = File(...)) -> dict[str, Any]:
    if not files:
        raise HTTPException(status_code=400, detail="Upload at least one Excel file")

    new_rows: list[dict[str, Any]] = []
    renewal_rows: list[dict[str, Any]] = []
    skipped_rows: list[dict[str, Any]] = []
    source_files: list[dict[str, Any]] = []

    for file in files:
        content = await file.read()
        dataframe = read_excel_file(file, content)
        columns = [str(column) for column in dataframe.columns.tolist()]
        mapping = build_mapping(columns)
        if "subscription_type" not in mapping:
            raise HTTPException(
                status_code=400,
                detail=f"Subscription type column could not be detected in {file.filename}",
            )

        source_new_count = 0
        source_renewal_count = 0
        for index, row in enumerate(dataframe.to_dict(orient="records"), start=2):
            row_dict = {str(key): clean_cell_value(value) for key, value in row.items()}
            subscription_type = classify_subscription_type(row_value(row_dict, mapping, "subscription_type"))
            if subscription_type == "new":
                new_rows.append(with_source(build_new_row(row_dict, mapping), file.filename or "", index))
                source_new_count += 1
            elif subscription_type == "renewal":
                renewal_rows.append(with_source(build_renewal_row(row_dict, mapping), file.filename or "", index))
                source_renewal_count += 1
            else:
                skipped_rows.append(
                    {
                        "source_file": file.filename,
                        "row_number": index,
                        "subscription_type": row_value(row_dict, mapping, "subscription_type"),
                    }
                )

        source_files.append(
            {
                "filename": file.filename,
                "total_rows": int(len(dataframe)),
                "new_rows": source_new_count,
                "renewal_rows": source_renewal_count,
            }
        )

    return {
        "summary": {
            "files": len(files),
            "total_rows": sum(file["total_rows"] for file in source_files),
            "new_rows": len(new_rows),
            "renewal_rows": len(renewal_rows),
            "skipped_rows": len(skipped_rows),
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
        "skipped_rows": skipped_rows[:PREVIEW_LIMIT],
    }
