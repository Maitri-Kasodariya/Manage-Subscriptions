# Gujarati Language Spelling Change

This document explains how to change the language value from `GUJRATI` to `GUJARATI` across the database and application.

## Goal

Standardize language values so the application uses:

```text
GUJARATI
```

instead of:

```text
GUJRATI
```

Do not automatically rename overseas center names like `UK_ASHRAM_GUJRATI` unless those center names are also changed in `dbo.CenterMaster`.

## Database Change

Preview affected subscription rows first:

```sql
SELECT
    [Subscription_No],
    [Language]
FROM [dbo].[Subscription_New]
WHERE UPPER(LTRIM(RTRIM([Language]))) = 'GUJRATI'
ORDER BY [Subscription_No];
```

Update the language value:

```sql
UPDATE [dbo].[Subscription_New]
SET [Language] = 'GUJARATI'
WHERE UPPER(LTRIM(RTRIM([Language]))) = 'GUJRATI';
```

Verify after update:

```sql
SELECT
    [Language],
    COUNT(*) AS TotalRows
FROM [dbo].[Subscription_New]
WHERE UPPER(LTRIM(RTRIM([Language]))) IN ('GUJRATI', 'GUJARATI')
GROUP BY [Language]
ORDER BY [Language];
```

Expected result:

- `GUJRATI` count should be `0`.
- `GUJARATI` should contain the migrated rows.

## App Changes Required

### Excel Validation

Update backend allowed language values:

File:

```text
backend/app/api/excel_validation.py
```

Change:

```python
ALLOWED_LANGUAGES = ["HINDI", "GUJRATI", "MARATHI", "ENGLISH"]
```

to:

```python
ALLOWED_LANGUAGES = ["HINDI", "GUJARATI", "MARATHI", "ENGLISH"]
```

Update frontend rule labels and allowed values:

File:

```text
frontend/src/pages/ExcelValidation.tsx
```

Replace validation text and arrays using `GUJRATI` with `GUJARATI`.

### Reports

Update report language headers and count keys if reports should display `GUJARATI`.

File:

```text
backend/app/api/reports.py
```

Current report SQL already accepts both spellings in some places:

```sql
IN ('GUJRATI', 'GUJARATI')
```

After the database is migrated, keep this temporarily for backward compatibility or simplify later to:

```sql
= 'GUJARATI'
```

Also update display/count keys from `GUJRATI` to `GUJARATI`, for example:

```python
HAND_DELIVERY_LANGUAGES = ["HINDI", "ENGLISH", "GUJARATI", "MARATHI"]
```

Search the report file for:

```text
GUJRATI
```

and update only language labels/keys. Do not change center names unless required.

### Documentation

Update user-facing docs that list allowed languages:

```text
README.md
FEATURES.md
USER_GUIDE.md
```

Replace:

```text
HINDI, GUJRATI, MARATHI, ENGLISH
```

with:

```text
HINDI, GUJARATI, MARATHI, ENGLISH
```

Do not blindly replace center names in OS center lists:

```text
SINGAPORE_ASHRAM_GUJRATI
UK_ASHRAM_GUJRATI
```

Those are center names and should match `CenterMaster.Center`.

## Recommended Order

1. Update the database value from `GUJRATI` to `GUJARATI`.
2. Update Excel Validation backend allowed language list.
3. Update Excel Validation frontend labels/allowed values.
4. Update report display labels/keys.
5. Update documentation.
6. Restart backend and frontend.
7. Validate with a small Excel file using `GUJARATI`.
8. Generate one report that includes Gujarati subscriptions.

## Validation Commands

Backend:

```powershell
cd backend
python -m compileall app
```

Frontend:

```powershell
cd frontend
npx.cmd tsc -b --pretty false
```

## Final Search Check

After code/doc changes, search:

```powershell
rg -n -i "gujrati|gujarati" .
```

Expected:

- `GUJARATI` should appear in validation/report language values.
- `GUJRATI` should only remain where it is part of existing center names or temporary backward-compatible SQL.
