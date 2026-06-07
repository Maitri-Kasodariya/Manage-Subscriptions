import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.center import Center
from app.schemas.center import CenterListResponse, CenterRead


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
    selected_columns = parse_selected_columns(columns)
    columns_sql = ", ".join(f"[{column}]" for column in selected_columns)
    pagination_sql = " OFFSET :skip ROWS"

    if limit is not None:
        params["limit"] = limit
        pagination_sql += " FETCH NEXT :limit ROWS ONLY"

    total = db.execute(
        text(f"SELECT COUNT_BIG(*) FROM [dbo].[CenterMaster]{where_sql}"),
        params,
    ).scalar_one()
    rows = db.execute(
        text(
            f"""
            SELECT {columns_sql}
            FROM [dbo].[CenterMaster]
            {where_sql}
            ORDER BY [Center]
            {pagination_sql}
            """
        ),
        params,
    ).mappings().all()

    return CenterListResponse(items=[dict(row) for row in rows], total=int(total), skip=skip, limit=limit)


@router.get("/{id}", response_model=CenterRead)
def get_center(id: str, db: Session = Depends(get_db)) -> Center:
    center = db.get(Center, id)

    if center is None:
        raise HTTPException(status_code=404, detail="Center not found")

    return center
