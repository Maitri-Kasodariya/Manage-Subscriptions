from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

import app.models
from app.api.centers import router as centers_router
from app.api.excel_management import router as excel_management_router
from app.api.excel_validation import router as excel_validation_router
from app.api.imports import router as imports_router
from app.api.reports import router as reports_router
from app.api.subscriptions import router as subscriptions_router
from app.config import Settings, get_settings
from app.database import database_ping, get_db


settings = get_settings()

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(centers_router)
app.include_router(excel_management_router)
app.include_router(excel_validation_router)
app.include_router(imports_router)
app.include_router(reports_router)
app.include_router(subscriptions_router)


@app.get("/health")
def health() -> dict[str, str]:
    database_ping()
    return {"status": "ok", "database": "connected"}


@app.get("/health/db")
def health_db() -> dict[str, str]:
    database_ping()
    return {"status": "ok", "database": "connected"}


@app.get("/schema/tables")
def table_summary(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    rows = db.execute(
        text(
            """
            SELECT
                s.name AS schema_name,
                t.name AS table_name,
                SUM(p.rows) AS row_count
            FROM sys.tables t
            JOIN sys.schemas s
                ON t.schema_id = s.schema_id
            JOIN sys.partitions p
                ON t.object_id = p.object_id
               AND p.index_id IN (0, 1)
            WHERE t.name IN ('CenterMaster', 'Subscription_New')
            GROUP BY s.name, t.name
            ORDER BY s.name, t.name
            """
        )
    ).mappings()

    return [dict(row) for row in rows]


@app.get("/config")
def public_config(settings: Settings = Depends(get_settings)) -> dict[str, object]:
    return {
        "app_name": settings.app_name,
        "app_env": settings.app_env,
        "database": settings.db_name,
        "server": settings.db_host,
    }
