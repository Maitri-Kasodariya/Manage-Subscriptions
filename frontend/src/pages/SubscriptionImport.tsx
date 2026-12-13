import UploadFileIcon from '@mui/icons-material/UploadFile';
import {
  Alert,
  Box,
  Button,
  Chip,
  LinearProgress,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material';
import { useMemo, useState } from 'react';
import PageHeader from '../components/PageHeader';
import { commitImportRows, getApiErrorMessage, uploadImportRows } from '../services/api';
import type { ExcelPreviewRow, ImportCommitResult } from '../types/api';

type RowData = Record<string, string | number | boolean | null>;

type ImportedSubscriptionRow = {
  rowNumber: number;
  original: ExcelPreviewRow;
  values: RowData;
  issues: string[];
};

const subscriptionFields = [
  'Subscription_No',
  'Receipt_No',
  'Subscription_Type',
  'Renewal_No',
  'Language',
  'Title',
  'FName',
  'MName',
  'LName',
  'Address',
  'Center',
  'City',
  'State',
  'Country',
  'Pin',
  'Contact_Person',
  'PhoneNo',
  'MobileNo',
  'Booked_at_center',
  'Subscription_No_of_year',
  'Sub_StartDate',
  'Sub_ExpDate',
  'Sub_NoOfCopies',
  'Copy_Issued',
  'Comments',
  'Remarks',
  'ACC',
  'Remarks2',
  'Remarks3',
  'DeliveredAt',
  'DeliveredFrom',
  'Transport',
  'AbbL',
  'AbblLastCopy',
  'SubStopStatus',
  'SubStopComment',
  'ReceiptDate',
  'LoginUser',
  'LastUpdatedDate',
  'SadhakEmailid',
  'MCCordName',
  'MCCordPhno',
  'MCCordEmailid',
  'DataVerificationLogin',
  'DataVerificationDate',
];

const previewFields = [
  'Subscription_No',
  'Receipt_No',
  'Subscription_Type',
  'Language',
  'Title',
  'FName',
  'MName',
  'LName',
  'Center',
  'City',
  'Sub_StartDate',
  'Sub_ExpDate',
  'ACC',
];

const fieldAliases: Record<string, string[]> = {
  Subscription_No: ['subscription no', 'subscription number', 'sub no', 'sub number', 'subscription_no'],
  Receipt_No: ['receipt no', 'receipt number', 'receipt'],
  Subscription_Type: ['subscription type', 'type', 'new renewal', 'new/renewal'],
  Renewal_No: ['renewal no', 'renewal number'],
  Language: ['language', 'lang'],
  Title: ['title'],
  FName: ['fname', 'first name', 'f name'],
  MName: ['mname', 'middle name', 'm name'],
  LName: ['lname', 'last name', 'surname', 'l name'],
  Address: ['address', 'addr'],
  Center: ['center', 'centre', 'center name', 'centre name'],
  City: ['city'],
  State: ['state'],
  Country: ['country'],
  Pin: ['pin', 'pincode', 'postal code', 'zip'],
  Contact_Person: ['contact person', 'contact1', 'contact 1'],
  PhoneNo: ['phone', 'phone no', 'phone number', 'phoneno'],
  MobileNo: ['mobile', 'mobile no', 'mobile number', 'mobileno'],
  Booked_at_center: ['booked at center', 'booked at centre', 'booked centre', 'booked center', 'booked_at_center'],
  Subscription_No_of_year: ['subscription no of year', 'subscription_no_of_year', 'no of year', 'years'],
  Sub_StartDate: ['start date', 'subscription start date', 'sub start date', 'sub_startdate'],
  Sub_ExpDate: ['expiry date', 'exp date', 'subscription expiry date', 'sub exp date', 'sub_expdate'],
  Sub_NoOfCopies: ['copies', 'no of copies', 'number of copies', 'sub_noofcopies'],
  Copy_Issued: ['copy issued', 'copy_issued'],
  ACC: ['acc', 'account', 'account no', 'account number'],
  ReceiptDate: ['receipt date'],
  SadhakEmailid: ['email', 'email id', 'sadhak email'],
};

function normalizeName(value: string) {
  return value.toLowerCase().replace(/[^a-z0-9]/g, '');
}

function autoMapColumns(columns: string[]) {
  const mapping: Record<string, string> = {};
  const usedColumns = new Set<string>();

  subscriptionFields.forEach((field) => {
    const aliases = [field, ...(fieldAliases[field] ?? [])].map(normalizeName);
    const match = columns.find((column) => !usedColumns.has(column) && aliases.includes(normalizeName(column)));
    if (match) {
      mapping[field] = match;
      usedColumns.add(match);
    }
  });

  return mapping;
}

function displayValue(value: unknown) {
  if (value === null || value === undefined || value === '') return '';
  return String(value);
}

function buildRowValues(row: ExcelPreviewRow, mapping: Record<string, string>) {
  const values: RowData = {};
  Object.entries(mapping).forEach(([field, column]) => {
    values[field] = row[column] ?? null;
  });
  return values;
}

function scanRows(
  responseRows: ExcelPreviewRow[],
  mapping: Record<string, string>,
  validationIssueColumn?: string,
) {
  const seenSubscriptionNumbers = new Set<string>();
  return responseRows.map((row, index) => {
    const values = buildRowValues(row, mapping);
    const issues: string[] = [];

    if (validationIssueColumn) {
      const validationIssue = displayValue(row[validationIssueColumn]).trim();
      if (validationIssue) {
        issues.push(validationIssue);
      }
    }

    const subscriptionNo = displayValue(values.Subscription_No).trim();
    if (!subscriptionNo) {
      issues.push('Subscription_No is required');
    } else {
      if (seenSubscriptionNumbers.has(subscriptionNo)) {
        issues.push(`Duplicate Subscription_No ${subscriptionNo} inside Excel`);
      }
      seenSubscriptionNumbers.add(subscriptionNo);
    }

    return {
      rowNumber: index + 2,
      original: row,
      values,
      issues,
    };
  });
}

export default function SubscriptionImport() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [filename, setFilename] = useState('');
  const [rows, setRows] = useState<ImportedSubscriptionRow[]>([]);
  const [columns, setColumns] = useState<string[]>([]);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const [committing, setCommitting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [commitResults, setCommitResults] = useState<ImportCommitResult[]>([]);

  const validRows = useMemo(() => rows.filter((row) => row.issues.length === 0), [rows]);
  const invalidRows = rows.length - validRows.length;

  function handleFileChange(fileList: FileList | null) {
    setSelectedFile(fileList?.[0] ?? null);
    setFilename('');
    setRows([]);
    setColumns([]);
    setMapping({});
    setMessage(null);
    setError(null);
    setCommitResults([]);
  }

  async function handleScan() {
    if (!selectedFile) {
      setError('Choose an Excel file first.');
      return;
    }

    setLoading(true);
    setError(null);
    setMessage(null);
    setCommitResults([]);

    try {
      const response = await uploadImportRows(selectedFile);
      const detectedMapping = autoMapColumns(response.columns);
      const validationIssueColumn = response.columns.find((column) => normalizeName(column) === 'validationissue');
      const scannedRows = scanRows(response.rows, detectedMapping, validationIssueColumn);

      setFilename(response.filename);
      setColumns(response.columns);
      setMapping(detectedMapping);
      setRows(scannedRows);
      setMessage(`Scanned ${response.total_rows} rows. ${scannedRows.filter((row) => row.issues.length === 0).length} rows are ready to import.`);
    } catch (err) {
      setRows([]);
      setError(getApiErrorMessage(err, 'Unable to scan Excel file'));
    } finally {
      setLoading(false);
    }
  }

  async function handleCommitValidRows() {
    if (validRows.length === 0) {
      setError('There are no valid rows to commit.');
      return;
    }

    const confirmed = window.confirm(
      `This will create ${validRows.length} new subscription rows in the database. Continue?`,
    );
    if (!confirmed) return;

    setCommitting(true);
    setError(null);
    setMessage(null);
    setCommitResults([]);

    try {
      const response = await commitImportRows(
        validRows.map((row) => ({
          row_number: row.rowNumber,
          status: 'New',
          values: row.values,
        })),
      );
      setCommitResults(response.results);
      setMessage(
        `Import complete. Created ${response.summary.success_count} rows. Failed ${response.summary.failed_count} rows.`,
      );
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to commit subscription rows'));
    } finally {
      setCommitting(false);
    }
  }

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Subscription Import"
        subtitle="Upload an Excel file, scan subscription rows, then create valid new records."
        actions={
          <Button
            variant="contained"
            onClick={handleCommitValidRows}
            disabled={committing || loading || validRows.length === 0}
          >
            Commit Valid Rows
          </Button>
        }
      />

      {(loading || committing) && <LinearProgress />}
      {message && <Alert severity="success">{message}</Alert>}
      {error && <Alert severity="error">{error}</Alert>}

      <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
        <Stack direction={{ xs: 'column', md: 'row' }} spacing={1.5} alignItems={{ md: 'center' }}>
          <Button component="label" variant="outlined" startIcon={<UploadFileIcon />}>
            Choose Excel
            <input hidden type="file" accept=".xlsx,.xls" onChange={(event) => handleFileChange(event.target.files)} />
          </Button>
          <Button variant="contained" onClick={handleScan} disabled={!selectedFile || loading || committing}>
            Scan File
          </Button>
          <Typography variant="body2" color="text.secondary">
            {selectedFile ? selectedFile.name : 'No file selected'}
          </Typography>
        </Stack>
      </Paper>

      {rows.length > 0 && (
        <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
          <Stack direction={{ xs: 'column', md: 'row' }} spacing={1} sx={{ mb: 2 }}>
            <Chip label={`File: ${filename}`} />
            <Chip color="success" label={`Ready: ${validRows.length}`} />
            <Chip color={invalidRows > 0 ? 'warning' : 'default'} label={`Needs Fix: ${invalidRows}`} />
            <Chip label={`Detected Columns: ${columns.length}`} />
          </Stack>

          <Typography variant="subtitle2" sx={{ mb: 1 }}>
            Auto Mapping
          </Typography>
          <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', mb: 2 }}>
            {Object.entries(mapping).map(([field, column]) => (
              <Chip key={field} size="small" label={`${field} <- ${column}`} />
            ))}
          </Box>

          <TableContainer sx={{ maxHeight: 560 }}>
            <Table stickyHeader size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Row</TableCell>
                  <TableCell>Status</TableCell>
                  {previewFields.map((field) => (
                    <TableCell key={field}>{field}</TableCell>
                  ))}
                  <TableCell>Issues</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {rows.slice(0, 200).map((row) => (
                  <TableRow key={row.rowNumber}>
                    <TableCell>{row.rowNumber}</TableCell>
                    <TableCell>
                      <Chip
                        size="small"
                        color={row.issues.length === 0 ? 'success' : 'warning'}
                        label={row.issues.length === 0 ? 'Ready' : 'Needs Fix'}
                      />
                    </TableCell>
                    {previewFields.map((field) => (
                      <TableCell key={field}>{displayValue(row.values[field])}</TableCell>
                    ))}
                    <TableCell>{row.issues.join('; ')}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
          {rows.length > 200 && (
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
              Showing first 200 rows only. All valid rows are included when committing.
            </Typography>
          )}
        </Paper>
      )}

      {commitResults.length > 0 && (
        <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
          <Typography variant="subtitle2" sx={{ mb: 1 }}>
            Commit Results
          </Typography>
          <TableContainer sx={{ maxHeight: 360 }}>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Row</TableCell>
                  <TableCell>Status</TableCell>
                  <TableCell>Action</TableCell>
                  <TableCell>Error</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {commitResults.map((result) => (
                  <TableRow key={`${result.row_number}-${result.status}`}>
                    <TableCell>{result.row_number}</TableCell>
                    <TableCell>
                      <Chip
                        size="small"
                        color={result.status === 'success' ? 'success' : 'error'}
                        label={result.status}
                      />
                    </TableCell>
                    <TableCell>{result.action ?? ''}</TableCell>
                    <TableCell>{result.error ?? ''}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </Paper>
      )}
    </Stack>
  );
}
