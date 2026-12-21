import CompareArrowsIcon from '@mui/icons-material/CompareArrows';
import DownloadIcon from '@mui/icons-material/Download';
import UploadFileIcon from '@mui/icons-material/UploadFile';
import {
  Alert,
  Box,
  Button,
  Checkbox,
  Chip,
  LinearProgress,
  Pagination,
  PaginationItem,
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
import { useEffect, useMemo, useState } from 'react';
import PageHeader from '../components/PageHeader';
import { commitImportRows, exportRenewalStatusExcel, getSubscription, uploadImportRows } from '../services/api';
import type { ExcelDownloadPayload, ExcelPreviewRow, RenewalRowStatus, Subscription } from '../types/api';

type RowData = Record<string, string | number | boolean | null>;

type ImportedRenewalRow = {
  rowNumber: number;
  original: ExcelPreviewRow;
  incoming: RowData;
  validationIssue: string | null;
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

const fieldAliases: Record<string, string[]> = {
  Subscription_No: ['subscription no', 'subscription number', 'sub no', 'sub number'],
  Receipt_No: ['receipt no', 'receipt number', 'receipt'],
  Subscription_Type: ['subscription type', 'type', 'new renewal', 'new/renewal'],
  Renewal_No: ['renewal no', 'renewal number'],
  Language: ['language', 'lang'],
  FName: ['fname', 'first name'],
  MName: ['mname', 'middle name'],
  LName: ['lname', 'last name', 'surname'],
  Address: ['address', 'addr'],
  Center: ['center', 'centre', 'center name', 'centre name'],
  City: ['city'],
  State: ['state'],
  Country: ['country'],
  Pin: ['pin', 'pincode', 'postal code', 'zip'],
  Contact_Person: ['contact person', 'contact1', 'contact 1'],
  PhoneNo: ['phone', 'phone no', 'phone number'],
  MobileNo: ['mobile', 'mobile no', 'mobile number'],
  Booked_at_center: ['booked at center', 'booked centre', 'booked center'],
  Subscription_No_of_year: ['subscription no of year', 'no of year', 'years'],
  Sub_StartDate: ['start date', 'subscription start date', 'sub start date'],
  Sub_ExpDate: ['expiry date', 'exp date', 'subscription expiry date', 'sub exp date'],
  Sub_NoOfCopies: ['copies', 'no of copies', 'number of copies'],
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

function buildIncomingRow(row: ExcelPreviewRow, mapping: Record<string, string>) {
  const incoming: RowData = {};
  Object.entries(mapping).forEach(([field, column]) => {
    incoming[field] = row[column] ?? null;
  });
  return incoming;
}

function displayValue(value: unknown) {
  if (value === null || value === undefined || value === '') return '';
  return String(value);
}

function rowSubscriptionNo(row?: ImportedRenewalRow) {
  const value = row?.incoming.Subscription_No;
  return value === null || value === undefined ? '' : String(value).trim();
}

function downloadExcel(payload: ExcelDownloadPayload) {
  const binary = window.atob(payload.base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  const blob = new Blob([bytes], { type: payload.content_type });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = payload.filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export default function RenewalImport() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [columns, setColumns] = useState<string[]>([]);
  const [rows, setRows] = useState<ImportedRenewalRow[]>([]);
  const [filename, setFilename] = useState('');
  const [page, setPage] = useState(1);
  const [selectedFields, setSelectedFields] = useState<Record<number, string[]>>({});
  const [defaultSelectedFields, setDefaultSelectedFields] = useState<string[]>([]);
  const [existingRecords, setExistingRecords] = useState<Record<string, Subscription | null>>({});
  const [loading, setLoading] = useState(false);
  const [existingLoading, setExistingLoading] = useState(false);
  const [committing, setCommitting] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [rowCommitMessages, setRowCommitMessages] = useState<Record<number, string>>({});
  const [rowCommitErrors, setRowCommitErrors] = useState<Record<number, string>>({});

  const currentRow = rows[page - 1];
  const currentRowHasIssue = Boolean(currentRow?.validationIssue && !rowCommitMessages[currentRow.rowNumber]);
  const subscriptionNo = rowSubscriptionNo(currentRow);
  const existingRecord = subscriptionNo ? existingRecords[subscriptionNo] : null;
  const currentSelectedFields = currentRow ? selectedFields[currentRow.rowNumber] ?? [] : [];
  const compareFields = useMemo(() => {
    if (!currentRow) return [];
    return Object.keys(currentRow.incoming).filter((field) => field !== 'Subscription_No');
  }, [currentRow]);

  useEffect(() => {
    if (!subscriptionNo || Object.prototype.hasOwnProperty.call(existingRecords, subscriptionNo)) return;

    setExistingLoading(true);
    getSubscription(subscriptionNo)
      .then((subscription) => {
        setExistingRecords((current) => ({ ...current, [subscriptionNo]: subscription }));
      })
      .catch(() => {
        setExistingRecords((current) => ({ ...current, [subscriptionNo]: null }));
      })
      .finally(() => setExistingLoading(false));
  }, [existingRecords, subscriptionNo]);

  function handleFileChange(fileList: FileList | null) {
    setSelectedFile(fileList?.[0] ?? null);
    setColumns([]);
    setRows([]);
    setFilename('');
    setPage(1);
    setSelectedFields({});
    setExistingRecords({});
    setRowCommitMessages({});
    setRowCommitErrors({});
    setMessage(null);
    setError(null);
  }

  async function handleImport() {
    if (!selectedFile) {
      setError('Choose an Excel file first.');
      return;
    }

    setLoading(true);
    setError(null);
    setMessage(null);

    try {
      const response = await uploadImportRows(selectedFile);
      const mapping = autoMapColumns(response.columns);
      if (!mapping.Subscription_No) {
        setRows([]);
        setError('Subscription_No column could not be detected in this Excel file.');
        return;
      }

      const validationIssueColumn = response.columns.find((column) => normalizeName(column) === 'validationissue');
      const importedRows = response.rows.map((row, index) => {
        const rawIssue = validationIssueColumn ? displayValue(row[validationIssueColumn]).trim() : '';
        return {
          rowNumber: index + 2,
          original: row,
          incoming: buildIncomingRow(row, mapping),
          validationIssue: rawIssue || null,
        };
      });

      setFilename(response.filename);
      setColumns(response.columns);
      setRows(importedRows);
      setPage(1);
      setSelectedFields(
        Object.fromEntries(
          importedRows.map((row) => [
            row.rowNumber,
            defaultSelectedFields.filter((field) => field in row.incoming),
          ]),
        ),
      );
      setRowCommitMessages({});
      setRowCommitErrors({});
      setMessage(`Imported ${response.total_rows} rows for renewal comparison.`);
    } catch (err) {
      setRows([]);
      setError(err instanceof Error ? err.message : 'Unable to import Excel file');
    } finally {
      setLoading(false);
    }
  }

  function toggleField(field: string, checked: boolean) {
    if (!currentRow) return;

    setSelectedFields((current) => {
      const currentFields = current[currentRow.rowNumber] ?? [];
      const nextFields = checked
        ? [...new Set([...currentFields, field])]
        : currentFields.filter((currentField) => currentField !== field);
      return { ...current, [currentRow.rowNumber]: nextFields };
    });
  }

  function toggleDefaultField(field: string) {
    const willSelect = !defaultSelectedFields.includes(field);
    setDefaultSelectedFields((current) =>
      willSelect ? [...new Set([...current, field])] : current.filter((item) => item !== field),
    );
    setSelectedFields((current) =>
      Object.fromEntries(
        rows.map((row) => {
          const existing = current[row.rowNumber] ?? [];
          if (willSelect) {
            return [row.rowNumber, field in row.incoming ? [...new Set([...existing, field])] : existing];
          }
          return [row.rowNumber, existing.filter((item) => item !== field)];
        }),
      ),
    );
  }

  function selectAllDefaultFields() {
    setDefaultSelectedFields(compareFields);
    setSelectedFields(
      Object.fromEntries(
        rows.map((row) => [
          row.rowNumber,
          compareFields.filter((field) => field in row.incoming),
        ]),
      ),
    );
  }

  function clearDefaultFields() {
    setDefaultSelectedFields([]);
    setSelectedFields(Object.fromEntries(rows.map((row) => [row.rowNumber, []])));
  }

  async function handleCommitCurrent() {
    if (!currentRow) return;
    if (!subscriptionNo) {
      setError('Current row does not have Subscription_No.');
      return;
    }
    if (!existingRecord) {
      setError(`Subscription_No ${subscriptionNo} was not found in database.`);
      return;
    }
    if (currentSelectedFields.length === 0) {
      setError('Select at least one incoming field to update.');
      return;
    }

    const values: RowData = { Subscription_No: subscriptionNo };
    currentSelectedFields.forEach((field) => {
      values[field] = currentRow.incoming[field] ?? null;
    });

    setCommitting(true);
    setError(null);
    setMessage(null);

    try {
      const response = await commitImportRows([
        {
          row_number: currentRow.rowNumber,
          status: 'Renewal',
          values,
        },
      ]);
      const result = response.results[0];
      if (result?.status === 'failed') {
        const failureMessage = result.error ?? 'Commit failed';
        setRowCommitErrors((current) => ({ ...current, [currentRow.rowNumber]: failureMessage }));
        setError(failureMessage);
        return;
      }

      const updatedSubscription = await getSubscription(subscriptionNo);
      setExistingRecords((current) => ({ ...current, [subscriptionNo]: updatedSubscription }));
      const displayRowNumber = currentRow.rowNumber - 1;
      setRowCommitErrors((current) => {
        if (!(currentRow.rowNumber in current)) return current;
        const next = { ...current };
        delete next[currentRow.rowNumber];
        return next;
      });
      setRowCommitMessages((current) => ({
        ...current,
        [currentRow.rowNumber]: `Row ${displayRowNumber} renewal committed successfully.`,
      }));
      setMessage(
        page < rows.length
          ? `Row ${displayRowNumber} committed successfully. Moved to next row.`
          : `Row ${displayRowNumber} committed successfully.`,
      );
      if (page < rows.length) {
        setPage((currentPage) => currentPage + 1);
      }
    } catch (err) {
      const failureMessage = err instanceof Error ? err.message : 'Unable to commit renewal row';
      setRowCommitErrors((current) => ({ ...current, [currentRow.rowNumber]: failureMessage }));
      setError(failureMessage);
    } finally {
      setCommitting(false);
    }
  }

  function getRowStatus(row: ImportedRenewalRow): RenewalRowStatus {
    if (rowCommitMessages[row.rowNumber]) return 'committed';
    if (rowCommitErrors[row.rowNumber]) return 'failed';
    if (row.validationIssue) return 'issue';
    return 'pending';
  }

  async function handleExportStatusExcel() {
    if (rows.length === 0 || columns.length === 0) return;
    setExporting(true);
    setError(null);
    try {
      const payload = await exportRenewalStatusExcel({
        filename: filename || selectedFile?.name || null,
        columns,
        rows: rows.map((row) => row.original),
        row_statuses: rows.map((row) => getRowStatus(row)),
      });
      downloadExcel(payload);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to export status Excel');
    } finally {
      setExporting(false);
    }
  }

  return (
    <Stack spacing={2}>
      <PageHeader title="Renewal Import" subtitle="Compare incoming renewal rows with existing subscription records." />

      <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} alignItems={{ sm: 'center' }}>
          <Button startIcon={<UploadFileIcon />} variant="outlined" component="label">
            Choose Excel File
            <input hidden type="file" accept=".xlsx,.xls" onChange={(event) => handleFileChange(event.target.files)} />
          </Button>
          <Box sx={{ minWidth: 0, flexGrow: 1 }}>
            <Typography variant="body2" color="text.secondary">
              Selected file
            </Typography>
            <Typography sx={{ wordBreak: 'break-word' }}>{selectedFile?.name ?? 'No file selected'}</Typography>
          </Box>
          <Button startIcon={<CompareArrowsIcon />} variant="contained" onClick={handleImport} disabled={!selectedFile || loading}>
            Import For Renewal
          </Button>
          {rows.length > 0 && (
            <Button
              startIcon={<DownloadIcon />}
              variant="outlined"
              onClick={handleExportStatusExcel}
              disabled={loading || exporting}
            >
              Download Status Excel
            </Button>
          )}
        </Stack>
      </Paper>

      {(loading || existingLoading || committing || exporting) && <LinearProgress />}
      {message && <Alert severity="success">{message}</Alert>}
      {error && <Alert severity="error">{error}</Alert>}

      {rows.length > 0 && currentRow && (
        <>
          <Paper variant="outlined" sx={{ p: 1.5, borderRadius: 1 }}>
            <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} alignItems={{ md: 'center' }}>
              <Typography variant="body2" color="text.secondary" sx={{ flexGrow: 1 }}>
                {filename}: row {page} of {rows.length}
              </Typography>
              <Chip label={`Excel row ${currentRow.rowNumber}`} variant="outlined" />
              <Chip label={subscriptionNo ? `Subscription ${subscriptionNo}` : 'Missing Subscription_No'} color={subscriptionNo ? 'primary' : 'error'} variant="outlined" />
              <Box sx={{ flexGrow: 1, minWidth: 0, maxWidth: '100%', overflowX: 'auto', pb: 0.5 }}>
                <Pagination
                  count={rows.length}
                  page={page}
                  siblingCount={rows.length}
                  boundaryCount={rows.length}
                  onChange={(_, value) => setPage(value)}
                  sx={{
                    width: 'max-content',
                    '& .MuiPagination-ul': {
                      flexWrap: 'nowrap',
                    },
                  }}
                  renderItem={(item) => {
                    const row = item.page ? rows[item.page - 1] : undefined;
                    const rowStatus = row ? getRowStatus(row) : 'pending';
                    return (
                      <PaginationItem
                        {...item}
                        sx={
                          rowStatus === 'committed'
                            ? {
                                bgcolor: 'success.light',
                                color: 'success.contrastText',
                                '&:hover': { bgcolor: 'success.main' },
                                '&.Mui-selected': {
                                  bgcolor: 'success.main',
                                  color: 'success.contrastText',
                                },
                              }
                            : rowStatus === 'failed'
                              ? {
                                  bgcolor: 'error.light',
                                  color: 'error.contrastText',
                                  '&:hover': { bgcolor: 'error.main' },
                                  '&.Mui-selected': {
                                    bgcolor: 'error.main',
                                    color: 'error.contrastText',
                                  },
                                }
                              : rowStatus === 'issue'
                                ? {
                                    bgcolor: 'warning.light',
                                    color: 'warning.contrastText',
                                    '&:hover': { bgcolor: 'warning.main' },
                                    '&.Mui-selected': {
                                      bgcolor: 'warning.main',
                                      color: 'warning.contrastText',
                                    },
                                  }
                                : undefined
                        }
                      />
                    );
                  }}
                />
              </Box>
            </Stack>
          </Paper>

          {!existingRecord && !existingLoading && (
            <Alert severity="warning">
              Existing database record was not found for Subscription_No {subscriptionNo || '(blank)'}.
            </Alert>
          )}

          {rowCommitMessages[currentRow.rowNumber] && (
            <Alert severity="success">{rowCommitMessages[currentRow.rowNumber]}</Alert>
          )}

          {currentRow.validationIssue && (
            <Alert severity="warning">Validation Issue: {currentRow.validationIssue}</Alert>
          )}

          <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
            <Stack spacing={1.25}>
              <Stack
                direction={{ xs: 'column', sm: 'row' }}
                spacing={1}
                alignItems={{ sm: 'center' }}
                justifyContent="space-between"
              >
                <Box>
                  <Typography variant="subtitle2">Default Fields for All Records</Typography>
                  <Typography variant="body2" color="text.secondary">
                    Click fields to tick or untick them by default across all {rows.length} records.
                  </Typography>
                </Box>
                <Stack direction="row" spacing={1} sx={{ flexShrink: 0 }}>
                  <Button size="small" variant="outlined" onClick={selectAllDefaultFields} disabled={committing}>
                    Select All
                  </Button>
                  <Button
                    size="small"
                    variant="text"
                    onClick={clearDefaultFields}
                    disabled={committing || defaultSelectedFields.length === 0}
                  >
                    Clear All
                  </Button>
                </Stack>
              </Stack>
              <Stack direction="row" spacing={0.75} useFlexGap sx={{ flexWrap: 'wrap' }}>
                {compareFields.map((field) => {
                  const isSelected = defaultSelectedFields.includes(field);
                  return (
                    <Chip
                      key={field}
                      size="small"
                      label={field}
                      color={isSelected ? 'primary' : 'default'}
                      variant={isSelected ? 'filled' : 'outlined'}
                      onClick={() => toggleDefaultField(field)}
                      disabled={committing}
                    />
                  );
                })}
              </Stack>
            </Stack>
          </Paper>

          <Paper
            variant="outlined"
            sx={{
              borderRadius: 1,
              overflow: 'hidden',
              bgcolor: currentRowHasIssue ? '#fffbe6' : undefined,
              borderColor: currentRowHasIssue ? 'warning.light' : undefined,
            }}
          >
            <Box sx={{ px: 2, py: 1.5 }}>
              <Typography variant="h6">Field Comparison</Typography>
              <Typography variant="body2" color="text.secondary">
                Select the checkbox for each incoming value you want to apply to the existing subscription.
              </Typography>
            </Box>
            <TableContainer sx={{ maxHeight: 620, overflowX: 'hidden' }}>
              <Table size="small" stickyHeader sx={{ tableLayout: 'fixed', width: '100%' }}>
                <TableHead>
                  <TableRow>
                    <TableCell sx={{ width: 52, bgcolor: currentRowHasIssue ? '#fff6cc' : undefined }}>Use</TableCell>
                    <TableCell sx={{ width: '20%', bgcolor: currentRowHasIssue ? '#fff6cc' : undefined }}>Field</TableCell>
                    <TableCell sx={{ bgcolor: currentRowHasIssue ? '#fff6cc' : undefined }}>
                      Existing Database Value
                    </TableCell>
                    <TableCell sx={{ bgcolor: currentRowHasIssue ? '#fff6cc' : undefined }}>
                      Incoming Excel Value
                    </TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {compareFields.map((field) => (
                    <TableRow key={field} hover>
                      <TableCell padding="checkbox" sx={{ verticalAlign: 'top' }}>
                        <Checkbox
                          checked={currentSelectedFields.includes(field)}
                          onChange={(event) => toggleField(field, event.target.checked)}
                          disabled={!existingRecord}
                        />
                      </TableCell>
                      <TableCell sx={{ verticalAlign: 'top', whiteSpace: 'normal', overflowWrap: 'anywhere' }}>
                        {field}
                      </TableCell>
                      <TableCell
                        sx={{
                          verticalAlign: 'top',
                          whiteSpace: 'normal',
                          wordBreak: 'break-word',
                          overflowWrap: 'anywhere',
                        }}
                      >
                        {displayValue(existingRecord?.[field])}
                      </TableCell>
                      <TableCell
                        sx={{
                          verticalAlign: 'top',
                          whiteSpace: 'normal',
                          wordBreak: 'break-word',
                          overflowWrap: 'anywhere',
                        }}
                      >
                        {displayValue(currentRow.incoming[field])}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
            <Box sx={{ p: 2 }}>
              <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} alignItems={{ sm: 'center' }}>
                <Typography variant="body2" color="text.secondary" sx={{ flexGrow: 1 }}>
                  {currentSelectedFields.length} fields selected for update
                </Typography>
                <Button variant="contained" onClick={handleCommitCurrent} disabled={committing || !existingRecord}>
                  Commit This Renewal
                </Button>
              </Stack>
            </Box>
          </Paper>
        </>
      )}
    </Stack>
  );
}
