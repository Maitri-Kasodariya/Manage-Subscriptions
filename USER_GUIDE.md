# Manage Subscriptions User Guide

This guide explains how to use the Manage Subscriptions application from the browser.

For setup and developer details, see:

- `README.md`
- `FEATURES.md`
- `TECHNICAL.md`
- `COMMON_ISSUES.md`

## What This Product Does

Manage Subscriptions is a local web application for working with an existing SQL Server subscription database.

It helps users:

- View, search, filter, create, edit, and delete centers.
- View, search, filter, create, edit, and delete subscriptions.
- Import new subscription Excel files.
- Compare and commit renewal Excel rows.
- Validate Excel files before import.
- Split mixed Excel files into New and Renewal Excel outputs.
- Generate printable PDF reports.

The app uses these existing database tables:

- `dbo.CenterMaster`
- `dbo.Subscription_New`

## Opening The App

Start the backend and frontend, then open:

```text
http://127.0.0.1:5173
```

The left sidebar contains the main sections:

- Dashboard
- Centers
- Subscriptions
- Subscription Import
- Renewal Import
- Excel Validation
- Excel Management
- Report Generation

## Dashboard

The Dashboard is the starting page. Use the sidebar to open a working screen.

## Centers

Use Centers to work with `CenterMaster` records.

Common tasks:

- Search for a center.
- Filter center rows.
- Choose visible columns.
- Open a center record for editing.
- Create a new center.
- Delete a center.

Important notes:

- `Center` is the center key.
- A center with subscription records may not be safe to delete.
- Center names are used by reports and validation, so spelling matters.

## Subscriptions

Use Subscriptions to work with `Subscription_New` records.

Common tasks:

- Search by subscription number.
- Search by subscriber name.
- Search by center.
- Filter subscription rows.
- Choose visible columns.
- Open a subscription for editing.
- Create or delete a subscription.

Important notes:

- `Subscription_No` is the subscription key.
- Fuzzy filters find close text matches, but they can be slower than exact or contains filters.

## Create Or Edit Records

The create/edit page is shared for centers and subscriptions.

Use it to:

- Add a new center.
- Add a new subscription.
- Edit an existing center.
- Edit an existing subscription.

Save writes to the database. Delete also writes to the database.

## Subscription Import

Use Subscription Import when you want to create new subscription records from an Excel file.

Flow:

1. Click `Choose Excel`.
2. Select an `.xls` or `.xlsx` file.
3. Click `Scan File`.
4. Review detected rows and mapping.
5. Fix any rows marked `Needs Fix`.
6. Click `Commit Valid Rows` when ready.

Current scan checks:

- `Subscription_No` is present.
- `Subscription_No` is not duplicated inside the uploaded file.

Important notes:

- Scanning does not write to the database.
- Database insert happens only after `Commit Valid Rows`.
- Commit results show per-row success or failure.

## Renewal Import

Use Renewal Import when you want to update existing subscription rows from a renewal Excel file.

Flow:

1. Click `Choose Excel File`.
2. Select an `.xls` or `.xlsx` file.
3. Click `Import For Renewal`.
4. Review one row at a time.
5. Compare existing database values with incoming Excel values.
6. Select the fields you want to update.
7. Click `Commit This Renewal`.

Important notes:

- Renewal lookup is based on `Subscription_No`.
- Uploading and previewing does not write to the database.
- Only selected fields are committed.
- After a successful commit, the page moves to the next row.

## Excel Validation

Use Excel Validation to check a New or Renew Excel file before import or processing.

Flow:

1. Click `Choose Excel`.
2. Select file type: `New` or `Renew`.
3. Review the validation rules shown at the top.
4. Uncheck any rule you do not want to run.
5. Click `Validate`.
6. Review row errors in the sticky right-side Error column.
7. Mark errors as resolved as you fix or review them.

The Excel grid scrolls both horizontally and vertically. The Error column stays fixed on the right.

### New Validation Rules

New file rules include:

- Mandatory fields are present.
- `Center` exists in `CenterMaster.Center`.
- `Subscription_Type` is `NEW`.
- `Language` is one of `HINDI`, `GUJARATI`, `MARATHI`, `ENGLISH`.
- `Subscription_No_of_year` follows the country rule.

Mandatory New fields:

```text
Receipt_No
Subscription_Type
Subscription_no
Language
Title
FNAME
LNAME
Address
Center
City
State
Country
Pin
Booked_At_Center
PhoneNo or MobileNo
```

### Renew Validation Rules

Renew file rules include:

- Mandatory fields are present.
- `subscription_no` exists in `Subscription_New.Subscription_No`.
- `center` exists in `CenterMaster.Center`.
- `Subscription_Type` is `RENEWAL`.
- `language` is one of `HINDI`, `GUJARATI`, `MARATHI`, `ENGLISH`.
- `NoOf` follows the country rule.

Mandatory Renew fields:

```text
ReceiptNo
Subscription_Type
subscription_no
language
Title
fname
lname
address
center
City
State
Country
pin
BOOKED AT CENTER
SadhakPhoneNo or SadhakMobileno
```

### Country And Year Rule

For India:

```text
1, 2, or 3 years are allowed
```

For outside India:

```text
Only 1 year is allowed
```

The year value must be numeric. Text like `1 Year` or `2 Years` is rejected.

### Receipt Rule

Receipt number must not be empty.

If a receipt number is genuinely empty, enter:

```text
0
```

The error message also tells the user to add `0` if empty.

### Performance Notes

The Renew subscription-number-exists rule is optimized:

- The backend collects unique `subscription_no` values from the Excel file.
- It queries the database only for those values.
- It checks rows against an in-memory set.

## Excel Management

Use Excel Management to split mixed Excel files into separate New and Renewal Excel outputs.

Flow:

1. Click `Add Excel Files`.
2. Select one or more Excel files.
3. Click `Transform`.
4. Review the New and Renewal previews.
5. Download `New Excel` or `Renewal Excel`.

Important behavior:

- This workflow is read-only.
- It does not write to the database.
- New Excel output converts text values to uppercase.
- Renewal Excel output keeps its generated values unchanged.

## Report Generation

Use Report Generation to preview and download PDFs.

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
- Report Period
- Label Text
- Transport filters
- Center List

Preview shows the PDF inside the app. Download creates a PDF file from the same backend data.

### OS Summary And OS Labels

OS reports use a center list.

Notes:

- Delivered From is optional.
- Center List should use exact center names.
- OS Labels use ST-12 layout on A4 portrait.
- Large center lists can take longer.

## Data Safety

Read-only actions:

- Viewing centers and subscriptions.
- Excel validation.
- Excel management transform/download.
- Report preview/download.
- Excel upload/read.

Write actions:

- Creating, updating, or deleting centers.
- Creating, updating, or deleting subscriptions.
- Committing Subscription Import rows.
- Committing Renewal Import rows.

## Troubleshooting

If the frontend cannot reach the backend:

```text
Open http://127.0.0.1:8000/health
```

If Excel upload fails:

- Close the file in Excel.
- Confirm it is `.xls` or `.xlsx`.
- Try saving as `.xlsx`.

If validation says a center is invalid:

- Check spelling against `CenterMaster.Center`.
- Watch for extra spaces.

If report preview is blank:

- Confirm required filters are filled.
- Try download.
- Check the backend logs.

For more troubleshooting, see `COMMON_ISSUES.md`.
