# Manage Subscriptions

Local-first subscription management app for an existing Microsoft SQL Server database.

The app has:

- FastAPI backend
- React + TypeScript + Material UI frontend
- SQLAlchemy + pyodbc connection to SQL Server
- Excel renewal import workflow
- Excel validation workflow with selectable rules
- Center and subscription CRUD/search
- PDF report generation

No Docker is required. The app uses the existing database and does not create new tables during normal setup.

## Project Structure

```text
.
|-- backend/
|   |-- app/
|   |   |-- api/
|   |   |-- core/
|   |   |-- db/
|   |   |-- models/
|   |   |-- schemas/
|   |   |-- services/
|   |   |-- tests/
|   |   |-- config.py
|   |   |-- database.py
|   |   `-- main.py
|   |-- .env.example
|   `-- requirements.txt
|-- frontend/
|   |-- src/
|   |   |-- components/
|   |   |-- layouts/
|   |   |-- pages/
|   |   |-- services/
|   |   `-- types/
|   `-- package.json
|-- .gitignore
|-- USER_GUIDE.md
`-- README.md
```

## Prerequisites

Install these before running the project:

- Python 3.10 or newer
- Node.js 18 or newer
- Microsoft SQL Server access
- Microsoft ODBC Driver for SQL Server
- VS Code, recommended

The backend uses `pyodbc`, so the SQL Server ODBC driver must be installed on the machine running the backend.

## Database

The app expects an existing SQL Server database with these tables:

- `dbo.CenterMaster`
- `dbo.Subscription_New`

The current code maps these as:

- Centers: `CenterMaster`
- Subscriptions: `Subscription_New`

## Backend Setup

Open PowerShell in the project root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` with your SQL Server details:

```env
APP_NAME="Manage Subscriptions API"
APP_ENV=local
API_HOST=127.0.0.1
API_PORT=8000

CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

DB_HOST=localhost
DB_PORT=1433
DB_NAME=MY_DATABASE
DB_USER=MY_USER
DB_PASSWORD=MY_PASSWORD
DB_DRIVER=ODBC Driver 18 for SQL Server

DB_ENCRYPT=false
DB_TRUST_SERVER_CERTIFICATE=true
```

For Windows Authentication, leave `DB_USER` and `DB_PASSWORD` empty:

```env
DB_USER=
DB_PASSWORD=
```

For a named SQL Server instance, put the instance in `DB_HOST`:

```env
DB_HOST=DESKTOP-NAME\SQLEXPRESS
DB_PORT=1433
```

Start the backend:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open:

```text
http://127.0.0.1:8000/docs
http://127.0.0.1:8000/health
```

Expected health response:

```json
{
  "status": "ok",
  "database": "connected"
}
```

## Frontend Setup

Open a second PowerShell terminal in the project root:

```powershell
cd frontend
npm install
npm run dev
```

Open:

```text
http://127.0.0.1:5173
```

The frontend API base URL defaults to:

```text
http://127.0.0.1:8000
```

If needed, create `frontend/.env`:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

## Common Commands

Backend compile check:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m compileall app
```

Frontend production build:

```powershell
cd frontend
npm run build
```

Frontend preview build:

```powershell
cd frontend
npm run preview
```

## Documentation

- `USER_GUIDE.md`: user-facing product guide.
- `FEATURES.md`: feature and behavior reference.
- `TECHNICAL.md`: developer architecture and maintenance guide.
- `COMMON_ISSUES.md`: troubleshooting guide.
- `GUJARATI_LANGUAGE_CHANGE.md`: database query and app changes for changing `GUJRATI` to `GUJARATI`.
- `skills/`: local Codex skills for running and maintaining the project.

## Main Features

Frontend pages:

- Dashboard
- Centers
- Subscriptions
- Subscription Import
- Renewal Import
- Excel Validation
- Excel Management
- Report Generation

Backend API groups:

- `GET /health`
- `GET /centers`
- `GET /centers/{id}`
- `POST /centers`
- `PUT /centers/{id}`
- `DELETE /centers/{id}`
- `GET /subscriptions`
- `GET /subscriptions/{id}`
- `POST /subscriptions`
- `PUT /subscriptions/{id}`
- `DELETE /subscriptions/{id}`
- `POST /imports/read`
- `POST /imports/commit`
- `GET /imports/subscriptions/{subscription_no}/exists`
- `POST /excel-management/new-renewal-segregation`
- `POST /excel-validation/validate`
- `GET /reports/center-listing/pdf`
- `GET /reports/center-labels/pdf`
- `GET /reports/hand-delivery/pdf`
- `GET /reports/courier-summary/pdf`
- `GET /reports/post/pdf`
- `GET /reports/os-summary/pdf`
- `GET /reports/os-labels/pdf`

## Renewal Import Flow

The Renewal Import page can:

1. Upload an Excel file.
2. Read rows from the file.
3. Match rows by `Subscription_No`.
4. Show existing database values beside incoming Excel values.
5. Let the user choose which incoming fields to keep.
6. Commit one renewal record at a time.

The commit endpoint updates existing subscriptions or creates new rows based on the submitted action.

## Subscription Import Flow

The Subscription Import page can:

1. Upload an Excel file.
2. Read rows from the file.
3. Auto-map Excel columns to subscription database fields.
4. Show a preview table.
5. Mark rows as `Needs Fix` only when `Subscription_No` is empty or duplicated inside the Excel file.
6. Commit valid rows as new subscriptions.

The scan step does not write to the database. Database inserts happen only when the user clicks `Commit Valid Rows`.

## Excel Management

The Excel Management page can:

1. Upload one or more Excel files.
2. Split rows by `Subscription_Type` into New and Renewal groups.
3. Preview each group in the app.
4. Download separate New and Renewal Excel files using the project templates.

This workflow is read-only. It does not write to the database.

New Excel output converts text values to uppercase before preview/download.

## Excel Validation

The Excel Validation page can:

1. Upload an `.xls` or `.xlsx` file.
2. Select a type: New or Renew.
3. Show validation rules at the top with checkboxes.
4. Run only the checked rules.
5. Show row errors in a sticky right-side Error column.
6. Let the user mark rows as resolved.

Current rules include:

- Mandatory fields for New and Renew files.
- Center exists in `CenterMaster`.
- Renew `subscription_no` exists in `Subscription_New`.
- Subscription type matches the selected flow.
- Language is one of `HINDI`, `GUJARATI`, `MARATHI`, `ENGLISH`.
- Subscription year count follows the India/out-of-India rule.

## Report Generation

The Report Generation page creates PDF reports from existing data.

Available report types:

- Center Listing Report
- Center Labels
- Hand Delivery
- Courier Summary
- Post
- OS Summary
- OS Labels

Common inputs:

- Delivered From
- Subscription End Date
- Report Period, for summary/listing reports
- Label Text, for center labels
- Center List, for overseas reports
- Transport filters, for courier summary

PDF preview opens inside the app. Download creates a PDF file from the same backend endpoint.

OS report notes:

- OS Summary and OS Labels use an exact center list filter.
- Delivered From is optional for OS Summary and OS Labels. If blank, each center's database value is used where needed.
- OS Labels use ST-12 layout: A4 portrait, 12 labels per page, 2 columns x 6 rows.
- Each ST-12 slot is `100 mm x 44.15 mm`; the printed label box is slightly smaller at `97 mm x 42 mm` to avoid printer overflow.
- OS Labels can be heavy. Keep an index on `dbo.Subscription_New (Center, Sub_ExpDate)` for acceptable report generation time.

## VS Code Tips

Use two integrated terminals:

Terminal 1:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2:

```powershell
cd frontend
npm run dev
```

Recommended VS Code extensions:

- Python
- Pylance
- ESLint
- Prettier
- SQL Server, optional

## Troubleshooting

For a fuller issue-by-issue guide, see `COMMON_ISSUES.md`.

Backend cannot connect to SQL Server:

- Check `backend/.env`.
- Confirm SQL Server is running.
- Confirm the ODBC driver name exactly matches an installed driver.
- Try opening the same server/database in SSMS.
- If using ODBC Driver 18 locally, keep:

```env
DB_ENCRYPT=false
DB_TRUST_SERVER_CERTIFICATE=true
```

Frontend shows network error:

- Confirm backend is running at `http://127.0.0.1:8000`.
- Open `http://127.0.0.1:8000/health`.
- Check `frontend/.env` if you changed `VITE_API_BASE_URL`.

Report preview is blank or slow:

- Check that backend is running.
- Test the report endpoint from Swagger at `http://127.0.0.1:8000/docs`.
- Large Delivered From values can generate large PDFs and may take a few seconds.
- For OS Labels, confirm `dbo.Subscription_New` has an index on `(Center, Sub_ExpDate)`.

PowerShell blocks virtualenv activation:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Then reopen PowerShell and activate again:

```powershell
.\.venv\Scripts\Activate.ps1
```

## Notes

- Do not commit `backend/.env` or `frontend/.env`.
- Do not commit generated folders like `frontend/dist`, `frontend/node_modules`, or Python cache folders.
- `*.tsbuildinfo` files are TypeScript build cache and are ignored.
