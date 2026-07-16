# Technical Guide

This document explains how the project is structured and where to make changes. It is intended for a developer who did not build the app but needs to maintain or extend it.

For install and run instructions, see `README.md`.
For user-facing product instructions, see `USER_GUIDE.md`.
For common failures, causes, and fixes, see `COMMON_ISSUES.md`.

## System Overview

The application is a local-first web app connected to an existing Microsoft SQL Server database.

High-level flow:

```text
Browser
  -> React frontend on http://127.0.0.1:5173
  -> Axios/fetch calls to FastAPI on http://127.0.0.1:8000
  -> SQLAlchemy + pyodbc
  -> Existing SQL Server database
```

Primary database tables:

- `dbo.CenterMaster`
- `dbo.Subscription_New`

The app does not use database migrations. Models are mapped to existing tables.

## Backend Architecture

Backend root:

```text
backend/app/
|-- main.py
|-- config.py
|-- database.py
|-- models/
|-- schemas/
|-- api/
|-- services/
|-- tests/
`-- utils/
```

### Backend Entry Point

File: `backend/app/main.py`

Responsibilities:

- Creates the FastAPI app.
- Configures CORS.
- Registers API routers.
- Exposes health/config/schema utility endpoints.

Router registration:

```python
app.include_router(centers_router)
app.include_router(excel_management_router)
app.include_router(excel_validation_router)
app.include_router(imports_router)
app.include_router(reports_router)
app.include_router(subscriptions_router)
```

When adding a new backend module:

1. Create a router file in `backend/app/api/`.
2. Define `router = APIRouter(prefix="/...", tags=["..."])`.
3. Import and include it in `main.py`.

### Configuration

File: `backend/app/config.py`

This file defines the `Settings` class using `pydantic-settings`.

Important environment variables:

- `APP_NAME`
- `APP_ENV`
- `API_HOST`
- `API_PORT`
- `CORS_ORIGINS`
- `DB_HOST`
- `DB_PORT`
- `DB_NAME`
- `DB_USER`
- `DB_PASSWORD`
- `DB_DRIVER`
- `DB_ENCRYPT`
- `DB_TRUST_SERVER_CERTIFICATE`

The SQLAlchemy URL is built in `Settings.sqlalchemy_url`.

Authentication behavior:

- If `DB_USER` and `DB_PASSWORD` are present, SQL login is used.
- If they are empty, Windows authentication is used with `Trusted_Connection=yes`.

Named SQL Server instances are supported. If `DB_HOST` contains a backslash, the code does not append `,DB_PORT`.

### Database Session

File: `backend/app/database.py`

Key objects/functions:

- `Base`: SQLAlchemy declarative base.
- `engine`: SQLAlchemy engine.
- `SessionLocal`: SQLAlchemy session factory.
- `get_db()`: FastAPI dependency that yields a database session.
- `database_ping()`: Runs `SELECT 1` for health checks.

Typical endpoint pattern:

```python
@router.get("")
def list_items(db: Session = Depends(get_db)):
    ...
```

Use `get_db` for request-scoped sessions. Do not create new engines inside endpoints.

## Backend Models

### Center Model

File: `backend/app/models/center.py`

Maps:

```text
dbo.CenterMaster
```

Primary key:

```text
Center
```

Relationship:

```python
subscriptions
```

This is a view-only relationship to `Subscription.Center`. It is not backed by a real SQL Server foreign key.

### Subscription Model

File: `backend/app/models/subscription.py`

Maps:

```text
dbo.Subscription_New
```

Primary key:

```text
Subscription_No
```

Important fields include:

- `Subscription_No`
- `Receipt_No`
- `Subscription_Type`
- `Language`
- `Title`
- `FName`
- `MName`
- `LName`
- `Address`
- `Center`
- `City`
- `State`
- `Country`
- `Pin`
- `PhoneNo`
- `MobileNo`
- `Sub_StartDate`
- `Sub_ExpDate`
- `DeliveredAt`
- `DeliveredFrom`
- `Transport`
- `AbbL`

When adding or changing model fields:

1. Confirm the exact SQL Server column name.
2. Add it to the SQLAlchemy model.
3. Add it to the relevant Pydantic schema.
4. Add it to frontend types if the UI reads or writes it.

Do not invent columns. These models should mirror the existing database.

## Backend Schemas

Folder:

```text
backend/app/schemas/
```

Files:

- `center.py`
- `subscription.py`

Schemas define API input/output shapes.

Use schemas for:

- API response models.
- Create payload validation.
- Update payload validation.
- Paginated response shapes.

When a frontend form says a field is required, the backend create schema should usually enforce the same rule.

## Backend API Modules

### Centers API

File: `backend/app/api/centers.py`

Routes:

- `GET /centers`
- `GET /centers/{id}`
- `POST /centers`
- `PUT /centers/{id}`
- `DELETE /centers/{id}`

Responsibilities:

- List center records.
- Filter/search centers.
- Support selected display columns.
- Create/update/delete center records.
- Support fuzzy matching where implemented.

Common edit points:

- Add a filter operator: update filter parsing and SQL condition builder.
- Add a displayed/allowed field: update model/schema/frontend type.
- Change pagination: update list endpoint and frontend page.

### Subscriptions API

File: `backend/app/api/subscriptions.py`

Routes:

- `GET /subscriptions`
- `GET /subscriptions/{id}`
- `POST /subscriptions`
- `PUT /subscriptions/{id}`
- `DELETE /subscriptions/{id}`

Responsibilities:

- List subscription records.
- Search/filter by subscription fields.
- Allow selected columns.
- Create/update/delete subscription records.
- Support fuzzy matching where implemented.

Common edit points:

- Add a field to filter dropdown: check frontend `Subscriptions.tsx` and backend allowed column/filter logic.
- Change update validation: check subscription schema and endpoint.
- Tune fuzzy search: check RapidFuzz logic in the endpoint.

### Imports API

File: `backend/app/api/imports.py`

Routes:

- `POST /imports/read`
- `GET /imports/subscriptions/{subscription_no}/exists`
- `POST /imports/commit`

Responsibilities:

- Read uploaded Excel files using pandas.
- Return Excel columns and row data to the frontend.
- Check whether a subscription number exists.
- Commit reviewed rows as new subscriptions or renewals.

Important behavior:

- `.xlsx` and `.xls` are supported.
- The endpoint reads Excel rows for import flows. Full rule-based validation lives in `excel_validation.py`.
- Subscription Import frontend scan only checks that `Subscription_No` is present and not duplicated inside the Excel file.
- Other missing/invalid fields are allowed through the scan and are reported by backend/database commit errors if insertion fails.
- Commit uses database writes. Be careful when testing against production data.

Commit behavior:

```text
status = New
  -> INSERT into dbo.Subscription_New

status = Renewal
  -> UPDATE dbo.Subscription_New by Subscription_No
```

Each row is handled with a nested transaction. At the end:

- If at least one row succeeds, the session commits.
- If none succeed, the session rolls back.

Enhancement points:

- Add stricter commit validation in `clean_commit_data`, `insert_subscription`, or `update_subscription`.
- Add dry-run mode before writes.
- Add error report output.

### Excel Management API

File: `backend/app/api/excel_management.py`

Routes:

- `POST /excel-management/new-renewal-segregation`

Responsibilities:

- Read one or more uploaded Excel files.
- Detect the subscription type column.
- Split rows into New and Renewal groups.
- Map uploaded rows into the New and Renewal Excel templates.
- Return preview rows and generated `.xlsx` download payloads.

This API is read-only and does not touch SQL Server.

New Excel output uppercases string values before preview/download. Renewal output is not uppercased here.

### Excel Validation API

File: `backend/app/api/excel_validation.py`

Routes:

- `POST /excel-validation/validate`

Responsibilities:

- Read uploaded `.xls` or `.xlsx` files.
- Validate rows as New or Renew based on `import_type`.
- Accept `enabled_rule_ids` so the frontend can skip unchecked rules.
- Return structured row errors with `rule_id`, `field`, and `message`.
- Return the active rule list in `summary.rules`.

Rule architecture:

- Rules are stored in `NEW_RULES` and `RENEW_RULES`.
- Each rule has an `id`, `flow`, `field`, `label`, and `operation`.
- `validate_row_with_rules` dispatches to validators by `operation`.
- The frontend has matching rule metadata in `ExcelValidation.tsx` for pre-validation display.

Current operation types:

- `excel_mandatory_fields`
- `database_exists`
- `database_subscription_exists`
- `excel_value_equals`
- `excel_value_in`
- `excel_value_by_country`

Performance notes:

- Center validation loads `CenterMaster.Center` once into memory, only if the center rule is enabled.
- Renew subscription existence collects unique Excel `subscription_no` values and queries `Subscription_New` in chunks of 1000.
- If a database-backed rule is unchecked, its database lookup is skipped.

### Reports API

File: `backend/app/api/reports.py`

Routes:

- `GET /reports/center-listing/pdf`
- `GET /reports/center-labels/pdf`
- `GET /reports/hand-delivery/pdf`
- `GET /reports/courier-summary/pdf`
- `GET /reports/post/pdf`
- `GET /reports/os-summary/pdf`
- `GET /reports/os-labels/pdf`

Responsibilities:

- Query centers/subscriptions.
- Generate PDFs using ReportLab.
- Return PDFs as `application/pdf`.

Key helper sections:

- Data cleanup/date helpers near top.
- SQL loaders such as `load_centers`, `load_subscriptions_for_centers`, summary loaders.
- Drawing helpers such as `draw_text`, `draw_wrapped_text`.
- Per-report page renderers such as `draw_center_page`, `draw_hand_delivery_page`.
- PDF builders such as `build_center_listing_pdf`.
- FastAPI route handlers at the bottom.

Important report data flow:

```text
Frontend builds report URL
  -> FastAPI report endpoint
  -> build_*_pdf function
  -> load data from SQL Server
  -> draw pages with ReportLab
  -> return PDF bytes
  -> frontend iframe preview or download
```

Important performance note:

For center listing and labels, `load_subscriptions_for_centers` joins `Subscription_New` to `CenterMaster` by center name and filters by `DeliveredFrom`. This avoids creating a huge `IN (...)` query for delivered-from values like `GOREGAON`.

For OS reports, center filtering is exact and driven by a user-provided center list. `parse_center_filter_list` accepts comma-separated or newline-separated values and removes duplicates. OS Summary uses `load_os_summary_rows`. OS Labels uses `load_os_label_subscriptions` and reads subscriptions per center to avoid bad SQL Server plans for large `IN (...)` lists.

OS Labels layout:

- Report type: `OS Labels`
- Backend endpoint: `GET /reports/os-labels/pdf`
- Frontend URL builder: `osLabelsReportPdfUrl`
- Frontend option: `os-labels` in `ReportGeneration.tsx`
- Sheet: A4 portrait
- Label format: ST-12, 12 labels per page, 2 columns x 6 rows
- Physical slot: `100 mm x 44.15 mm`
- Printed box: `97 mm x 42 mm`, centered inside the slot to avoid printer overflow
- Watermark: `AbbL`
- Label text default: `MJ26`

OS Summary and OS Labels:

- `Delivered From` is optional. When blank, the backend does not filter by delivered-from.
- `Center List` is required and should use exact center names from `CenterMaster.Center`.
- Subscriptions are eligible when `Sub_ExpDate >= subscription_end_date`.
- For good performance, keep an index on `dbo.Subscription_New (Center, Sub_ExpDate)`.

SQL Server compatibility note:

Avoid `TRY_CONVERT` unless you confirm the target SQL Server version supports it. Some deployed SQL Server versions in this project did not support it.

Report enhancement points:

- Add a new report type:
  1. Add a new backend builder function in `reports.py`.
  2. Add a new route in `reports.py`.
  3. Add a URL builder in `frontend/src/services/api.ts`.
  4. Add a report type option in `ReportGeneration.tsx`.
  5. Add conditional fields/filters in `ReportGeneration.tsx`.

- Change PDF layout:
  - Edit the relevant `draw_*_page` function.
  - Keep A4 dimensions and margins in mind.
  - Test both preview and downloaded PDF.

## Frontend Architecture

Frontend root:

```text
frontend/src/
|-- main.tsx
|-- App.tsx
|-- layouts/
|-- pages/
|-- components/
|-- services/
`-- types/
```

### Frontend Entry Point

File: `frontend/src/main.tsx`

Responsibilities:

- Mounts the React app.
- Imports global/font setup.

### Page Routing

File: `frontend/src/App.tsx`

This app uses simple state-based routing, not React Router.

Current page is stored in:

```ts
const [activePage, setActivePage] = useState<AppPage>(...)
```

The selected page is read from:

```text
?page=...
```

Allowed pages are listed in `allowedPages`.

Page rendering happens in:

```ts
function renderPage()
```

Navigation can also be triggered by a browser event:

```ts
window.dispatchEvent(new CustomEvent('app:navigate', { detail: 'subscriptions' }));
```

To add a new page:

1. Create `frontend/src/pages/NewPage.tsx`.
2. Add the page name to `AppPage` in `AppLayout.tsx`.
3. Add it to `allowedPages` in `App.tsx`.
4. Add a `case` in `renderPage`.
5. Add a sidebar item in `AppLayout.tsx` if it should be visible.

### Layout and Sidebar

File: `frontend/src/layouts/AppLayout.tsx`

Responsibilities:

- Defines the `AppPage` union type.
- Defines sidebar navigation items.
- Defines page labels.
- Renders the permanent/temporary Material UI drawer.

If a page still appears in the sidebar, check:

```ts
const navigationItems
```

If a page title is wrong, check:

```ts
const pageLabels
```

### API Client

File: `frontend/src/services/api.ts`

Responsibilities:

- Creates the Axios instance.
- Defines frontend functions for backend API calls.
- Builds PDF report URLs.
- Converts backend errors into readable UI messages.

Base URL:

```ts
baseURL: import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000'
```

If backend host/port changes, update `frontend/.env`:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Add a new API function here when adding backend endpoints.

### Types

File: `frontend/src/types/api.ts`

Responsibilities:

- Shared TypeScript shapes for API responses and payloads.
- Center/subscription row types.
- Import/commit response types.

When backend schemas change, update this file so TypeScript catches frontend mismatches.

## Frontend Pages

### Dashboard

File: `frontend/src/pages/Dashboard.tsx`

Landing page for the app.

### Centers

File: `frontend/src/pages/Centers.tsx`

Responsibilities:

- Display center rows.
- Allow filters/search/pagination.
- Allow column selection.
- Link first column values to edit forms.
- Open create/edit screens.

Related backend:

- `backend/app/api/centers.py`

### Subscriptions

File: `frontend/src/pages/Subscriptions.tsx`

Responsibilities:

- Display subscription rows.
- Allow filters/search/pagination.
- Allow column selection.
- Link first column values to edit forms.
- Open create/edit screens.

Related backend:

- `backend/app/api/subscriptions.py`

### Create/Edit Record

File: `frontend/src/pages/CreateRecord.tsx`

Responsibilities:

- Shared form for creating/updating centers and subscriptions.
- Determines record type from props:

```ts
recordType="center" | "subscription"
mode="create" | "edit"
```

Trigger points:

- `App.tsx` renders it for `create-center`, `create-subscription`, `edit-center`, and `edit-subscription`.
- Centers/Subscriptions pages dispatch navigation to open it.

### Renewal Import

File: `frontend/src/pages/RenewalImport.tsx`

Responsibilities:

- Upload Excel file.
- Auto-map Excel fields to subscription fields.
- Show one row at a time.
- Fetch existing subscription by `Subscription_No`.
- Show existing values beside incoming values.
- Let user choose fields to apply.
- Commit one row at a time.
- Mark committed page numbers visually.

Related frontend API functions:

- `uploadImportRows`
- `checkSubscriptionExists`
- `getSubscription`
- `commitImportRows`

Related backend:

- `backend/app/api/imports.py`
- `backend/app/api/subscriptions.py`

### Subscription Import

File: `frontend/src/pages/SubscriptionImport.tsx`

Responsibilities:

- Upload Excel file.
- Auto-map Excel columns to subscription fields.
- Show preview rows.
- Mark `Needs Fix` only for empty `Subscription_No` or duplicate `Subscription_No` inside the same Excel file.
- Commit valid rows as `New` subscriptions through `POST /imports/commit`.
- Show per-row commit results.

Related frontend API functions:

- `uploadImportRows`
- `commitImportRows`

Related backend:

- `backend/app/api/imports.py`

### Report Generation

File: `frontend/src/pages/ReportGeneration.tsx`

Responsibilities:

- Select report type.
- Collect report inputs.
- Build preview/download URLs.
- Render PDF preview in an iframe.

Related frontend URL builders:

- `centerListingReportPdfUrl`
- `centerLabelsReportPdfUrl`
- `handDeliveryReportPdfUrl`
- `courierSummaryReportPdfUrl`
- `postReportPdfUrl`
- `osSummaryReportPdfUrl`
- `osLabelsReportPdfUrl`

Related backend:

- `backend/app/api/reports.py`

### Excel Validation

File: `frontend/src/pages/ExcelValidation.tsx`

Responsibilities:

- Upload Excel files for validation.
- Select validation type: New or Renew.
- Display validation rules at the top with checkboxes.
- Send enabled rule ids to the backend.
- Render Excel rows in a scrollable grid.
- Keep the Error column sticky on the right.
- Highlight rows with errors.
- Let users mark row errors as resolved/reopened locally.

Related frontend API functions:

- `validateExcelFile`

Related backend:

- `backend/app/api/excel_validation.py`

## Common Flows

### App Startup

```text
User opens http://127.0.0.1:5173
  -> Vite serves React app
  -> main.tsx mounts App
  -> App reads ?page=... or defaults to dashboard
  -> AppLayout renders sidebar and page content
```

### Health Check

```text
GET /health
  -> main.py health()
  -> database_ping()
  -> SELECT 1
  -> { status: "ok", database: "connected" }
```

### Centers/Subcriptions List

```text
User changes filters/pagination
  -> Centers.tsx or Subscriptions.tsx updates state
  -> API function in services/api.ts is called
  -> FastAPI endpoint receives query params
  -> SQLAlchemy builds query/raw SQL
  -> Response returns items,total,skip,limit
  -> MUI table renders rows
```

### Create/Edit

```text
User clicks first column link or create button
  -> Navigation changes active page
  -> CreateRecord.tsx loads if edit mode
  -> User submits form
  -> POST or PUT request
  -> Backend validates payload
  -> SQL Server insert/update
```

### Renewal Import

```text
User uploads Excel
  -> POST /imports/read
  -> pandas reads workbook
  -> rows and columns return to frontend
  -> frontend maps columns
  -> user reviews row by row
  -> optional existing subscription lookup
  -> user commits selected fields
  -> POST /imports/commit
  -> backend INSERT or UPDATE
```

### Excel Validation

```text
User uploads Excel
  -> user selects New or Renew
  -> user checks/unchecks validation rules
  -> POST /excel-validation/validate with enabled_rule_ids
  -> backend reads rows with pandas
  -> backend runs selected rules only
  -> row-level structured errors return
  -> frontend shows errors in sticky right column
```

### Report Preview

```text
User selects report type and inputs
  -> ReportGeneration.tsx builds PDF URL
  -> iframe loads backend PDF endpoint
  -> backend queries SQL Server
  -> ReportLab builds PDF bytes
  -> iframe displays PDF
```

## Adding New Features

### Add a New Backend Endpoint

1. Pick or create a file in `backend/app/api/`.
2. Add a route on the router.
3. Use `db: Session = Depends(get_db)` for database access.
4. Add Pydantic schemas in `backend/app/schemas/` if needed.
5. Include the router in `main.py` if it is a new API file.
6. Add a frontend function in `frontend/src/services/api.ts`.
7. Add TypeScript types in `frontend/src/types/api.ts`.

### Add a New Frontend Page

1. Create a component in `frontend/src/pages/`.
2. Add a page id to `AppPage` in `AppLayout.tsx`.
3. Add sidebar entry in `navigationItems` if needed.
4. Add page label in `pageLabels`.
5. Add allowed page and render case in `App.tsx`.

### Add a New Subscription Field

1. Verify exact SQL Server column name.
2. Add field to `Subscription` model.
3. Add field to backend schema.
4. Add field to `Subscription` / `SubscriptionCreate` in `frontend/src/types/api.ts`.
5. Add field to forms/tables/filter dropdowns if needed.
6. Test list, create, update, and import flows.

### Add a New Report Type

1. Add a PDF builder in `backend/app/api/reports.py`.
2. Add a route returning `Response(..., media_type="application/pdf")`.
3. Add a frontend URL builder in `frontend/src/services/api.ts`.
4. Add report type to `ReportGeneration.tsx`.
5. Add conditional inputs and preview/download handling.
6. Test with both small and large Delivered From values.

## Testing Checklist

After backend changes:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m compileall app
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Check:

```text
http://127.0.0.1:8000/health
http://127.0.0.1:8000/docs
```

After frontend changes:

```powershell
cd frontend
npm run build
npm run dev
```

Manual checks:

- Dashboard opens.
- Centers list loads.
- Subscriptions list loads.
- Create/edit form opens from the first column link.
- Subscription Import can scan Excel and show preview rows.
- Renewal Import can read Excel.
- Report Generation preview and download work.

## Known Constraints

- The database schema is existing and should not be changed casually.
- There is no migration system.
- `CenterMaster.Center` and `Subscription_New.Center` are logically related but not enforced by a SQL Server foreign key.
- Some data values may not match perfectly between centers and subscriptions.
- Report generation can be heavy for Delivered From values that include many centers.
- OS Labels can be heavy because it may generate hundreds of labels. The database should have an index on `Subscription_New.Center` and preferably `(Center, Sub_ExpDate)`.
- SQL Server compatibility differs by installation; avoid newer SQL functions unless tested on the target server.

## Generated Files

These should not be committed:

- `backend/.env`
- `frontend/.env`
- `frontend/node_modules/`
- `frontend/dist/`
- `*.tsbuildinfo`
- `__pycache__/`
- `*.pyc`

## Quick File Map

```text
Backend startup                backend/app/main.py
Backend settings               backend/app/config.py
Database connection            backend/app/database.py
Center model                   backend/app/models/center.py
Subscription model             backend/app/models/subscription.py
Center API                     backend/app/api/centers.py
Subscription API               backend/app/api/subscriptions.py
Excel import/commit API        backend/app/api/imports.py
Excel management API           backend/app/api/excel_management.py
Excel validation API           backend/app/api/excel_validation.py
PDF report API                 backend/app/api/reports.py

Frontend startup               frontend/src/main.tsx
Page routing                   frontend/src/App.tsx
Sidebar/layout                 frontend/src/layouts/AppLayout.tsx
API client                     frontend/src/services/api.ts
Shared API types               frontend/src/types/api.ts
Centers page                   frontend/src/pages/Centers.tsx
Subscriptions page             frontend/src/pages/Subscriptions.tsx
Create/edit page               frontend/src/pages/CreateRecord.tsx
Renewal import page            frontend/src/pages/RenewalImport.tsx
Subscription import page       frontend/src/pages/SubscriptionImport.tsx
Excel management page          frontend/src/pages/ExcelManagement.tsx
Excel validation page          frontend/src/pages/ExcelValidation.tsx
Report generation page         frontend/src/pages/ReportGeneration.tsx
```
