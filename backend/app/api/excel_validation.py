from __future__ import annotations

import base64
from io import BytesIO
import json
from pathlib import Path
import re
from typing import Any, Literal, TypedDict

from openpyxl.styles import PatternFill
import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.excel_management import excel_file_payload, format_excel_date_dd_mm_yyyy, normalize_language_value
from app.api.imports import clean_cell_value, read_excel_file
from app.database import get_db


router = APIRouter(prefix="/excel-validation", tags=["excel-validation"])

ExcelValidationType = Literal["new", "renew"]

SUBSCRIPTION_TYPE_COLUMNS = (
    "Subscription_Type",
    "subscription_type",
    "Subscription Type",
    "subscription type",
)


class ValidationRule(TypedDict, total=False):
    id: str
    flow: ExcelValidationType
    field: str
    fields: list[str]
    any_of_field_groups: list[dict[str, object]]
    label: str
    operation: str
    expected_value: str
    allowed_values: list[str]
    country_field: str
    database_table: str
    database_column: str


class ValidationError(TypedDict):
    rule_id: str
    field: str
    message: str


class ValidationContext(TypedDict):
    valid_centers: set[str]
    valid_subscription_numbers: set[str]


ALLOWED_LANGUAGES = ["HINDI", "GUJARATI", "MARATHI", "ENGLISH"]
INDIA_SUBSCRIPTION_YEARS = [1, 2, 3]
OUT_OF_INDIA_SUBSCRIPTION_YEARS = [1]

NEW_RULES: list[ValidationRule] = [
    {
        "id": "new_mandatory_fields",
        "flow": "new",
        "field": "mandatory_fields",
        "fields": [
            "Receipt_No",
            "Subscription_Type",
            "Subscription_no",
            "Language",
            "Title",
            "FNAME",
            "LNAME",
            "Address",
            "Center",
            "City",
            "State",
            "Country",
            "Pin",
            "Booked_At_Center",
        ],
        "any_of_field_groups": [{"fields": ["PhoneNo", "MobileNo"], "label": "PhoneNo or MobileNo"}],
        "label": "Receipt, subscription, subscriber, address, center, and contact fields are mandatory",
        "operation": "excel_mandatory_fields",
    },
    {
        "id": "new_center_exists",
        "flow": "new",
        "field": "Center",
        "label": "Center must exist in CenterMaster.Center",
        "operation": "database_exists",
        "database_table": "dbo.CenterMaster",
        "database_column": "Center",
    },
    {
        "id": "new_subscription_type_is_new",
        "flow": "new",
        "field": "Subscription_Type",
        "label": "Subscription_Type must be NEW",
        "operation": "excel_value_equals",
        "expected_value": "NEW",
    },
    {
        "id": "new_language_allowed",
        "flow": "new",
        "field": "Language",
        "label": "Language must be HINDI, GUJARATI, MARATHI, or ENGLISH",
        "operation": "excel_value_in",
        "allowed_values": ALLOWED_LANGUAGES,
    },
    {
        "id": "new_subscription_years_by_country",
        "flow": "new",
        "field": "Subscription_No_of_year",
        "country_field": "Country",
        "label": "Subscription_No_of_year must be 1, 2, or 3 for India and 1 outside India",
        "operation": "excel_value_by_country",
    },
    {
        "id": "new_subscription_dates_mandatory",
        "flow": "new",
        "field": "subscription_dates",
        "fields": ["Sub_StartDate", "Sub_ExpDate"],
        "label": "Sub_StartDate and Sub_ExpDate are mandatory",
        "operation": "excel_mandatory_fields",
    },
    {
        "id": "new_copies_and_comments_mandatory",
        "flow": "new",
        "field": "copies_and_comments",
        "fields": ["Sub_NoOfCopies", "Comments"],
        "label": "Sub_NoOfCopies and Comments are mandatory",
        "operation": "excel_mandatory_fields",
    },
]

RENEW_RULES: list[ValidationRule] = [
    {
        "id": "renew_mandatory_fields",
        "flow": "renew",
        "field": "mandatory_fields",
        "fields": [
            "ReceiptNo",
            "Subscription_Type",
            "subscription_no",
            "language",
            "Title",
            "fname",
            "lname",
            "address",
            "center",
            "City",
            "State",
            "Country",
            "pin",
            "BOOKED AT CENTER",
        ],
        "any_of_field_groups": [
            {"fields": ["SadhakPhoneNo", "SadhakMobileno"], "label": "SadhakPhoneNo or SadhakMobileno"}
        ],
        "label": "Receipt, subscription, subscriber, address, center, and contact fields are mandatory",
        "operation": "excel_mandatory_fields",
    },
    {
        "id": "renew_subscription_no_exists",
        "flow": "renew",
        "field": "subscription_no",
        "label": "subscription_no must exist in Subscription_New.Subscription_No",
        "operation": "database_subscription_exists",
        "database_table": "dbo.Subscription_New",
        "database_column": "Subscription_No",
    },
    {
        "id": "renew_center_exists",
        "flow": "renew",
        "field": "center",
        "label": "center must exist in CenterMaster.Center",
        "operation": "database_exists",
        "database_table": "dbo.CenterMaster",
        "database_column": "Center",
    },
    {
        "id": "renew_subscription_type_is_renewal",
        "flow": "renew",
        "field": "Subscription_Type",
        "label": "Subscription_Type must be RENEWAL",
        "operation": "excel_value_equals",
        "expected_value": "RENEWAL",
    },
    {
        "id": "renew_language_allowed",
        "flow": "renew",
        "field": "language",
        "label": "language must be HINDI, GUJARATI, MARATHI, or ENGLISH",
        "operation": "excel_value_in",
        "allowed_values": ALLOWED_LANGUAGES,
    },
    {
        "id": "renew_subscription_years_by_country",
        "flow": "renew",
        "field": "NoOf",
        "country_field": "Country",
        "label": "NoOf must be 1, 2, or 3 for India and 1 outside India",
        "operation": "excel_value_by_country",
    },
    {
        "id": "renew_subscription_dates_mandatory",
        "flow": "renew",
        "field": "subscription_dates",
        "fields": ["Sub_StartDate", "Sub_ExpDate"],
        "label": "Sub_StartDate and Sub_ExpDate are mandatory",
        "operation": "excel_mandatory_fields",
    },
    {
        "id": "renew_copies_and_comments_mandatory",
        "flow": "renew",
        "field": "copies_and_comments",
        "fields": ["Sub_NoOfCopies", "Comments"],
        "label": "Sub_NoOfCopies and Comments are mandatory",
        "operation": "excel_mandatory_fields",
    },
]


def normalize_lookup_value(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip().casefold()


def normalize_subscription_no(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    if isinstance(value, bool):
        return ""
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return str(value).strip().casefold()

    text_value = str(value).strip()
    if not text_value:
        return ""
    if re.fullmatch(r"[+-]?\d+\.0+", text_value):
        return str(int(float(text_value)))
    return text_value.casefold()


def row_to_payload(row: dict[str, Any]) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    for key, value in row.items():
        field = str(key)
        cleaned = clean_cell_value(value)
        normalized_field = field.strip().casefold()
        if normalized_field == "language":
            cleaned = normalize_language_value(cleaned)
        elif normalized_field in {"sub_startdate", "sub_expdate"}:
            cleaned = format_excel_date_dd_mm_yyyy(cleaned)
        payload[field] = cleaned
    return payload


def load_valid_centers(db: Session) -> set[str]:
    rows = db.execute(text("SELECT [Center] FROM [dbo].[CenterMaster] WHERE [Center] IS NOT NULL")).scalars().all()
    return {normalize_lookup_value(center) for center in rows if normalize_lookup_value(center)}


def load_valid_subscription_numbers(db: Session, rows: list[dict[str, Any]], field: str) -> set[str]:
    subscription_numbers = sorted(
        {normalize_subscription_no(row.get(field)) for row in rows if normalize_subscription_no(row.get(field))}
    )
    if not subscription_numbers:
        return set()

    valid_subscription_numbers: set[str] = set()
    chunk_size = 1000
    for chunk_start in range(0, len(subscription_numbers), chunk_size):
        chunk = subscription_numbers[chunk_start : chunk_start + chunk_size]
        params = {f"subscription_no_{index}": subscription_no for index, subscription_no in enumerate(chunk)}
        placeholders = ", ".join(f":{key}" for key in params)
        existing_rows = db.execute(
            text(
                f"""
                SELECT [Subscription_No]
                FROM [dbo].[Subscription_New]
                WHERE [Subscription_No] IN ({placeholders})
                """
            ),
            params,
        ).scalars()
        valid_subscription_numbers.update(
            normalize_subscription_no(subscription_no)
            for subscription_no in existing_rows
            if normalize_subscription_no(subscription_no)
        )

    return valid_subscription_numbers


def load_validation_context(db: Session, rules: list[ValidationRule], rows: list[dict[str, Any]]) -> ValidationContext:
    context: ValidationContext = {"valid_centers": set(), "valid_subscription_numbers": set()}

    if any(rule["operation"] == "database_exists" for rule in rules):
        valid_centers = load_valid_centers(db)
        if not valid_centers:
            raise HTTPException(status_code=400, detail="No centers are available in CenterMaster")
        context["valid_centers"] = valid_centers

    subscription_rules = [rule for rule in rules if rule["operation"] == "database_subscription_exists"]
    if subscription_rules:
        context["valid_subscription_numbers"] = load_valid_subscription_numbers(db, rows, subscription_rules[0]["field"])

    return context


def error(rule: ValidationRule, message: str, field: str | None = None) -> ValidationError:
    return {
        "rule_id": rule["id"],
        "field": field or rule["field"],
        "message": message,
    }


def validate_center_exists(row: dict[str, Any], rule: ValidationRule, context: ValidationContext) -> list[ValidationError]:
    center_column = rule["field"]
    if center_column not in row:
        return [error(rule, f"{center_column} column is required")]

    center_value = normalize_lookup_value(row.get(center_column))
    if not center_value:
        return [error(rule, f"{center_column} is required")]

    if center_value not in context["valid_centers"]:
        return [error(rule, f"{center_column} '{row.get(center_column)}' is not present in CenterMaster")]

    return []


def validate_subscription_no_exists(row: dict[str, Any], rule: ValidationRule, context: ValidationContext) -> list[ValidationError]:
    field = rule["field"]
    if field not in row:
        return [error(rule, f"{field} column is required")]

    raw_value = row.get(field)
    subscription_no = normalize_subscription_no(raw_value)
    if not subscription_no:
        return [error(rule, f"{field} is required")]

    if subscription_no not in context["valid_subscription_numbers"]:
        return [error(rule, f"{field} '{raw_value}' was not found in Subscription_New")]

    return []


def find_subscription_type_column(row: dict[str, Any]) -> str | None:
    for column in SUBSCRIPTION_TYPE_COLUMNS:
        if column in row:
            return column
    return None


def validate_subscription_type(row: dict[str, Any], rule: ValidationRule) -> list[ValidationError]:
    expected_value = rule["expected_value"]
    subscription_type_column = find_subscription_type_column(row)
    if subscription_type_column is None:
        return [error(rule, "Subscription_Type column is required")]

    raw_value = row.get(subscription_type_column)
    actual_value = normalize_lookup_value(raw_value)
    if not actual_value:
        return [error(rule, "Subscription_Type is required", subscription_type_column)]

    if actual_value != expected_value.casefold():
        return [
            error(
                rule,
                f"Subscription_Type must be {expected_value}; found '{raw_value}' in Excel",
                subscription_type_column,
            )
        ]

    return []


def validate_value_in_allowed_list(row: dict[str, Any], rule: ValidationRule) -> list[ValidationError]:
    field = rule["field"]
    allowed_values = rule["allowed_values"]
    if field not in row:
        return [error(rule, f"{field} column is required")]

    raw_value = row.get(field)
    actual_value = normalize_lookup_value(raw_value)
    if not actual_value:
        return [error(rule, f"{field} is required")]

    allowed_lookup = {value.casefold() for value in allowed_values}
    if actual_value not in allowed_lookup:
        return [
            error(
                rule,
                f"{field} must be one of {', '.join(allowed_values)}; found '{raw_value}' in Excel",
            )
        ]

    return []


def validate_required_value(row: dict[str, Any], rule: ValidationRule) -> list[ValidationError]:
    field = rule["field"]
    if field not in row:
        return [error(rule, f"{field} column is required. Add 0 if empty.")]

    raw_value = row.get(field)
    if not normalize_lookup_value(raw_value):
        return [error(rule, f"{field} should not be empty. Add 0 if empty.")]

    return []


def validate_mandatory_fields(row: dict[str, Any], rule: ValidationRule) -> list[ValidationError]:
    errors: list[ValidationError] = []

    for field in rule["fields"]:
        raw_value = row.get(field)
        if field not in row or not normalize_lookup_value(raw_value):
            message = f"{field} is mandatory."
            if field in {"Receipt_No", "ReceiptNo"}:
                message = f"{field} is mandatory. Add 0 if empty."
            errors.append(error(rule, message, field))

    for group in rule.get("any_of_field_groups", []):
        fields = group.get("fields")
        label = str(group.get("label", " or ".join(fields) if isinstance(fields, list) else "Contact number"))
        if not isinstance(fields, list) or not all(isinstance(field, str) for field in fields):
            continue

        has_value = any(field in row and normalize_lookup_value(row.get(field)) for field in fields)
        if not has_value:
            errors.append(error(rule, f"{label} is mandatory.", "/".join(fields)))

    return errors


def parse_subscription_year(value: Any) -> int | None:
    if value is None or pd.isna(value):
        return None

    if isinstance(value, bool):
        return None

    if isinstance(value, int):
        return value

    if isinstance(value, float):
        return int(value) if value.is_integer() else None

    text_value = str(value).strip()
    if not text_value.replace(".", "", 1).isdigit():
        return None

    parsed_value = float(text_value)
    return int(parsed_value) if parsed_value.is_integer() else None


def validate_subscription_years_by_country(row: dict[str, Any], rule: ValidationRule) -> list[ValidationError]:
    year_field = rule["field"]
    country_field = rule["country_field"]

    if country_field not in row:
        return [error(rule, f"{country_field} column is required", country_field)]
    if year_field not in row:
        return [error(rule, f"{year_field} column is required", year_field)]

    raw_country = row.get(country_field)
    country = normalize_lookup_value(raw_country)
    if not country:
        return [error(rule, f"{country_field} is required", country_field)]

    raw_year = row.get(year_field)
    subscription_year = parse_subscription_year(raw_year)
    if subscription_year is None:
        return [error(rule, f"{year_field} must be numeric only; found '{raw_year}' in Excel", year_field)]

    is_india = country == "india"
    allowed_years = INDIA_SUBSCRIPTION_YEARS if is_india else OUT_OF_INDIA_SUBSCRIPTION_YEARS
    if subscription_year not in allowed_years:
        country_scope = "India" if is_india else "outside India"
        return [
            error(
                rule,
                f"{year_field} must be one of {', '.join(str(year) for year in allowed_years)} for {country_scope}; "
                f"found '{raw_year}' with Country '{raw_country}' in Excel",
                year_field,
            )
        ]

    return []


def rules_for_type(import_type: ExcelValidationType) -> list[ValidationRule]:
    if import_type == "new":
        return NEW_RULES
    if import_type == "renew":
        return RENEW_RULES
    raise HTTPException(status_code=422, detail="Validation type must be new or renew")


def parse_enabled_rule_ids(raw_value: str | None, rules: list[ValidationRule]) -> set[str]:
    rule_ids = {rule["id"] for rule in rules}
    if raw_value is None or raw_value.strip() == "":
        return rule_ids

    try:
        parsed_value = json.loads(raw_value)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="enabled_rule_ids must be a JSON array") from exc

    if not isinstance(parsed_value, list) or not all(isinstance(rule_id, str) for rule_id in parsed_value):
        raise HTTPException(status_code=422, detail="enabled_rule_ids must be a JSON array of rule ids")

    unknown_rule_ids = sorted(set(parsed_value) - rule_ids)
    if unknown_rule_ids:
        raise HTTPException(status_code=422, detail=f"Unsupported rule ids: {', '.join(unknown_rule_ids)}")

    return set(parsed_value)


def validate_row_with_rules(
    row: dict[str, Any],
    rules: list[ValidationRule],
    context: ValidationContext,
) -> list[ValidationError]:
    errors: list[ValidationError] = []
    for rule in rules:
        operation = rule["operation"]
        if operation == "database_exists":
            errors.extend(validate_center_exists(row, rule, context))
        elif operation == "database_subscription_exists":
            errors.extend(validate_subscription_no_exists(row, rule, context))
        elif operation == "excel_value_equals":
            errors.extend(validate_subscription_type(row, rule))
        elif operation == "excel_value_required":
            errors.extend(validate_required_value(row, rule))
        elif operation == "excel_mandatory_fields":
            errors.extend(validate_mandatory_fields(row, rule))
        elif operation == "excel_value_in":
            errors.extend(validate_value_in_allowed_list(row, rule))
        elif operation == "excel_value_by_country":
            errors.extend(validate_subscription_years_by_country(row, rule))
        else:
            raise HTTPException(status_code=500, detail=f"Unsupported validation operation: {operation}")
    return errors


@router.post("/validate")
async def validate_excel(
    import_type: ExcelValidationType = Form(...),
    enabled_rule_ids: str | None = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    content = await file.read()
    dataframe = read_excel_file(file, content)
    columns = [str(column) for column in dataframe.columns.tolist()]
    all_rules = rules_for_type(import_type)
    enabled_ids = parse_enabled_rule_ids(enabled_rule_ids, all_rules)
    rules = [rule for rule in all_rules if rule["id"] in enabled_ids]
    row_payloads = [
        (index, row_to_payload(raw_row))
        for index, raw_row in enumerate(dataframe.to_dict(orient="records"), start=2)
    ]
    context = load_validation_context(db, rules, [row for _, row in row_payloads])

    rows: list[dict[str, Any]] = []
    invalid_count = 0
    for index, row in row_payloads:
        errors = validate_row_with_rules(row, rules, context)
        if errors:
            invalid_count += 1

        rows.append(
            {
                "row_number": index,
                "values": row,
                "errors": errors,
                "error_messages": [validation_error["message"] for validation_error in errors],
                "has_error": bool(errors),
            }
        )

    return {
        "filename": file.filename,
        "validation_type": import_type,
        "columns": columns,
        "rows": rows,
        "summary": {
            "total_rows": len(rows),
            "valid_rows": len(rows) - invalid_count,
            "invalid_rows": invalid_count,
            "rules": rules,
        },
    }


VALIDATION_ISSUE_COLUMN = "Validation_Issue"
UNRESOLVED_ROW_FILL = PatternFill(start_color="FFE4E1", end_color="FFE4E1", fill_type="solid")


class ExcelValidationExportRequest(BaseModel):
    filename: str | None = None
    columns: list[str]
    rows: list[dict[str, Any]]
    row_issues: list[str] | None = None


def build_edited_filename(original_filename: str | None) -> str:
    if not original_filename or not original_filename.strip():
        return "validated-subscriptions-edited.xlsx"
    stem = Path(original_filename.strip()).stem or "validated-subscriptions"
    return f"{stem}-edited.xlsx"


def build_highlighted_excel_payload(
    rows: list[dict[str, Any]],
    columns: list[str],
    row_issues: list[str] | None,
    filename: str,
) -> dict[str, str]:
    if row_issues is None:
        return excel_file_payload(rows, columns, filename)

    export_columns = [*columns]
    if VALIDATION_ISSUE_COLUMN not in export_columns:
        export_columns.append(VALIDATION_ISSUE_COLUMN)

    normalized_issues = [
        (row_issues[index].strip() if index < len(row_issues) and row_issues[index] else "")
        for index in range(len(rows))
    ]
    export_rows = [
        {**row, VALIDATION_ISSUE_COLUMN: normalized_issues[index]}
        for index, row in enumerate(rows)
    ]

    buffer = BytesIO()
    dataframe = pd.DataFrame(export_rows, columns=export_columns)
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        dataframe.to_excel(writer, index=False, sheet_name="Sheet1")
        worksheet = writer.sheets["Sheet1"]
        for index, issue in enumerate(normalized_issues, start=2):
            if not issue:
                continue
            for col_index in range(1, len(export_columns) + 1):
                worksheet.cell(row=index, column=col_index).fill = UNRESOLVED_ROW_FILL

    return {
        "filename": filename,
        "content_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "base64": base64.b64encode(buffer.getvalue()).decode("ascii"),
    }


@router.post("/export")
def export_validated_excel(payload: ExcelValidationExportRequest) -> dict[str, str]:
    if not payload.columns:
        raise HTTPException(status_code=400, detail="At least one column is required to export Excel")

    output_filename = build_edited_filename(payload.filename)
    return build_highlighted_excel_payload(
        payload.rows,
        payload.columns,
        payload.row_issues,
        output_filename,
    )
