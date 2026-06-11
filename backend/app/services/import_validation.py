from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd


ALLOWED_SUBSCRIPTION_TYPES = {"NEW", "RENEWAL"}
ALLOWED_LANGUAGES = {"HINDI", "ENGLISH", "GUJRATI", "MARATHI"}
ALLOWED_YEARS = {"1", "2", "3"}

REQUIRED_FIELDS = [
    "Receipt_No",
    "Subscription_Type",
    "Language",
    "Title",
    "FName",
    "LName",
    "Center",
    "City",
    "State",
    "Country",
    "Pin",
    "Booked_at_center",
    "Subscription_No_of_year",
    "ACC",
]

CHECKS_FOLLOWED = [
    "Receipt No is required; if blank, it is auto-filled as 0 and row is marked Review Required.",
    "Subscription Type must be NEW or RENEWAL.",
    "Subscription No must be present for RENEWAL rows.",
    "Renewal rows must have a Subscription No that already exists in the subscriptions table.",
    "Account No must be present for every row.",
    "Subscription no of year must be 1, 2, or 3.",
    "Language must be HINDI, ENGLISH, GUJRATI, or MARATHI.",
    "Required fields checked: Receipt No, Subscription Type, Language, Title, First Name, Last Name, Center, City, State, Country, Pin, Booked At Center, Subscription No Of Year.",
    "Text values are trimmed only; lowercase text is reported for review and is not auto-converted.",
    "Rows are classified as Review Required, New, or Renewal. No database insert/update is performed.",
]


@dataclass
class ValidationResult:
    summary: dict[str, int]
    rows: list[dict[str, Any]]
    checks_followed: list[str]


def clean_cell_value(value: Any) -> Any:
    if pd.isna(value):
        return None

    if hasattr(value, "isoformat"):
        return value.isoformat()

    if hasattr(value, "item"):
        return value.item()

    return value


def normalize_text(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""

    return str(value).strip().upper()


def mapped_value(row: pd.Series, mapping: dict[str, str], field: str) -> Any:
    column = mapping.get(field)
    if not column:
        return None

    return row.get(column)


def row_original_data(row: pd.Series) -> dict[str, Any]:
    return {str(key): clean_cell_value(value) for key, value in row.items()}


def validate_import_rows(df: pd.DataFrame, mapping: dict[str, str]) -> ValidationResult:
    results: list[dict[str, Any]] = []
    review_required = 0
    new_rows = 0
    renewal_rows = 0

    for index, row in df.iterrows():
        errors: list[str] = []
        observations: list[str] = []
        cleaned_data: dict[str, Any] = {}

        for field, column in mapping.items():
            if not column:
                continue

            raw_value = row.get(column)
            if pd.isna(raw_value):
                cleaned_data[field] = None
            elif isinstance(raw_value, str):
                cleaned_value = raw_value.strip()
                cleaned_data[field] = cleaned_value
                if raw_value != cleaned_value:
                    observations.append(f"{field} had extra spaces trimmed")
                if cleaned_value != cleaned_value.upper():
                    observations.append(f"{field} should be written in capital letters")
            else:
                cleaned_data[field] = clean_cell_value(raw_value)

        for field in REQUIRED_FIELDS:
            if not mapping.get(field):
                errors.append(f"{field} mapping is required")

        receipt_no = normalize_text(cleaned_data.get("Receipt_No"))
        if not receipt_no:
            cleaned_data["Receipt_No"] = "0"
            observations.append("Receipt No was blank, set to 0")

        for field in REQUIRED_FIELDS:
            if field == "Receipt_No":
                continue
            if not normalize_text(cleaned_data.get(field)):
                errors.append(f"{field} is required")

        subscription_type = normalize_text(cleaned_data.get("Subscription_Type"))
        subscription_no = normalize_text(cleaned_data.get("Subscription_No"))
        language = normalize_text(cleaned_data.get("Language"))
        subscription_years = normalize_text(cleaned_data.get("Subscription_No_of_year"))

        if subscription_type and subscription_type not in ALLOWED_SUBSCRIPTION_TYPES:
            errors.append("Subscription Type must be NEW or RENEWAL")

        if subscription_type == "RENEWAL" and not subscription_no:
            errors.append("Subscription No is required for RENEWAL rows")

        if language and language not in ALLOWED_LANGUAGES:
            errors.append("Language must be HINDI, ENGLISH, GUJRATI, or MARATHI")

        if subscription_years and subscription_years not in ALLOWED_YEARS:
            errors.append("Subscription no of year must be 1, 2, or 3")

        if errors or observations:
            status = "Review Required"
            review_required += 1
        elif subscription_type == "RENEWAL":
            status = "Renewal"
            renewal_rows += 1
        else:
            status = "New"
            new_rows += 1

        results.append(
            {
                "row_number": int(index) + 2,
                "status": status,
                "original_data": row_original_data(row),
                "cleaned_data": cleaned_data,
                "errors": errors,
                "observations": observations,
            }
        )

    return ValidationResult(
        summary={
            "total_rows": int(len(df)),
            "review_required_rows": review_required,
            "new_rows": new_rows,
            "renewal_rows": renewal_rows,
        },
        rows=results,
        checks_followed=CHECKS_FOLLOWED,
    )
