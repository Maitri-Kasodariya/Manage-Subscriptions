# Common Issues, Reasons, and Fixes

This document lists common problems in the Manage Subscriptions project and the usual fix path.

## Backend Is Not Working

Symptoms:

- Frontend shows `Network Error`.
- `http://127.0.0.1:8000/health` does not open.
- Requests time out.

Likely reasons:

- FastAPI is not running.
- Port `8000` is occupied by a stale process.
- SQL Server connection is stuck after laptop sleep/hibernate.
- `.env` database settings are wrong.

Fix:

```powershell
Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue |
  Where-Object { $_.State -eq 'Listen' } |
  Select-Object -ExpandProperty OwningProcess -Unique |
  ForEach-Object { Stop-Process -Id $_ -Force }

cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Then open:

```text
http://127.0.0.1:8000/health
```

Expected:

```json
{"status":"ok","database":"connected"}
```

## Frontend Is Not Working

Symptoms:

- `http://127.0.0.1:5173` does not open.
- Browser shows old UI after code changes.

Likely reasons:

- Vite is not running.
- Port `5173` is occupied by a stale process.
- Browser cached an old page.

Fix:

```powershell
Get-NetTCPConnection -LocalPort 5173 -ErrorAction SilentlyContinue |
  Where-Object { $_.State -eq 'Listen' } |
  Select-Object -ExpandProperty OwningProcess -Unique |
  ForEach-Object { Stop-Process -Id $_ -Force }

cd frontend
npm run dev
```

Then open:

```text
http://127.0.0.1:5173
```

## Backend Health Times Out

Symptoms:

- `/health` hangs.
- Backend logs show ODBC timeout or login delay.

Likely reasons:

- SQL Server is paused, stopped, or overloaded.
- Laptop slept/hibernated and old DB connections became stale.
- Wrong ODBC driver or connection settings.

Fix:

- Confirm SQL Server opens in SSMS.
- Restart the backend.
- Check `backend/.env`.
- For local development with ODBC Driver 18, usually keep:

```env
DB_ENCRYPT=false
DB_TRUST_SERVER_CERTIFICATE=true
```

## Port Already In Use

Symptoms:

- Backend or frontend cannot start.
- Error mentions port `8000` or `5173`.

Fix:

```powershell
Get-NetTCPConnection -LocalPort 8000,5173 -ErrorAction SilentlyContinue |
  Where-Object { $_.State -eq 'Listen' } |
  Select-Object LocalPort,OwningProcess
```

Stop the process:

```powershell
Stop-Process -Id <PID> -Force
```

## Subscription Import Shows Needs Fix

Symptoms:

- A row is marked `Needs Fix` on the Subscription Import page.

Current scan rules:

- `Subscription_No` is empty.
- `Subscription_No` is duplicated inside the uploaded Excel file.

Fix:

- Fill `Subscription_No` in Excel.
- Remove or correct duplicate subscription numbers.
- Scan the file again.

Note:

- Other missing fields are not blocked during scan.
- If the backend/database rejects a row during commit, the error appears in Commit Results.

## Subscription Import Commit Fails

Symptoms:

- Scan succeeds, but commit result shows failed rows.

Likely reasons:

- `Subscription_No` already exists in `dbo.Subscription_New`.
- Required database values are missing.
- Data type/date format is not accepted by SQL Server.
- Excel column was not mapped to the expected database field.

Fix:

- Read the row error in Commit Results.
- Correct Excel data or mapping logic.
- Scan again.
- Commit again.

No rows are inserted for failed rows. Successful rows remain committed if at least one row succeeds.

## Renewal Import Cannot Find Existing Record

Symptoms:

- Renewal Import says the subscription was not found.

Likely reasons:

- `Subscription_No` is blank or mapped incorrectly.
- The subscription number does not exist in `dbo.Subscription_New`.
- Excel column name was not auto-mapped.

Fix:

- Confirm the Excel subscription number.
- Search the Subscriptions page by `Subscription_No`.
- Adjust Excel column names or mapping code if needed.

## Report Preview Is Blank

Symptoms:

- Preview area shows nothing.
- Download may also fail.

Likely reasons:

- Backend endpoint returned an error instead of PDF.
- Required report fields are missing.
- SQL query took too long.
- No matching rows were found.

Fix:

- Open browser developer tools or call the report URL directly.
- Check `http://127.0.0.1:8000/docs`.
- Confirm the response content type is `application/pdf`.
- Check backend logs in `backend/backend.err.log`.

## OS Labels Takes Too Long

Symptoms:

- OS Labels preview/download takes many seconds or times out.

Likely reasons:

- Many labels are being generated.
- SQL Server is slow reading `dbo.Subscription_New`.
- Missing index on subscription center/date columns.

Fix:

- Confirm this index exists:

```sql
CREATE INDEX IX_Subscription_New_Center_SubExpDate
ON dbo.Subscription_New (Center, Sub_ExpDate);
```

- Use a smaller center list to test.
- Restart backend if an old report request timed out.

Current OS Labels layout:

- ST-12 sheet.
- A4 portrait.
- 12 labels per page.
- 2 columns x 6 rows.
- Physical slot: `100 mm x 44.15 mm`.
- Printed box: `97 mm x 42 mm`.

## Center or Subscription List Is Slow

Symptoms:

- Centers or Subscriptions page keeps loading.
- API call times out.

Likely reasons:

- SQL Server query plan is slow.
- Table is locked or overloaded.
- Too many rows/columns are requested.
- Fuzzy filters require more processing.

Fix:

- Try a small limit first:

```text
http://127.0.0.1:8000/centers?limit=1
http://127.0.0.1:8000/subscriptions?limit=1
```

- Remove filters and retry.
- Restart backend after a timeout.
- Add or verify indexes for frequently filtered columns.

## Excel File Cannot Be Read

Symptoms:

- Upload fails with an Excel read error.

Likely reasons:

- File is not `.xls` or `.xlsx`.
- File is open/locked in Excel.
- Workbook has an unsupported format.
- Required Python Excel reader package is missing.

Fix:

- Close the Excel file.
- Save as `.xlsx` and upload again.
- Check backend dependencies:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Excel Validation Shows Many Errors

Symptoms:

- Many rows are highlighted.
- Error column lists missing mandatory fields.
- Center or subscription-number rules fail.

Likely reasons:

- Wrong validation type was selected, for example Renew selected for a New file.
- Excel headers do not match expected New/Renew column names.
- Required cells are blank.
- Center names do not match `CenterMaster.Center`.
- Renew `subscription_no` values do not exist in `Subscription_New`.

Fix:

- Confirm the selected type: `New` or `Renew`.
- Check the rules list at the top and uncheck rules that should not apply for this file.
- Fill mandatory fields.
- For empty receipt numbers, enter `0`.
- Correct center spelling to match `CenterMaster.Center`.
- For Renew files, confirm the subscription number exists in the Subscriptions page.

## Excel Validation Is Slow

Symptoms:

- Validation takes longer than expected.
- Request times out for a large file.

Likely reasons:

- Database-backed rules are enabled for a large Excel file.
- SQL Server is slow or locked.
- Center/subscription lookups are running against a large table.

Fix:

- Uncheck database-backed rules temporarily to isolate the slow rule.
- Keep only necessary rules checked.
- Restart backend if a previous request timed out.
- Confirm SQL Server is responsive.

Implementation notes:

- Center validation loads centers once, not per row.
- Renew subscription existence checks unique subscription numbers in batches, not one query per row.

## Excel Management New Output Is Not Uppercase

Symptoms:

- Downloaded New Excel contains lowercase text.

Likely reasons:

- Backend was not restarted after code changes.
- Browser is using an old response from a previous transform.

Fix:

- Restart the backend.
- Re-run `Transform`.
- Download the New Excel again.

Note:

- Only New Excel output is uppercased by Excel Management.
- Renewal Excel output is not uppercased by this workflow.

## Build Fails

Backend check:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m compileall app
```

Frontend check:

```powershell
cd frontend
npm run build
```

Common fixes:

- Fix Python syntax/import errors shown by compileall.
- Fix TypeScript errors shown by `npm run build`.
- Ignore generated `frontend/dist` and `*.tsbuildinfo` files.

## After Laptop Hibernate

Symptoms:

- App worked before sleep, then backend hangs after wake.

Likely reason:

- Old SQL Server/ODBC connections became stale.

Fix:

Stop both services before long breaks when possible:

```powershell
Get-NetTCPConnection -LocalPort 8000,5173 -ErrorAction SilentlyContinue |
  Where-Object { $_.State -eq 'Listen' } |
  Select-Object -ExpandProperty OwningProcess -Unique |
  ForEach-Object { Stop-Process -Id $_ -Force }
```

Start fresh when working again.
