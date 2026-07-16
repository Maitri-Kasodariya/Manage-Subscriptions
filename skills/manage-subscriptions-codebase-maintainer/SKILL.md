---
name: manage-subscriptions-codebase-maintainer
description: Understand, maintain, debug, and enhance this Manage Subscriptions repository. Use when an AI agent needs to modify backend FastAPI APIs, React pages, SQL Server models/queries, Excel renewal import, reports, filters, CRUD flows, documentation, tests, or local validation for this specific project.
---

# Manage Subscriptions Codebase Maintainer

## Purpose

Use this skill to make code changes in the Manage Subscriptions project with enough project context to avoid breaking existing flows.

This skill is for development work. For only setup/run/restart tasks, use `manage-subscriptions-run-local`.

## First Read

Before editing, inspect the request and read only the relevant docs:

- `README.md`: setup, run commands, environment variables.
- `USER_GUIDE.md`: user-facing product guide.
- `TECHNICAL.md`: architecture, file map, flows, edit points.
- `FEATURES.md`: product behavior and user-facing functions.

Read source files directly before changing them. Do not rely only on documentation.

## Project Map

Backend:

```text
backend/app/main.py                  FastAPI app, CORS, router registration
backend/app/config.py                environment settings and SQLAlchemy URL
backend/app/database.py              engine, session, health ping
backend/app/models/center.py         dbo.CenterMaster mapping
backend/app/models/subscription.py   dbo.Subscription_New mapping
backend/app/schemas/center.py        center API schemas
backend/app/schemas/subscription.py  subscription API schemas
backend/app/api/centers.py           center list/filter/CRUD
backend/app/api/subscriptions.py     subscription list/filter/CRUD
backend/app/api/imports.py           Excel read, subscription exists, commit
backend/app/api/excel_validation.py  Excel validation rules and row errors
backend/app/api/excel_management.py  New/Renewal Excel split/download
backend/app/api/reports.py           ReportLab PDF reports
```

Frontend:

```text
frontend/src/main.tsx                React mount
frontend/src/App.tsx                 state-based page routing
frontend/src/layouts/AppLayout.tsx   sidebar, page ids, page titles
frontend/src/services/api.ts         Axios API client and report URL builders
frontend/src/types/api.ts            shared API types
frontend/src/pages/Centers.tsx       centers table/filter UI
frontend/src/pages/Subscriptions.tsx subscriptions table/filter UI
frontend/src/pages/CreateRecord.tsx  center/subscription create/edit form
frontend/src/pages/RenewalImport.tsx Excel renewal comparison/commit UI
frontend/src/pages/SubscriptionImport.tsx Excel new subscription import UI
frontend/src/pages/ExcelValidation.tsx selectable Excel validation UI
frontend/src/pages/ExcelManagement.tsx New/Renewal Excel split/download UI
frontend/src/pages/ReportGeneration.tsx report inputs, preview, download
```

## Non-Negotiable Rules

- Do not invent database columns. Confirm exact SQL Server names in models/schemas/types.
- Do not create new database tables unless the user explicitly asks.
- Do not run write endpoints or import commits against the real database unless the user explicitly asks.
- Keep frontend page additions wired in both `App.tsx` and `AppLayout.tsx`.
- Keep backend endpoint additions wired in `main.py`.
- Use `apply_patch` for manual file edits.
- After backend changes, run `python -m compileall app`.
- After frontend changes, run `npm run build` when practical.

## Change Workflow

1. Identify the feature area:
   - Centers
   - Subscriptions
   - Create/edit record
   - Renewal import
   - Excel validation
   - Excel management
   - Report generation
   - Shared API/types/layout
   - Backend config/database
   - Documentation

2. Read the relevant source files.

3. Trace the full request path:

```text
UI component
  -> frontend/src/services/api.ts
  -> backend/app/api/<module>.py
  -> model/schema/database query
  -> response type
  -> UI render/state
```

4. Make minimal scoped edits.

5. Validate with compile/build and safe read-only checks.

6. In the final response, state changed files, tests run, and any risks.

## Backend Patterns

### Endpoint Structure

Use existing router files before creating new ones.

Typical backend endpoint:

```python
@router.get("")
def list_rows(db: Session = Depends(get_db)):
    ...
```

Use `db: Session = Depends(get_db)` for database work.

Return Pydantic schemas where the module already uses response models.

### SQL Server Access

The project uses both SQLAlchemy model queries and raw SQL text queries.

Use raw SQL when:

- Existing code nearby uses raw SQL.
- Dynamic column selection/filtering is already implemented that way.
- Report queries need precise joins/aggregation.

Avoid SQL Server functions unless tested on the target server. In this project, `TRY_CONVERT` was not supported on the deployed SQL Server.

### Models and Schemas

If a database field is added to the app:

1. Add it to the SQLAlchemy model.
2. Add it to the Pydantic schema.
3. Add it to `frontend/src/types/api.ts`.
4. Add it to UI columns/forms/filters if needed.

### Transactions and Writes

Writes happen in:

- `centers.py`
- `subscriptions.py`
- `imports.py`

Be careful with:

- `POST /imports/commit`
- create/update/delete endpoints

For tests, prefer read-only endpoints unless the user permits writes.

## Frontend Patterns

### Navigation

This app does not use React Router.

Page ids live in `AppLayout.tsx`:

```ts
export type AppPage = ...
```

Visible sidebar items live in:

```ts
const navigationItems
```

Page rendering lives in `App.tsx`:

```ts
function renderPage()
```

To add a page, update both files.

### API Client

All normal API calls should go through:

```text
frontend/src/services/api.ts
```

Report PDF preview/download uses URL builder functions in this same file.

Use `getApiErrorMessage` for user-facing error messages when possible.

### Types

Keep TypeScript response/request types in:

```text
frontend/src/types/api.ts
```

If the backend response changes, update these types.

## Feature-Specific Guidance

### Centers

Files:

```text
backend/app/api/centers.py
backend/app/models/center.py
backend/app/schemas/center.py
frontend/src/pages/Centers.tsx
frontend/src/types/api.ts
```

When changing filters or display columns, update backend allowed/query logic and frontend dropdown/settings logic together.

### Subscriptions

Files:

```text
backend/app/api/subscriptions.py
backend/app/models/subscription.py
backend/app/schemas/subscription.py
frontend/src/pages/Subscriptions.tsx
frontend/src/types/api.ts
```

The subscription primary key is `Subscription_No`.

When changing update behavior, remember the user previously wanted only `Subscription_No` mandatory for updates.

### Create/Edit Records

Files:

```text
frontend/src/pages/CreateRecord.tsx
frontend/src/services/api.ts
backend/app/api/centers.py
backend/app/api/subscriptions.py
```

First-column links from list pages open edit mode in a new tab/window flow. Keep that behavior unless the user asks otherwise.

### Renewal Import

Files:

```text
frontend/src/pages/RenewalImport.tsx
backend/app/api/imports.py
frontend/src/services/api.ts
frontend/src/types/api.ts
```

Current flow:

```text
Upload Excel
  -> POST /imports/read
  -> frontend maps fields
  -> lookup by Subscription_No
  -> show existing vs incoming values
  -> user selects incoming fields
  -> POST /imports/commit
```

Do not reintroduce the old removed Import Excel / Review Errors validation workflow unless the user explicitly asks.

### Subscription Import

Files:

```text
frontend/src/pages/SubscriptionImport.tsx
backend/app/api/imports.py
frontend/src/services/api.ts
frontend/src/types/api.ts
```

Current flow:

```text
Upload Excel
  -> POST /imports/read
  -> frontend auto-maps columns
  -> scan marks Needs Fix only for empty Subscription_No or duplicate Subscription_No in the file
  -> Commit Valid Rows sends status=New rows to POST /imports/commit
```

Do not add broad required-field scan checks unless the user explicitly asks. Missing non-Subscription_No values should be allowed through scan and reported as commit failures if the backend/database rejects the row.

### Excel Validation

Files:

```text
backend/app/api/excel_validation.py
frontend/src/pages/ExcelValidation.tsx
frontend/src/services/api.ts
frontend/src/types/api.ts
```

Current flow:

```text
Upload Excel
  -> select New or Renew
  -> user checks/unchecks rules
  -> POST /excel-validation/validate with enabled_rule_ids
  -> backend reads Excel and runs selected rules
  -> frontend shows row errors in sticky right-side Error column
```

Rule guidance:

- Keep New and Renew rule sets separate.
- Add backend rule metadata to `NEW_RULES` or `RENEW_RULES`.
- Add matching frontend metadata in `ExcelValidation.tsx`.
- Add/update TypeScript fields in `frontend/src/types/api.ts`.
- If a rule can be disabled, backend must skip any database lookup needed only by that rule.
- Avoid per-row database queries. Batch values from the Excel file and query once or in chunks.

Current rule operations:

- `excel_mandatory_fields`
- `database_exists`
- `database_subscription_exists`
- `excel_value_equals`
- `excel_value_in`
- `excel_value_by_country`

### Excel Management

Files:

```text
backend/app/api/excel_management.py
frontend/src/pages/ExcelManagement.tsx
frontend/src/services/api.ts
frontend/src/types/api.ts
```

Current flow:

```text
Upload one or more Excel files
  -> split rows by subscription type
  -> preview New and Renewal outputs
  -> download generated Excel files
```

Important behavior:

- This workflow is read-only and does not write to SQL Server.
- New Excel output uppercases string values before preview/download.
- Renewal Excel output is not uppercased here.

### Reports

Files:

```text
backend/app/api/reports.py
frontend/src/pages/ReportGeneration.tsx
frontend/src/services/api.ts
```

Report types:

- Center Listing
- Center Labels
- Hand Delivery
- Courier Summary
- Post
- OS Summary
- OS Labels

Backend report flow:

```text
route handler
  -> build_*_pdf
  -> load data
  -> draw_*_page
  -> Response(application/pdf)
```

Frontend report flow:

```text
ReportGeneration.tsx inputs
  -> URL builder in services/api.ts
  -> iframe preview or window.open download
```

Performance notes:

- Large `DeliveredFrom` values can produce large PDFs.
- Keep SQL queries compact.
- Avoid huge `IN (...)` parameter lists if a join can filter by `CenterMaster.DeliveredFrom`.
- Keep DeliveredFrom matching exact unless the user asks for contains/fuzzy behavior.
- OS Summary and OS Labels use an exact center list. `DeliveredFrom` is optional for these report types.
- OS Labels use ST-12 sizing on A4 portrait: 12 labels per page, 2 columns x 6 rows. The physical slot is `100 mm x 44.15 mm`; the printed box is intentionally smaller at `97 mm x 42 mm` to avoid printer overflow.
- OS Labels read subscriptions per center and use `WITH (NOLOCK)` because the report is read-only. Keep the Python-side sort after loading rows.
- For OS Labels performance, the database should have an index on `dbo.Subscription_New (Center, Sub_ExpDate)`. Do not create indexes without explicit user approval.

Default overseas center list for OS Summary and OS Labels:

```text
AUSTRALIA, AUSTRIA, CANADA, GERMANY, GERMANY_ASHRAM_ENGLISH, ITALY, MALAYSIA, NEPAL, NEPAL_KATHMANDU, NEW ZEALAND, SINGAPORE_ASHRAM_ENGLISH, SINGAPORE_ASHRAM_GUJRATI, SINGAPORE_ASHRAM_HINDI, SOUTH AFRICA, SWITZERLAND, U. A. E., U. S. A., UK_ASHRAM_ENGLISH, UK, UK_ASHRAM_GUJRATI, UK_ASHRAM_HINDI
```

## Validation Commands

Backend:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m compileall app
```

Frontend:

```powershell
cd frontend
npm run build
```

Safe runtime checks:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 20
Invoke-RestMethod -Uri "http://127.0.0.1:8000/schema/tables" -TimeoutSec 30
Invoke-RestMethod -Uri "http://127.0.0.1:8000/centers?limit=1" -TimeoutSec 30
Invoke-RestMethod -Uri "http://127.0.0.1:8000/subscriptions?limit=1" -TimeoutSec 30
Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:5173" -TimeoutSec 20
```

If the build creates `frontend/tsconfig.tsbuildinfo`, it is generated cache and should stay ignored.

## Troubleshooting Decision Tree

Backend import/compile error:

- Check the edited Python file.
- Run `python -m compileall app`.
- Check missing imports or type names.

Frontend blank page:

- Run `npm run build`.
- Check browser console if available.
- Check `App.tsx` and `AppLayout.tsx` page wiring.

Network error:

- Check `http://127.0.0.1:8000/health`.
- Check `frontend/src/services/api.ts` base URL or `frontend/.env`.
- Check backend CORS in `backend/app/main.py` and `backend/app/config.py`.

Report preview blank:

- Call the report URL directly.
- Check if response is `application/pdf` or JSON error.
- Check backend logs.
- Look for heavy SQL/report generation.

Database error:

- Inspect the exact SQL Server error text.
- Avoid unsupported SQL functions.
- Verify table/column names against models and existing code.

## Final Response Checklist

Report:

- What feature/code path changed.
- Files changed.
- Validation commands run.
- Whether backend/frontend were restarted.
- Any remaining risk or manual test needed.

Do not include secrets from `.env`.
