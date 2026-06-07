# Manage Subscriptions

Local-first setup for a FastAPI + React app connected to an existing Microsoft SQL Server database.

## Folder Structure

```text
.
├── backend
│   ├── app
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── db.py
│   │   └── main.py
│   ├── .env.example
│   └── requirements.txt
├── frontend
│   ├── src
│   │   ├── api.ts
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   ├── tsconfig.node.json
│   └── vite.config.ts
└── .vscode
    ├── extensions.json
    └── settings.json
```

## Prerequisites

- Python 3.9 or newer
- Node.js 18 or newer
- SQL Server access to the existing database
- Microsoft ODBC Driver for SQL Server installed

## Backend Installation

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` and set your SQL Server values:

```text
MSSQL_DRIVER="ODBC Driver 17 for SQL Server"
MSSQL_SERVER=localhost
MSSQL_PORT=1433
MSSQL_DATABASE=YourDatabaseName
MSSQL_USERNAME=YourSqlUsername
MSSQL_PASSWORD=YourSqlPassword
MSSQL_TRUSTED_CONNECTION=false
MSSQL_TRUST_SERVER_CERTIFICATE=true
```

For a named SQL Server instance, use the SSMS server name directly:

```text
MSSQL_SERVER=DESKTOP-ABC123\SQLEXPRESS
MSSQL_PORT=1433
```

The backend will use the named instance and will not append `,1433`.

For Windows Authentication, use:

```text
MSSQL_TRUSTED_CONNECTION=true
```

Then start the backend:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open:

```text
http://127.0.0.1:8000/docs
http://127.0.0.1:8000/health
http://127.0.0.1:8000/schema/tables
```

## Frontend Installation

Open a second terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open:

```text
http://127.0.0.1:5173
```

## VS Code Setup

Recommended extensions are listed in `.vscode/extensions.json`.

Use two terminals:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```powershell
cd frontend
npm run dev
```

## Database Notes

This setup reads from the existing SQL Server database. It does not create tables.

Known existing tables:

- `dbo.CenterMaster`
- `dbo.Subscription_New`

Known relationship:

- `Subscription_New.Center` logically relates to `CenterMaster.Center`
- No SQL Server foreign key is currently enforced
- Some subscriptions currently have center values missing from `CenterMaster`
