import json

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from rapidfuzz import fuzz
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.center import Center
from app.schemas.center import CenterCreate, CenterListResponse, CenterRead, CenterUpdate


router = APIRouter(prefix="/centers", tags=["centers"])


FILTER_FIELDS = {
    "center": "Center",
    "remarks": "Remarks3",
    "delivered_at": "DeliveredAt",
    "delivered_from": "DeliveredFrom",
    "transport": "Transport",
    "coordinator_name": "CoordinatorName",
    "coordinator_mobile": "CoordinatorMobNo",
    "coordinator_email": "CoordinatorEmail",
    "Center": "Center",
    "Remarks3": "Remarks3",
    "DeliveredAt": "DeliveredAt",
    "DeliveredFrom": "DeliveredFrom",
    "Transport": "Transport",
    "CoordinatorName": "CoordinatorName",
    "CoordinatorMobNo": "CoordinatorMobNo",
    "CoordinatorEmail": "CoordinatorEmail",
}

CENTER_COLUMNS = [
    "Center",
    "Remarks3",
    "DeliveredAt",
    "DeliveredFrom",
    "Transport",
    "CoordinatorName",
    "CoordinatorMobNo",
    "CoordinatorEmail",
]

DEFAULT_FUZZY_THRESHOLD = 50.0


def parse_selected_columns(columns: str | None) -> list[str]:
    if not columns:
        return CENTER_COLUMNS

    requested_columns = [column.strip() for column in columns.split(",") if column.strip()]
    invalid_columns = [column for column in requested_columns if column not in CENTER_COLUMNS]

    if invalid_columns:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported columns: {', '.join(invalid_columns)}",
        )

    return requested_columns or CENTER_COLUMNS


def build_filter_expression(
    field: str,
    operator: str,
    value: str,
    index: int,
    params: dict[str, object],
) -> str | None:
    if not value:
        return None

    column = FILTER_FIELDS.get(field)
    if column is None:
        raise HTTPException(status_code=422, detail=f"Unsupported filter field: {field}")

    param_name = f"filter_{index}"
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


def matches_filter(row: dict[str, object], filter_item: dict[str, object]) -> bool:
    field = str(filter_item["field"])
    column = FILTER_FIELDS.get(field)
    if column is None:
        raise HTTPException(status_code=422, detail=f"Unsupported filter field: {field}")

    row_value = text_value(row.get(column))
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
    if operator == "fuzzy":
        return fuzz.WRatio(row_value, search_value) > float(filter_item["threshold"])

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


def list_centers_with_python_filters(
    search: str | None,
    filters: list[dict[str, object]],
    selected_columns: list[str],
    skip: int,
    limit: int | None,
    db: Session,
) -> CenterListResponse:
    rows = db.execute(
        text(
            f"""
            SELECT {", ".join(f"[{column}]" for column in CENTER_COLUMNS)}
            FROM [dbo].[CenterMaster]
            ORDER BY [Center]
            """
        )
    ).mappings().all()

    search_lower = search.lower() if search else None
    matched_rows = []
    for row in rows:
        row_dict = dict(row)
        if search_lower and search_lower not in text_value(row_dict.get("Center")).lower():
            continue
        if not row_matches_filters(row_dict, filters):
            continue
        matched_rows.append(row_dict)

    total = len(matched_rows)
    page_rows = matched_rows[skip:] if limit is None else matched_rows[skip : skip + limit]
    return CenterListResponse(
        items=[{column: row.get(column) for column in selected_columns} for row in page_rows],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("", response_model=CenterListResponse)
def list_centers(
    search: str | None = Query(default=None, description="Search by center name."),
    filters: str | None = Query(default=None, description="JSON array of advanced filters."),
    columns: str | None = Query(default=None, description="Comma-separated list of columns to return."),
    skip: int = Query(default=0, ge=0),
    limit: int | None = Query(default=50, ge=1, le=50000),
    db: Session = Depends(get_db),
) -> CenterListResponse:
    params: dict[str, object] = {"skip": skip}
    filter_conditions = []
    parsed_filters = parse_filter_list(filters)
    selected_columns = parse_selected_columns(columns)

    if filter_has_fuzzy(parsed_filters):
        return list_centers_with_python_filters(search, parsed_filters, selected_columns, skip, limit, db)

    if search:
        params["search"] = f"%{search}%"
        filter_conditions.append("[Center] LIKE :search")

    json_where_clause = build_json_filters(filters, params)
    simple_where_clause = " AND ".join(f"({condition})" for condition in filter_conditions) or None

    if simple_where_clause is not None and json_where_clause is not None:
        where_clause = f"({simple_where_clause}) AND ({json_where_clause})"
    elif simple_where_clause is not None:
        where_clause = simple_where_clause
    else:
        where_clause = json_where_clause

    where_sql = f" WHERE {where_clause}" if where_clause else ""
    columns_sql = ", ".join(f"[{column}]" for column in selected_columns)
    total = db.execute(
        text(f"SELECT COUNT_BIG(*) FROM [dbo].[CenterMaster]{where_sql}"),
        params,
    ).scalar_one()

    top_sql = ""
    if limit is not None:
        top_count = skip + limit
        top_sql = f"TOP {top_count}"

    rows = db.execute(
        text(
            f"""
            SELECT {top_sql} {columns_sql}
            FROM [dbo].[CenterMaster]
            {where_sql}
            ORDER BY [Center]
            """
        ),
        params,
    ).mappings().all()
    if limit is not None:
        rows = rows[skip : skip + limit]

    return CenterListResponse(items=[dict(row) for row in rows], total=int(total), skip=skip, limit=limit)


@router.get("/{id}", response_model=CenterRead)
def get_center(id: str, db: Session = Depends(get_db)) -> Center:
    center = db.get(Center, id)

    if center is None:
        raise HTTPException(status_code=404, detail="Center not found")

    return center


@router.post("", response_model=CenterRead, status_code=201)
def create_center(payload: CenterCreate, db: Session = Depends(get_db)) -> Center:
    center_id = payload.Center.strip()
    if not center_id:
        raise HTTPException(status_code=422, detail="Center is required")

    if db.get(Center, center_id) is not None:
        raise HTTPException(status_code=409, detail=f"Center {center_id} already exists")

    center = Center(**payload.model_dump())
    center.Center = center_id

    try:
        db.add(center)
        db.commit()
        db.refresh(center)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Unable to create center: {exc}") from exc

    return center


@router.put("/{id}", response_model=CenterRead)
async def update_center(id: str, payload: CenterUpdate, request: Request, db: Session = Depends(get_db)) -> Center:
    center = db.get(Center, id)
    if center is None:
        raise HTTPException(status_code=404, detail="Center not found")

    raw_payload = await request.json()
    if not isinstance(raw_payload, dict):
        raise HTTPException(status_code=422, detail="Update payload must be an object")

    values = payload.model_dump()
    for field in raw_payload:
        if field in values:
            setattr(center, field, values[field])

    try:
        db.commit()
        db.refresh(center)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Unable to update center: {exc}") from exc

    return center


@router.delete("/{id}", status_code=204)
def delete_center(id: str, db: Session = Depends(get_db)) -> None:
    center = db.get(Center, id)
    if center is None:
        raise HTTPException(status_code=404, detail="Center not found")

    subscription_count = db.execute(
        text("SELECT COUNT_BIG(*) FROM [dbo].[Subscription_New] WHERE [Center] = :center"),
        {"center": id},
    ).scalar_one()
    if int(subscription_count) > 0:
        raise HTTPException(
            status_code=409,
            detail=f"Center {id} has {int(subscription_count)} subscription records. Delete or move them before deleting this center.",
        )

    try:
        db.delete(center)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Unable to delete center: {exc}") from exc
