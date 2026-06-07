from datetime import date
import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.subscription import Subscription
from app.schemas.subscription import SubscriptionListResponse, SubscriptionRead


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
}

SUBSCRIPTION_LIST_COLUMNS = [
    "Subscription_No",
    "Receipt_No",
    "Subscription_Type",
    "Language",
    "Title",
    "FName",
    "MName",
    "LName",
    "Center",
    "City",
    "State",
    "Country",
    "Pin",
    "MobileNo",
    "Sub_StartDate",
    "Sub_ExpDate",
    "ACC",
    "SubStopStatus",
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
    selected_columns = parse_selected_columns(columns)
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
