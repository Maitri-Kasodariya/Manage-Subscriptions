from datetime import date
import json

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from rapidfuzz import fuzz
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.center import Center
from app.models.subscription import Subscription
from app.schemas.subscription import SubscriptionCreate, SubscriptionListResponse, SubscriptionRead, SubscriptionUpdate


router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])


FILTER_FIELDS = {
    "subscription_no": "Subscription_No",
    "account_number": "ACC",
    "subscriber_name": None,
    "center": "Center",
    "language": "Language",
    "subscription_type": "Subscription_Type",
    "status": "SubStopStatus",
    "city": "City",
    "mobile": "MobileNo",
    "receipt_no": "Receipt_No",
    "pin": "Pin",
    "state": "State",
    "country": "Country",
    "start_date": "Sub_StartDate",
    "expiry_date": "Sub_ExpDate",
    "Subscription_No": "Subscription_No",
}

SUBSCRIPTION_LIST_COLUMNS = [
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
]

FILTER_FIELDS.update({column: column for column in SUBSCRIPTION_LIST_COLUMNS})

DEFAULT_FUZZY_THRESHOLD = 50.0
REQUIRED_CREATE_FIELDS = [
    "Subscription_No",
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


def parse_selected_columns(columns: str | None) -> list[str]:
    if not columns:
        return SUBSCRIPTION_LIST_COLUMNS

    requested_columns = [column.strip() for column in columns.split(",") if column.strip()]
    invalid_columns = [column for column in requested_columns if column not in SUBSCRIPTION_LIST_COLUMNS]

    if invalid_columns:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported columns: {', '.join(invalid_columns)}",
        )

    return requested_columns or SUBSCRIPTION_LIST_COLUMNS


def subscriber_name_filter(param_name: str) -> str:
    return (
        f"[FName] LIKE :{param_name} OR "
        f"[MName] LIKE :{param_name} OR "
        f"[LName] LIKE :{param_name} OR "
        f"CONCAT(COALESCE([FName], ''), ' ', COALESCE([MName], ''), ' ', COALESCE([LName], '')) "
        f"LIKE :{param_name}"
    )


def subscriber_name_fuzzy_filter(param_name: str) -> str:
    return (
        f"DIFFERENCE(COALESCE([FName], ''), :{param_name}) >= 3 OR "
        f"DIFFERENCE(COALESCE([MName], ''), :{param_name}) >= 3 OR "
        f"DIFFERENCE(COALESCE([LName], ''), :{param_name}) >= 3 OR "
        f"DIFFERENCE(CONCAT(COALESCE([FName], ''), ' ', COALESCE([MName], ''), ' ', COALESCE([LName], '')), :{param_name}) >= 3 OR "
        f"CONCAT(COALESCE([FName], ''), ' ', COALESCE([MName], ''), ' ', COALESCE([LName], '')) LIKE :{param_name}_contains"
    )


def build_filter_expression(
    field: str,
    operator: str,
    value: str,
    index: int,
    params: dict[str, object],
) -> str | None:
    if not value:
        return None

    param_name = f"filter_{index}"
    if field == "subscriber_name":
        if operator in {"contains", "equals"}:
            params[param_name] = f"%{value}%"
            return subscriber_name_filter(param_name)
        if operator == "fuzzy":
            params[param_name] = value
            params[f"{param_name}_contains"] = f"%{value}%"
            return subscriber_name_fuzzy_filter(param_name)
        raise HTTPException(status_code=422, detail=f"Unsupported operator for {field}")

    column = FILTER_FIELDS.get(field)
    if column is None:
        raise HTTPException(status_code=422, detail=f"Unsupported filter field: {field}")

    if operator == "contains":
        params[param_name] = f"%{value}%"
        return f"[{column}] LIKE :{param_name}"
    if operator == "equals":
        params[param_name] = value
        return f"[{column}] = :{param_name}"
    if operator == "starts_with":
        params[param_name] = f"{value}%"
        return f"[{column}] LIKE :{param_name}"
    if operator == "ends_with":
        params[param_name] = f"%{value}"
        return f"[{column}] LIKE :{param_name}"
    if operator == "fuzzy":
        params[param_name] = value
        params[f"{param_name}_contains"] = f"%{value}%"
        return (
            f"DIFFERENCE(COALESCE([{column}], ''), :{param_name}) >= 3 "
            f"OR [{column}] LIKE :{param_name}_contains"
        )
    if operator == "before":
        params[param_name] = value
        return f"[{column}] <= :{param_name}"
    if operator == "after":
        params[param_name] = value
        return f"[{column}] >= :{param_name}"

    raise HTTPException(status_code=422, detail=f"Unsupported filter operator: {operator}")


def build_json_filters(filters: str | None, params: dict[str, object]) -> str | None:
    if not filters:
        return None

    try:
        raw_filters = json.loads(filters)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="Invalid filters JSON") from exc

    if not isinstance(raw_filters, list):
        raise HTTPException(status_code=422, detail="Filters must be a JSON array")

    expression = None
    for index, raw_filter in enumerate(raw_filters):
        if not isinstance(raw_filter, dict):
            raise HTTPException(status_code=422, detail="Each filter must be an object")

        field = str(raw_filter.get("field", ""))
        operator = str(raw_filter.get("operator", "contains"))
        value = str(raw_filter.get("value", "")).strip()
        condition = str(raw_filter.get("condition", "AND")).upper()
        filter_expression = build_filter_expression(field, operator, value, index, params)

        if filter_expression is None:
            continue

        if expression is None or index == 0:
            expression = f"({filter_expression})"
        elif condition == "OR":
            expression = f"({expression} OR ({filter_expression}))"
        else:
            expression = f"({expression} AND ({filter_expression}))"

    return expression


def parse_fuzzy_threshold(raw_value: object) -> float:
    if raw_value in (None, ""):
        return DEFAULT_FUZZY_THRESHOLD

    try:
        threshold = float(raw_value)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Fuzzy threshold must be a number") from exc

    if threshold < 0 or threshold > 100:
        raise HTTPException(status_code=422, detail="Fuzzy threshold must be between 0 and 100")

    return threshold


def parse_filter_list(filters: str | None) -> list[dict[str, object]]:
    if not filters:
        return []

    try:
        raw_filters = json.loads(filters)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="Invalid filters JSON") from exc

    if not isinstance(raw_filters, list):
        raise HTTPException(status_code=422, detail="Filters must be a JSON array")

    parsed_filters = []
    for index, raw_filter in enumerate(raw_filters):
        if not isinstance(raw_filter, dict):
            raise HTTPException(status_code=422, detail="Each filter must be an object")

        parsed_filters.append(
            {
                "condition": str(raw_filter.get("condition", "AND")).upper() if index > 0 else "AND",
                "field": str(raw_filter.get("field", "")),
                "operator": str(raw_filter.get("operator", "contains")),
                "value": str(raw_filter.get("value", "")).strip(),
                "threshold": parse_fuzzy_threshold(raw_filter.get("threshold")),
            }
        )

    return [filter_item for filter_item in parsed_filters if filter_item["value"]]


def filter_has_fuzzy(filters: list[dict[str, object]]) -> bool:
    return any(filter_item["operator"] == "fuzzy" for filter_item in filters)


def text_value(value: object) -> str:
    return "" if value is None else str(value)


def row_field_value(row: dict[str, object], field: str) -> str:
    if field == "subscriber_name":
        return " ".join(
            value
            for value in [
                text_value(row.get("FName")).strip(),
                text_value(row.get("MName")).strip(),
                text_value(row.get("LName")).strip(),
            ]
            if value
        )

    column = FILTER_FIELDS.get(field)
    if column is None:
        raise HTTPException(status_code=422, detail=f"Unsupported filter field: {field}")
    return text_value(row.get(column))


def matches_filter(row: dict[str, object], filter_item: dict[str, object]) -> bool:
    field = str(filter_item["field"])
    row_value = row_field_value(row, field)
    search_value = str(filter_item["value"])
    row_value_lower = row_value.lower()
    search_value_lower = search_value.lower()
    operator = filter_item["operator"]

    if operator == "contains":
        return search_value_lower in row_value_lower
    if operator == "equals":
        return row_value_lower == search_value_lower
    if operator == "starts_with":
        return row_value_lower.startswith(search_value_lower)
    if operator == "ends_with":
        return row_value_lower.endswith(search_value_lower)
    if operator == "before":
        return row_value_lower <= search_value_lower
    if operator == "after":
        return row_value_lower >= search_value_lower
    if operator == "fuzzy":
        threshold = float(filter_item["threshold"])
        if field == "subscriber_name":
            name_parts = [
                text_value(row.get("FName")),
                text_value(row.get("MName")),
                text_value(row.get("LName")),
                row_value,
            ]
            non_empty_name_parts = [value for value in name_parts if value]
            if not non_empty_name_parts:
                return False
            return max(fuzz.WRatio(value, search_value) for value in non_empty_name_parts) > threshold
        return fuzz.WRatio(row_value, search_value) > threshold

    raise HTTPException(status_code=422, detail=f"Unsupported filter operator: {operator}")


def row_matches_filters(row: dict[str, object], filters: list[dict[str, object]]) -> bool:
    result: bool | None = None

    for filter_item in filters:
        current_match = matches_filter(row, filter_item)
        if result is None:
            result = current_match
        elif filter_item["condition"] == "OR":
            result = result or current_match
        else:
            result = result and current_match

    return True if result is None else result


def simple_filters_match(
    row: dict[str, object],
    subscription_no: str | None,
    account_number: str | None,
    subscriber_name: str | None,
    center: str | None,
    language: str | None,
    subscription_type: str | None,
    status: str | None,
    city: str | None,
    mobile: str | None,
    receipt_no: str | None,
    expiring_before: date | None,
) -> bool:
    checks = [
        ("Subscription_No", subscription_no),
        ("ACC", account_number),
        ("Center", center),
        ("Language", language),
        ("Subscription_Type", subscription_type),
        ("SubStopStatus", status),
        ("City", city),
        ("MobileNo", mobile),
        ("Receipt_No", receipt_no),
    ]

    for column, value in checks:
        if value and value.lower() not in text_value(row.get(column)).lower():
            return False

    if subscriber_name and subscriber_name.lower() not in row_field_value(row, "subscriber_name").lower():
        return False

    if expiring_before and text_value(row.get("Sub_ExpDate"))[:10] > expiring_before.isoformat():
        return False

    return True


def list_subscriptions_with_python_filters(
    selected_columns: list[str],
    parsed_filters: list[dict[str, object]],
    skip: int,
    limit: int | None,
    db: Session,
    subscription_no: str | None,
    account_number: str | None,
    subscriber_name: str | None,
    center: str | None,
    language: str | None,
    subscription_type: str | None,
    status: str | None,
    city: str | None,
    mobile: str | None,
    receipt_no: str | None,
    expiring_before: date | None,
) -> SubscriptionListResponse:
    rows = db.execute(
        text(
            f"""
            SELECT {", ".join(f"[{column}]" for column in SUBSCRIPTION_LIST_COLUMNS)}
            FROM [dbo].[Subscription_New]
            ORDER BY [Subscription_No]
            """
        )
    ).mappings().all()

    matched_rows = []
    for row in rows:
        row_dict = dict(row)
        if not simple_filters_match(
            row_dict,
            subscription_no,
            account_number,
            subscriber_name,
            center,
            language,
            subscription_type,
            status,
            city,
            mobile,
            receipt_no,
            expiring_before,
        ):
            continue
        if not row_matches_filters(row_dict, parsed_filters):
            continue
        matched_rows.append(row_dict)

    total = len(matched_rows)
    page_rows = matched_rows[skip:] if limit is None else matched_rows[skip : skip + limit]
    return SubscriptionListResponse(
        items=[{column: row.get(column) for column in selected_columns} for row in page_rows],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("", response_model=SubscriptionListResponse)
def list_subscriptions(
    subscription_no: str | None = Query(default=None, description="Search by subscription number."),
    account_number: str | None = Query(default=None, description="Search by ACC/account number."),
    subscriber_name: str | None = Query(default=None, description="Search first, middle, or last name."),
    center: str | None = Query(default=None, description="Search by center name."),
    language: str | None = Query(default=None, description="Filter by language."),
    subscription_type: str | None = Query(default=None, description="Filter by subscription type."),
    status: str | None = Query(default=None, description="Filter by SubStopStatus."),
    city: str | None = Query(default=None, description="Search by city."),
    mobile: str | None = Query(default=None, description="Search by mobile number."),
    receipt_no: str | None = Query(default=None, description="Search by receipt number."),
    expiring_before: date | None = Query(default=None, description="Filter by expiry date on or before this date."),
    advanced_filters: str | None = Query(
        default=None,
        alias="filters",
        description="JSON array of advanced filters.",
    ),
    skip: int = Query(default=0, ge=0),
    limit: int | None = Query(default=None, ge=1, le=50000),
    columns: str | None = Query(default=None, description="Comma-separated list of columns to return."),
    db: Session = Depends(get_db),
) -> SubscriptionListResponse:
    params: dict[str, object] = {"skip": skip}
    filter_conditions = []
    parsed_filters = parse_filter_list(advanced_filters)
    selected_columns = parse_selected_columns(columns)

    if filter_has_fuzzy(parsed_filters):
        return list_subscriptions_with_python_filters(
            selected_columns,
            parsed_filters,
            skip,
            limit,
            db,
            subscription_no,
            account_number,
            subscriber_name,
            center,
            language,
            subscription_type,
            status,
            city,
            mobile,
            receipt_no,
            expiring_before,
        )

    if subscription_no:
        params["subscription_no"] = f"%{subscription_no}%"
        filter_conditions.append("[Subscription_No] LIKE :subscription_no")

    if account_number:
        params["account_number"] = f"%{account_number}%"
        filter_conditions.append("[ACC] LIKE :account_number")

    if subscriber_name:
        params["subscriber_name"] = f"%{subscriber_name}%"
        filter_conditions.append(subscriber_name_filter("subscriber_name"))

    if center:
        params["center"] = f"%{center}%"
        filter_conditions.append("[Center] LIKE :center")

    if language:
        params["language"] = f"%{language}%"
        filter_conditions.append("[Language] LIKE :language")

    if subscription_type:
        params["subscription_type"] = f"%{subscription_type}%"
        filter_conditions.append("[Subscription_Type] LIKE :subscription_type")

    if status:
        params["status"] = f"%{status}%"
        filter_conditions.append("[SubStopStatus] LIKE :status")

    if city:
        params["city"] = f"%{city}%"
        filter_conditions.append("[City] LIKE :city")

    if mobile:
        params["mobile"] = f"%{mobile}%"
        filter_conditions.append("[MobileNo] LIKE :mobile")

    if receipt_no:
        params["receipt_no"] = f"%{receipt_no}%"
        filter_conditions.append("[Receipt_No] LIKE :receipt_no")

    if expiring_before:
        params["expiring_before"] = expiring_before
        filter_conditions.append("[Sub_ExpDate] <= :expiring_before")

    json_where_clause = build_json_filters(advanced_filters, params)
    simple_where_clause = " AND ".join(f"({condition})" for condition in filter_conditions) or None

    if simple_where_clause is not None and json_where_clause is not None:
        where_clause = f"({simple_where_clause}) AND ({json_where_clause})"
    elif simple_where_clause is not None:
        where_clause = simple_where_clause
    else:
        where_clause = json_where_clause

    where_sql = f" WHERE {where_clause}" if where_clause else ""
    columns_sql = ", ".join(f"[{column}]" for column in selected_columns)
    pagination_sql = " OFFSET :skip ROWS"
    if limit is not None:
        params["limit"] = limit
        pagination_sql += " FETCH NEXT :limit ROWS ONLY"

    total = db.execute(
        text(f"SELECT COUNT_BIG(*) FROM [dbo].[Subscription_New]{where_sql}"),
        params,
    ).scalar_one()
    rows = db.execute(
        text(
            f"""
            SELECT {columns_sql}
            FROM [dbo].[Subscription_New]
            {where_sql}
            ORDER BY [Subscription_No]
            {pagination_sql}
            """
        ),
        params,
    ).mappings().all()

    return SubscriptionListResponse(
        items=[dict(row) for row in rows],
        total=int(total),
        skip=skip,
        limit=limit,
    )


@router.get("/{id}", response_model=SubscriptionRead)
def get_subscription(id: str, db: Session = Depends(get_db)) -> Subscription:
    subscription = db.get(Subscription, id)

    if subscription is None:
        raise HTTPException(status_code=404, detail="Subscription not found")

    return subscription


@router.post("", response_model=SubscriptionRead, status_code=201)
def create_subscription(payload: SubscriptionCreate, db: Session = Depends(get_db)) -> Subscription:
    values = payload.model_dump()
    missing_fields = [
        field
        for field in REQUIRED_CREATE_FIELDS
        if values.get(field) is None or str(values.get(field)).strip() == ""
    ]
    if missing_fields:
        raise HTTPException(
            status_code=422,
            detail=f"Please fill these mandatory fields: {', '.join(missing_fields)}",
        )

    subscription_no = str(values["Subscription_No"]).strip()
    if db.get(Subscription, subscription_no) is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Subscription_No {subscription_no} already exists. Use a different Subscription_No.",
        )

    center_name = str(values["Center"]).strip()
    if db.get(Center, center_name) is None:
        raise HTTPException(
            status_code=422,
            detail=f"Center {center_name} does not exist. Create the center first or enter an existing center name.",
        )

    subscription = Subscription(**values)
    subscription.Subscription_No = subscription_no
    subscription.Center = center_name

    try:
        db.add(subscription)
        db.commit()
        db.refresh(subscription)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Unable to create subscription: {exc}") from exc

    return subscription


@router.put("/{id}", response_model=SubscriptionRead)
async def update_subscription(
    id: str,
    payload: SubscriptionUpdate,
    request: Request,
    db: Session = Depends(get_db),
) -> Subscription:
    subscription = db.get(Subscription, id)
    if subscription is None:
        raise HTTPException(status_code=404, detail="Subscription not found")

    raw_payload = await request.json()
    if not isinstance(raw_payload, dict):
        raise HTTPException(status_code=422, detail="Update payload must be an object")

    values = payload.model_dump()
    update_fields = [field for field in raw_payload if field in values]

    center_name = values.get("Center") if "Center" in update_fields else None
    if center_name is not None and str(center_name).strip() and db.get(Center, str(center_name).strip()) is None:
        raise HTTPException(
            status_code=422,
            detail=f"Center {center_name} does not exist. Create the center first or enter an existing center name.",
        )

    for field in update_fields:
        value = values[field]
        setattr(subscription, field, str(value).strip() if field == "Center" and value is not None else value)

    try:
        db.commit()
        db.refresh(subscription)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Unable to update subscription: {exc}") from exc

    return subscription


@router.delete("/{id}", status_code=204)
def delete_subscription(id: str, db: Session = Depends(get_db)) -> None:
    subscription = db.get(Subscription, id)
    if subscription is None:
        raise HTTPException(status_code=404, detail="Subscription not found")

    try:
        db.delete(subscription)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Unable to delete subscription: {exc}") from exc
