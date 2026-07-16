---
name: manage-subscriptions-run-local
description: Set up, run, restart, and verify the local Manage Subscriptions project. Use when an AI agent needs to install dependencies, configure environment files, start or stop the FastAPI backend and React frontend, check SQL Server connectivity, run health checks, or troubleshoot local server startup failures.
---

# Manage Subscriptions Run Local

## Purpose

Use this skill to bring the Manage Subscriptions project up locally and verify it is working. The project has a FastAPI backend, React/Vite frontend, and an existing Microsoft SQL Server database.

## Project Shape

Assume the repository root contains:

```text
backend/
frontend/
README.md
USER_GUIDE.md
TECHNICAL.md
FEATURES.md
```

Key files:

```text
backend/app/main.py
backend/app/config.py
backend/app/database.py
backend/app/api/excel_validation.py
backend/requirements.txt
backend/.env.example
frontend/package.json
frontend/src/services/api.ts
```

Default ports:

```text
Backend:  http://127.0.0.1:8000
Frontend: http://127.0.0.1:5173
Swagger:  http://127.0.0.1:8000/docs
Health:   http://127.0.0.1:8000/health
```

## Safety Rules

- Do not create database tables during setup.
- Do not run import commit, create, update, or delete actions unless the user explicitly asks.
- Prefer read-only checks: `/health`, `/schema/tables`, list endpoints with small limits, and report preview endpoints.
- Do not expose or print `backend/.env` secrets in final responses.
- If dependency installation or server startup requires network or process permissions, ask for approval using the available tool escalation mechanism.

## Setup Workflow

### 1. Inspect Existing State

From the repository root, check files:

```powershell
Get-ChildItem -Force
Get-Content backend/requirements.txt
Get-Content frontend/package.json
Get-Content backend/.env.example
```

Check whether env files exist:

```powershell
Test-Path backend/.env
Test-Path frontend/.env
```

If `backend/.env` is missing, copy the example:

```powershell
Copy-Item backend/.env.example backend/.env
```

Then ask the user to fill real SQL Server values if they are unknown.

Required backend database settings:

```env
DB_HOST=localhost
DB_PORT=1433
DB_NAME=MY_DATABASE
DB_USER=MY_USER
DB_PASSWORD=MY_PASSWORD
DB_DRIVER=ODBC Driver 18 for SQL Server
DB_ENCRYPT=false
DB_TRUST_SERVER_CERTIFICATE=true
```

For Windows Authentication, `DB_USER` and `DB_PASSWORD` can be empty.

### 2. Backend Install

Run from repository root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Then reopen PowerShell and activate again.

### 3. Frontend Install

Run from repository root in a second terminal:

```powershell
cd frontend
npm install
```

Optional frontend env:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

The app already defaults to that backend URL if `frontend/.env` is absent.

## Run Workflow

### Start Backend

Run:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

For background startup on Windows, use `Start-Process` with hidden window and log files:

```powershell
Start-Process -FilePath "backend\.venv\Scripts\python.exe" -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" -WorkingDirectory "backend" -RedirectStandardOutput "backend\uvicorn.out.log" -RedirectStandardError "backend\uvicorn.err.log" -WindowStyle Hidden
```

If using `Start-Process`, prefer absolute paths when relative paths fail.

### Start Frontend

Run:

```powershell
cd frontend
npm run dev
```

For background startup on Windows:

```powershell
Start-Process -FilePath "npm.cmd" -ArgumentList "run", "dev" -WorkingDirectory "frontend" -RedirectStandardOutput "frontend\vite.out.log" -RedirectStandardError "frontend\vite.err.log" -WindowStyle Hidden
```

## Restart Workflow

To restart both services, stop processes on ports `8000` and `5173`, then start again.

```powershell
$ports = @(8000, 5173)
foreach ($port in $ports) {
  $processIds = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue |
    Where-Object { $_.OwningProcess -gt 0 } |
    Select-Object -ExpandProperty OwningProcess -Unique
  foreach ($processId in $processIds) {
    Stop-Process -Id $processId -Force -ErrorAction SilentlyContinue
  }
}
```

Then run the backend and frontend start commands.

## Verification Workflow

### Backend Health

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 20
```

Expected:

```json
{
  "status": "ok",
  "database": "connected"
}
```

### Frontend Availability

```powershell
Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:5173" -TimeoutSec 20
```

Expected status: `200`.

### Safe Data Checks

Use small read-only requests:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/schema/tables" -TimeoutSec 30
Invoke-RestMethod -Uri "http://127.0.0.1:8000/centers?limit=1" -TimeoutSec 30
Invoke-RestMethod -Uri "http://127.0.0.1:8000/subscriptions?limit=1" -TimeoutSec 30
```

### Safe Feature Checks

Excel Validation is safe to open in the browser. It does not write to the database unless another import/commit workflow is used.

The backend validation endpoint is:

```text
POST /excel-validation/validate
```

Do not post real files automatically unless the user asks. If testing manually, use a small sample Excel file and keep write endpoints untouched.

### Build Checks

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

If `npm run build` fails with an `EPERM` error while resolving `C:\Users\DELL`, rerun it outside the sandbox or with the appropriate permission escalation.

## Troubleshooting

### Backend Cannot Connect to Database

Check:

- `backend/.env` exists.
- `DB_HOST`, `DB_NAME`, `DB_DRIVER`, and authentication values are correct.
- SQL Server is running.
- The ODBC driver name exactly matches an installed driver.
- The same server/database opens in SSMS.

For local ODBC Driver 18, use:

```env
DB_ENCRYPT=false
DB_TRUST_SERVER_CERTIFICATE=true
```

### Frontend Network Error

Check:

- Backend is running at `http://127.0.0.1:8000`.
- `/health` returns database connected.
- `frontend/.env` does not point to the wrong backend URL.
- Browser is using `http://127.0.0.1:5173`.

### Port Already in Use

Use the restart workflow to stop processes on ports `8000` and `5173`.

### Report Preview Is Slow

Large Delivered From values can generate many report pages. Verify backend directly:

```powershell
Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8000/reports/center-listing/pdf?delivered_from=GOREGAON&report_period=MAY%20JUNE%202026&subscription_end_date=2026-04-30&disposition=inline" -TimeoutSec 120
```

Expected response content type: `application/pdf`.

For OS Labels, test with the default overseas center list only after confirming `/health` is connected. OS Labels uses ST-12 labels and may generate hundreds of labels:

```text
Endpoint: /reports/os-labels/pdf
Sheet: A4 portrait
Layout: 12 labels per page, 2 columns x 6 rows
ST-12 slot: 100 mm x 44.15 mm
Printed box: 97 mm x 42 mm
```

OS Labels depends heavily on `dbo.Subscription_New` lookup speed. If it times out, confirm the database has an index similar to:

```sql
CREATE INDEX IX_Subscription_New_Center_SubExpDate
ON dbo.Subscription_New (Center, Sub_ExpDate);
```

Do not create this index unless the user explicitly asks or confirms it is acceptable.

### Generated Cache Files

Ignore generated files:

```text
frontend/node_modules/
frontend/dist/
*.tsbuildinfo
__pycache__/
*.pyc
```

## Final Response Pattern

When setup is complete, report:

- Backend URL.
- Frontend URL.
- Health check result.
- Whether frontend returned HTTP 200.
- Any failures and exact next action needed.

Avoid printing database passwords or full `.env` contents.
