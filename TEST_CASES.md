# Manual Test Cases

Run backend:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Run frontend:

```powershell
cd frontend
npm run dev
```

## Backend Health

1. Open `http://127.0.0.1:8000/health`.
2. Expected:

```json
{
  "status": "ok",
  "database": "connected"
}
```

## Swagger

1. Open `http://127.0.0.1:8000/docs`.
2. Confirm these groups/endpoints appear:
   - `GET /centers`
   - `GET /centers/{id}`
   - `GET /subscriptions`
   - `GET /subscriptions/{id}`

## Centers API

1. In Swagger, run `GET /centers` with `limit=20`.
2. Expected: `items.length` is 20 or fewer, `total` is shown, `skip=0`, `limit=20`.
3. Run `GET /centers` with `search=AGRA`.
4. Expected: returned center rows contain `AGRA` in `Center`.
5. Run `GET /centers/{id}` with `id=AGRA`.
6. Expected: one center row is returned.
7. Run `GET /centers/{id}` with a fake id.
8. Expected: `404 Center not found`.

Advanced centers filter example:

```json
[
  {
    "condition": "AND",
    "field": "center",
    "operator": "contains",
    "value": "AHMEDABAD"
  },
  {
    "condition": "OR",
    "field": "transport",
    "operator": "contains",
    "value": "BALAJI"
  }
]
```

Paste the JSON into the `filters` query parameter in Swagger.

## Subscriptions API

1. In Swagger, run `GET /subscriptions` with `limit=20`.
2. Expected: `items.length` is 20, `total` is around the full subscription count, `skip=0`, `limit=20`.
3. Run `GET /subscriptions` with `center=AGRA` and `limit=20`.
4. Expected: rows are filtered by `Center`.
5. Run `GET /subscriptions` with `subscriber_name` containing a known name fragment.
6. Expected: matching rows are returned from `FName`, `MName`, or `LName`.
7. Run `GET /subscriptions/{id}` with a real `Subscription_No`.
8. Expected: one subscription row is returned.
9. Run `GET /subscriptions/{id}` with a fake id.
10. Expected: `404 Subscription not found`.

Advanced subscriptions filter example:

```json
[
  {
    "condition": "AND",
    "field": "center",
    "operator": "contains",
    "value": "AGRA"
  },
  {
    "condition": "OR",
    "field": "language",
    "operator": "contains",
    "value": "HINDI"
  }
]
```

Paste the JSON into the `filters` query parameter in Swagger.

## Import Preview API

1. Open `http://127.0.0.1:8000/docs`.
2. Find `POST /imports/preview`.
3. Click Try it out.
4. Upload a `.xlsx` or `.xls` file.
5. Click Execute.
6. Expected: response includes:
   - `filename`
   - `columns`
   - `rows`
   - `total_rows`
   - `preview_rows`
7. Confirm only the first 50 rows are returned in `rows`.
8. Confirm no data is inserted into SQL Server.

Expected response shape:

```json
{
  "filename": "sample.xlsx",
  "columns": ["Column1", "Column2"],
  "rows": [
    {
      "Column1": "value",
      "Column2": 123
    }
  ],
  "total_rows": 100,
  "preview_rows": 50
}
```

Negative checks:

1. Upload a `.txt` or `.csv` file.
2. Expected: `400 Only .xlsx and .xls files are supported`.
3. Upload an empty Excel file.
4. Expected: readable error response, no database insert.

## Frontend Navigation

1. Open `http://127.0.0.1:5173`.
2. Click sidebar links:
   - Dashboard
   - Centers
   - Subscriptions
   - Import Excel
   - Review Errors
3. Expected: page title and content changes for each link.

## Frontend Centers Page

1. Open Centers.
2. Confirm default page size is 20.
3. Confirm up to 20 center rows are shown.
4. Add filter: `Center` `Contains` `AGRA`.
5. Click Search.
6. Expected: matching centers are shown and total changes.
7. Add second filter: `OR` `Transport` `Contains` `BALAJI`.
8. Click Search.
9. Expected: results include centers matching either condition.
10. Change page size to 50 and click Apply.
11. Expected: up to 50 rows are shown.
12. Change page size to 100 and click Apply.
13. Expected: up to 100 rows are shown.
14. Change page size to All records and click Apply.
15. Expected: all matching center rows are shown.
16. Set Skip to 20 and click Apply.
17. Expected: results start after the first 20 matching rows.

## Frontend Subscriptions Page

1. Open Subscriptions.
2. Confirm default page size is 20.
3. Confirm up to 20 subscription rows are shown.
4. Add filter: `Center` `Contains` `AGRA`.
5. Click Search.
6. Expected: filtered rows are shown.
7. Add second filter: `AND` `Language` `Contains` a known language value.
8. Click Search.
9. Expected: only rows matching both filters are shown.
10. Change the second filter to `OR`.
11. Click Search.
12. Expected: rows matching either filter are shown, and total may increase.
13. Change page size to 50 and click Apply.
14. Expected: up to 50 rows are shown.
15. Change page size to 100 and click Apply.
16. Expected: up to 100 rows are shown.
17. Change page size to All records and click Apply.
18. Expected: all matching rows are returned. This may take longer.
19. Set Skip to 100 and click Apply.
20. Expected: response starts after the first 100 matching rows.

## Regression Checks

1. `npm run build` in `frontend` should pass.
2. `python -m compileall app` in `backend` should pass.
3. `GET /health` should still return database connected.
