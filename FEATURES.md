# Features and Functions

This document describes what the Manage Subscriptions project does from a user and functional perspective.

For setup instructions, see `README.md`.
For user-facing product instructions, see `USER_GUIDE.md`.
For developer architecture, see `TECHNICAL.md`.

## Purpose

Manage Subscriptions is a local web application for working with an existing Microsoft SQL Server subscription database.

It helps users:

- View center records.
- View subscription records.
- Search and filter existing data.
- Create, update, and delete center/subscription records.
- Import renewal Excel files.
- Import new subscription Excel files.
- Validate Excel files before import.
- Split mixed Excel files into New and Renewal outputs.
- Compare incoming renewal data with existing database data.
- Generate printable PDF reports.

## Main Screens

### Dashboard

The Dashboard is the default landing screen.

It acts as the main starting point after opening the frontend app.

### Centers

The Centers page shows records from the existing `CenterMaster` table.

Main functions:

- View center records.
- Search centers.
- Apply filters.
- Use pagination.
- Select which columns should be displayed.
- Create a new center record.
- Open an existing center record for editing.
- Delete a center record.

Typical use cases:

- Find a center by name.
- Check delivered from / delivered at / transport values.
- Correct center contact or delivery details.
- Add a new center.

### Subscriptions

The Subscriptions page shows records from the existing `Subscription_New` table.

Main functions:

- View subscription records.
- Search subscriptions.
- Filter by available subscription fields.
- Use pagination.
- Select which columns should be displayed.
- Create a new subscription record.
- Open an existing subscription record for editing.
- Delete a subscription record.

Typical use cases:

- Search by subscription number.
- Search by subscriber name.
- Search by center.
- Check language, expiry date, transport, or contact details.
- Update an existing subscription.

### Create / Edit Record

The Create/Edit Record screen is used for both centers and subscriptions.

Main functions:

- Create a new center.
- Create a new subscription.
- Edit an existing center.
- Edit an existing subscription.
- Delete an existing record.
- Show readable error messages if save/delete fails.

For subscription updates, `Subscription_No` is the key identifier.

### Renewal Import

The Renewal Import page supports Excel-based renewal processing.

Main functions:

- Upload an Excel file.
- Read Excel rows.
- Auto-map common Excel column names to subscription fields.
- Allow mapping changes where needed.
- Show one record at a time.
- Look up the existing database subscription using `Subscription_No`.
- Show existing database values and incoming Excel values side by side.
- Let the user choose which incoming fields should be applied.
- Commit each renewal record individually.
- Move to the next record after a successful commit.
- Mark committed page numbers visually.

Typical use cases:

- Process a renewal Excel sheet.
- Compare old and new subscriber details before updating.
- Update only selected fields from the incoming file.
- Avoid blindly overwriting database data.

Important behavior:

- Excel upload by itself does not write to the database.
- Database changes happen only when the user commits a row.
- Renewal updates are based on `Subscription_No`.

### Subscription Import

The Subscription Import page supports Excel-based creation of new subscription rows.

Main functions:

- Upload an Excel file.
- Read Excel rows.
- Auto-map common Excel column names to subscription database fields.
- Show a preview table.
- Mark rows as `Needs Fix` only when `Subscription_No` is empty or duplicated inside the same Excel file.
- Commit valid rows as new subscriptions.
- Show per-row success/failure results after commit.

Typical use cases:

- Import a new subscription Excel sheet.
- Quickly scan whether subscription numbers are present and unique.
- Insert valid rows without using the renewal comparison screen.

Important behavior:

- Excel upload and scan do not write to the database.
- Database inserts happen only when `Commit Valid Rows` is clicked.
- Other missing fields are not blocked during scan; if the database/backend rejects a row, the error appears in commit results.

### Excel Validation

The Excel Validation page checks New or Renew Excel files before import or processing.

Main functions:

- Upload an Excel file.
- Select validation type: New or Renew.
- Review all available validation rules at the top.
- Enable or disable rules with checkboxes.
- Validate all rows without writing to the database.
- Show row errors in a sticky right-side Error column.
- Highlight records with errors.
- Mark a row error as resolved or reopen it.

New validation rules:

- Mandatory fields are filled.
- `Center` exists in `CenterMaster.Center`.
- `Subscription_Type` is `NEW`.
- `Language` is one of `HINDI`, `GUJARATI`, `MARATHI`, `ENGLISH`.
- `Subscription_No_of_year` is numeric and valid for the row country.

Renew validation rules:

- Mandatory fields are filled.
- `subscription_no` exists in `Subscription_New.Subscription_No`.
- `center` exists in `CenterMaster.Center`.
- `Subscription_Type` is `RENEWAL`.
- `language` is one of `HINDI`, `GUJARATI`, `MARATHI`, `ENGLISH`.
- `NoOf` is numeric and valid for the row country.

Country/year rule:

- India allows `1`, `2`, or `3`.
- Outside India allows only `1`.

Important behavior:

- Validation does not write to the database.
- Unchecked rules are not run.
- If the center rule is unchecked, the backend skips the center lookup.
- Renew subscription existence is checked in batches, not row by row.

### Excel Management

The Excel Management page splits mixed Excel files into New and Renewal output files.

Main functions:

- Upload one or more Excel files.
- Detect subscription type.
- Split rows into New and Renewal groups.
- Preview each generated output.
- Download New and Renewal Excel files separately.

Important behavior:

- This workflow is read-only.
- It does not write to the database.
- New Excel output converts text values to uppercase.
  Renewal Excel output is not uppercased by this workflow.

### Report Generation

The Report Generation page creates printable PDF reports from existing center and subscription data.

Main functions:

- Choose report type.
- Enter report filters.
- Preview PDF inside the app.
- Download PDF.

Common report inputs:

- Delivered From
- Subscription End Date
- Report Period
- Label Text, for labels
- Transport filters, for courier summary
- Center List, for overseas summary/labels

Available report types:

- Center Listing Report
- Center Labels
- Hand Delivery
- Courier Summary
- Post
- OS Summary
- OS Labels

## Report Types

### Center Listing Report

Creates a center-wise subscriber list.

Inputs:

- Delivered From
- Report Period
- Subscription End Date

Main output:

- One or more pages per center.
- Center name.
- Delivered From / Delivered At / Transport.
- Subscriber rows.
- Subscription number.
- Language.
- Subscriber name.
- End date.
- Contact numbers.
- Signature column.
- Counts by `AbbL`.

Rules:

- Centers are filtered by exact Delivered From.
- Subscriptions are matched by center name.
- Subscriptions must have expiry date greater than or equal to the selected Subscription End Date.
- Centers with zero eligible subscriptions are skipped.
- Rows are sorted by subscription number.

Special end date display:

- If expiry date equals the selected date: `LAST COPY`.
- If expiry date is 2 months later: `1 COPY REMAIN`.
- If expiry date is 4 months later: `2 COPY REMAIN`.
- Otherwise, the actual end date is shown.

### Center Labels

Creates ST18-style address labels.

Inputs:

- Delivered From
- Subscription End Date
- Label Text

Main output:

- A4 label sheet.
- 18 labels per page.
- Center name.
- Subscription number.
- Language.
- Subscriber name.
- Address.
- City and pincode.
- State and country.
- Subscription end date.
- Phone/mobile numbers.
- `AbbL` watermark.

Rules:

- Centers are filtered by Delivered From.
- Subscriptions are filtered by matching center and valid expiry date.
- Label text is shown on each label.

### Hand Delivery

Creates a summary report for hand delivery centers.

Inputs:

- Delivered From
- Report Period
- Subscription End Date

Main output:

- Center rows.
- Language-wise counts.
- Total valid subscriptions.
- Delivered To.
- Delivered From.
- Hand delivery transport information.

Rules:

- Centers are filtered by Delivered From.
- Transport must be `HAND DELIVERY`.
- Subscriptions must be valid as of the selected Subscription End Date.

### Courier Summary

Creates a courier/transport summary report.

Inputs:

- Delivered From
- Report Period
- Subscription End Date
- Top Right Text
- Transport filters

Main output:

- Center rows.
- Delivered To.
- Box No.
- Receipt Book.
- Language-wise counts.
- Total valid subscriptions.
- Sent By Post / Hand Delivery.
- Signature.
- Delivered From.

Transport filters:

- Equals
- Not equal
- AND / OR combinations
- Comma-separated values are supported.

Typical use case:

- Generate a courier vendor-wise dispatch summary.

### Post

Creates a post summary report.

Inputs:

- Delivered From
- Report Period
- Subscription End Date

Main output:

- Center rows.
- Language-wise counts.
- Total valid subscriptions.
- Sent by `POST`.
- Delivered To as `BY POST`.
- Delivered From.

Rules:

- Transport is filtered as `POST`.
- Subscriptions must be valid as of the selected Subscription End Date.

### OS Summary

Creates an overseas center summary report.

Inputs:

- Delivered From, optional
- Report Period
- Subscription End Date
- Center List

Default center list:

```text
AUSTRALIA, AUSTRIA, CANADA, GERMANY, GERMANY_ASHRAM_ENGLISH, ITALY, MALAYSIA, NEPAL, NEPAL_KATHMANDU, NEW ZEALAND, SINGAPORE_ASHRAM_ENGLISH, SINGAPORE_ASHRAM_GUJRATI, SINGAPORE_ASHRAM_HINDI, SOUTH AFRICA, SWITZERLAND, U. A. E., U. S. A., UK_ASHRAM_ENGLISH, UK, UK_ASHRAM_GUJRATI, UK_ASHRAM_HINDI
```

Main output:

- Center rows.
- Language-wise counts.
- Total valid subscriptions.
- Sent by / transport value from the center database.
- Delivered To from the center database.
- Delivered From from the center database.

Rules:

- Centers are filtered by exact center names from the Center List.
- Delivered From is optional. If left blank, the backend uses the center list only.
- Subscriptions must be valid as of the selected Subscription End Date.

### OS Labels

Creates overseas subscriber address labels.

Inputs:

- Delivered From, optional
- Subscription End Date
- Center List
- Label Text, default `MJ26`

Main output:

- A4 portrait label sheet.
- ST-12 format.
- 12 labels per page.
- 2 columns x 6 rows.
- Physical label slot: `100 mm x 44.15 mm`.
- Printed label box: `97 mm x 42 mm`, centered in the slot to avoid overflow.
- Center name.
- Subscription number.
- Label text.
- Language.
- Subscriber name.
- Address.
- City and pincode.
- State and country.
- Subscription end date.
- Phone/mobile numbers.
- `AbbL` watermark.

Rules:

- Centers are filtered by exact center names from the Center List.
- Delivered From is optional.
- Subscriptions must be valid as of the selected Subscription End Date.
- The report is read-only and does not modify database data.

## Backend Functions

### Health

Endpoint:

```text
GET /health
```

Function:

- Confirms the backend is running.
- Confirms the database connection works.

Expected response:

```json
{
  "status": "ok",
  "database": "connected"
}
```

### Centers API

Main functions:

- List centers.
- Get one center.
- Create center.
- Update center.
- Delete center.

Endpoints:

```text
GET /centers
GET /centers/{id}
POST /centers
PUT /centers/{id}
DELETE /centers/{id}
```

### Subscriptions API

Main functions:

- List subscriptions.
- Get one subscription.
- Create subscription.
- Update subscription.
- Delete subscription.

Endpoints:

```text
GET /subscriptions
GET /subscriptions/{id}
POST /subscriptions
PUT /subscriptions/{id}
DELETE /subscriptions/{id}
```

### Import API

Main functions:

- Read uploaded Excel data.
- Check whether a subscription exists.
- Commit new/renewal rows.

Endpoints:

```text
POST /imports/read
GET /imports/subscriptions/{subscription_no}/exists
POST /imports/commit
```

### Excel Validation API

Main functions:

- Validate uploaded New or Renew Excel files.
- Run only selected validation rules.
- Return structured rule errors per row.

Endpoint:

```text
POST /excel-validation/validate
```

### Excel Management API

Main functions:

- Split uploaded Excel rows into New and Renewal groups.
- Generate downloadable Excel payloads.

Endpoint:

```text
POST /excel-management/new-renewal-segregation
```

### Reports API

Main functions:

- Generate PDF reports.
- Return PDF for preview or download.

Endpoints:

```text
GET /reports/center-listing/pdf
GET /reports/center-labels/pdf
GET /reports/hand-delivery/pdf
GET /reports/courier-summary/pdf
GET /reports/post/pdf
GET /reports/os-summary/pdf
GET /reports/os-labels/pdf
```

## Data Safety

Read-only actions:

- Viewing centers.
- Viewing subscriptions.
- Report preview/download.
- Excel upload/read.
- Existing subscription lookup.

Write actions:

- Creating a center.
- Updating a center.
- Deleting a center.
- Creating a subscription.
- Updating a subscription.
- Deleting a subscription.
- Committing import rows.

Excel import does not write to the database until commit is clicked.

## Current Limitations

- The project uses existing SQL Server tables and does not manage migrations.
- There is no login/user permission system yet.
- Center-to-subscription relationship is logical, not enforced by a database foreign key.
- Report generation may take a few seconds for large Delivered From values.
- OS Labels can take longer for large overseas center lists. Keep an index on `dbo.Subscription_New (Center, Sub_ExpDate)` for better performance.
- Excel validation is available as a separate workflow before import/processing.

## Common Enhancement Ideas

Possible future features:

- User login and roles.
- Audit log for create/update/delete.
- Dry-run import mode.
- Downloadable import failure report.
- More report templates.
- Saved report filter presets.
- Background report generation for very large PDFs.
- Stronger validation before import commit.
- Database indexes for frequently filtered report fields.
