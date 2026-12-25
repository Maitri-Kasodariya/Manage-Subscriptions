import CheckIcon from '@mui/icons-material/Check';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import CloseIcon from '@mui/icons-material/Close';
import DownloadIcon from '@mui/icons-material/Download';
import ErrorOutlineIcon from '@mui/icons-material/ErrorOutline';
import UploadFileIcon from '@mui/icons-material/UploadFile';
import {
  Alert,
  Box,
  Button,
  Checkbox,
  Chip,
  FormControl,
  IconButton,
  InputLabel,
  LinearProgress,
  MenuItem,
  Paper,
  Select,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from '@mui/material';
import { useEffect, useMemo, useState } from 'react';
import PageHeader from '../components/PageHeader';
import { exportValidatedExcel, getApiErrorMessage, validateExcelFile } from '../services/api';
import type {
  ExcelDownloadPayload,
  ExcelValidationResponse,
  ExcelValidationRule,
  ExcelValidationType,
} from '../types/api';
import { clearSessionBackup, loadSessionBackup, saveSessionBackup } from '../utils/sessionBackup';

const VALIDATION_BACKUP_KEY = 'excel-validation';

type ExcelValidationBackup = {
  savedAt: string;
  validationType: ExcelValidationType;
  result: ExcelValidationResponse;
  disabledRuleIds: string[];
  resolvedRows: number[];
};

function downloadExcel(payload: ExcelDownloadPayload) {
  const binary = window.atob(payload.base64);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index);
  }
  const blob = new Blob([bytes], { type: payload.content_type });
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = payload.filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

function displayValue(value: unknown) {
  if (value === null || value === undefined || value === '') return '';
  return String(value);
}

function operationLabel(operation: string) {
  if (operation === 'excel_mandatory_fields') return 'Mandatory';
  if (operation === 'database_exists') return 'DB exists';
  if (operation === 'database_subscription_exists') return 'Subscription exists';
  if (operation === 'excel_value_equals') return 'Excel value';
  if (operation === 'excel_value_required') return 'Required';
  if (operation === 'excel_value_in') return 'Allowed values';
  if (operation === 'excel_value_by_country') return 'Country rule';
  if (operation === 'equals') return 'Equals';
  return operation;
}

const stickyErrorCellSx = {
  position: 'sticky',
  right: 0,
  minWidth: 320,
  maxWidth: 420,
  borderLeft: '1px solid',
  borderLeftColor: 'divider',
};

const validationRulesByType: Record<ExcelValidationType, ExcelValidationRule[]> = {
  new: [
    {
      id: 'new_mandatory_fields',
      flow: 'new',
      field: 'mandatory_fields',
      fields: [
        'Receipt_No',
        'Subscription_Type',
        'Subscription_no',
        'Language',
        'Title',
        'FNAME',
        'LNAME',
        'Address',
        'Center',
        'City',
        'State',
        'Country',
        'Pin',
        'Booked_At_Center',
      ],
      any_of_field_groups: [{ fields: ['PhoneNo', 'MobileNo'], label: 'PhoneNo or MobileNo' }],
      label: 'Receipt, subscription, subscriber, address, center, and contact fields are mandatory',
      operation: 'excel_mandatory_fields',
    },
    {
      id: 'new_center_exists',
      flow: 'new',
      field: 'Center',
      label: 'Center must exist in CenterMaster.Center',
      operation: 'database_exists',
      database_table: 'dbo.CenterMaster',
      database_column: 'Center',
    },
    {
      id: 'new_subscription_type_is_new',
      flow: 'new',
      field: 'Subscription_Type',
      label: 'Subscription_Type must be NEW',
      operation: 'excel_value_equals',
      expected_value: 'NEW',
    },
    {
      id: 'new_language_allowed',
      flow: 'new',
      field: 'Language',
      label: 'Language must be HINDI, GUJARATI, MARATHI, or ENGLISH',
      operation: 'excel_value_in',
      allowed_values: ['HINDI', 'GUJARATI', 'MARATHI', 'ENGLISH'],
    },
    {
      id: 'new_subscription_years_by_country',
      flow: 'new',
      field: 'Subscription_No_of_year',
      label: 'Subscription_No_of_year must be 1, 2, or 3 for India and 1 outside India',
      operation: 'excel_value_by_country',
      country_field: 'Country',
    },
    {
      id: 'new_subscription_dates_mandatory',
      flow: 'new',
      field: 'subscription_dates',
      fields: ['Sub_StartDate', 'Sub_ExpDate'],
      label: 'Sub_StartDate and Sub_ExpDate are mandatory',
      operation: 'excel_mandatory_fields',
    },
    {
      id: 'new_copies_and_comments_mandatory',
      flow: 'new',
      field: 'copies_and_comments',
      fields: ['Sub_NoOfCopies', 'Comments'],
      label: 'Sub_NoOfCopies and Comments are mandatory',
      operation: 'excel_mandatory_fields',
    },
  ],
  renew: [
    {
      id: 'renew_mandatory_fields',
      flow: 'renew',
      field: 'mandatory_fields',
      fields: [
        'ReceiptNo',
        'Subscription_Type',
        'subscription_no',
        'language',
        'Title',
        'fname',
        'lname',
        'address',
        'center',
        'City',
        'State',
        'Country',
        'pin',
        'BOOKED AT CENTER',
      ],
      any_of_field_groups: [
        { fields: ['SadhakPhoneNo', 'SadhakMobileno'], label: 'SadhakPhoneNo or SadhakMobileno' },
      ],
      label: 'Receipt, subscription, subscriber, address, center, and contact fields are mandatory',
      operation: 'excel_mandatory_fields',
    },
    {
      id: 'renew_subscription_no_exists',
      flow: 'renew',
      field: 'subscription_no',
      label: 'subscription_no must exist in Subscription_New.Subscription_No',
      operation: 'database_subscription_exists',
      database_table: 'dbo.Subscription_New',
      database_column: 'Subscription_No',
    },
    {
      id: 'renew_center_exists',
      flow: 'renew',
      field: 'center',
      label: 'center must exist in CenterMaster.Center',
      operation: 'database_exists',
      database_table: 'dbo.CenterMaster',
      database_column: 'Center',
    },
    {
      id: 'renew_subscription_type_is_renewal',
      flow: 'renew',
      field: 'Subscription_Type',
      label: 'Subscription_Type must be RENEWAL',
      operation: 'excel_value_equals',
      expected_value: 'RENEWAL',
    },
    {
      id: 'renew_language_allowed',
      flow: 'renew',
      field: 'language',
      label: 'language must be HINDI, GUJARATI, MARATHI, or ENGLISH',
      operation: 'excel_value_in',
      allowed_values: ['HINDI', 'GUJARATI', 'MARATHI', 'ENGLISH'],
    },
    {
      id: 'renew_subscription_years_by_country',
      flow: 'renew',
      field: 'NoOf',
      label: 'NoOf must be 1, 2, or 3 for India and 1 outside India',
      operation: 'excel_value_by_country',
      country_field: 'Country',
    },
    {
      id: 'renew_subscription_dates_mandatory',
      flow: 'renew',
      field: 'subscription_dates',
      fields: ['Sub_StartDate', 'Sub_ExpDate'],
      label: 'Sub_StartDate and Sub_ExpDate are mandatory',
      operation: 'excel_mandatory_fields',
    },
    {
      id: 'renew_copies_and_comments_mandatory',
      flow: 'renew',
      field: 'copies_and_comments',
      fields: ['Sub_NoOfCopies', 'Comments'],
      label: 'Sub_NoOfCopies and Comments are mandatory',
      operation: 'excel_mandatory_fields',
    },
  ],
};

export default function ExcelValidation() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [validationType, setValidationType] = useState<ExcelValidationType>('new');
  const [result, setResult] = useState<ExcelValidationResponse | null>(null);
  const [disabledRuleIds, setDisabledRuleIds] = useState<Set<string>>(new Set());
  const [resolvedRows, setResolvedRows] = useState<Set<number>>(new Set());
  const [editingCell, setEditingCell] = useState<{ rowNumber: number; column: string } | null>(null);
  const [editingValue, setEditingValue] = useState('');
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sessionBackup, setSessionBackup] = useState<ExcelValidationBackup | null>(null);

  useEffect(() => {
    void loadSessionBackup<ExcelValidationBackup>(VALIDATION_BACKUP_KEY).then((saved) => {
      if (saved && saved.result.rows.length > 0) {
        setSessionBackup(saved);
      }
    });
  }, []);

  useEffect(() => {
    if (!result) return;
    const snapshot: ExcelValidationBackup = {
      savedAt: new Date().toISOString(),
      validationType,
      result,
      disabledRuleIds: [...disabledRuleIds],
      resolvedRows: [...resolvedRows],
    };
    setSessionBackup(snapshot);
    void saveSessionBackup(VALIDATION_BACKUP_KEY, snapshot);
  }, [disabledRuleIds, resolvedRows, result, validationType]);

  const errorRows = useMemo(() => result?.rows.filter((row) => row.has_error) ?? [], [result]);
  const resolvedErrorCount = useMemo(
    () => errorRows.filter((row) => resolvedRows.has(row.row_number)).length,
    [errorRows, resolvedRows],
  );
  const openErrorCount = errorRows.length - resolvedErrorCount;
  const visibleRules = validationRulesByType[validationType];
  const enabledRuleIds = visibleRules.filter((rule) => !disabledRuleIds.has(rule.id)).map((rule) => rule.id);

  function handleFileChange(fileList: FileList | null) {
    setSelectedFile(fileList?.[0] ?? null);
    setResult(null);
    setResolvedRows(new Set());
    setEditingCell(null);
    setMessage(null);
    setError(null);
  }

  async function handleValidate() {
    if (!selectedFile) {
      setError('Choose an Excel file first.');
      return;
    }

    setLoading(true);
    setResult(null);
    setResolvedRows(new Set());
    setEditingCell(null);
    setMessage(null);
    setError(null);

    try {
      const response = await validateExcelFile(selectedFile, validationType, enabledRuleIds);
      setResult(response);
      setMessage(
        `Validated ${response.summary.total_rows} rows. ${response.summary.invalid_rows} rows need attention.`,
      );
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to validate Excel file'));
    } finally {
      setLoading(false);
    }
  }

  function toggleResolved(rowNumber: number) {
    if (editingCell?.rowNumber === rowNumber) {
      setEditingCell(null);
    }
    setResolvedRows((current) => {
      const next = new Set(current);
      if (next.has(rowNumber)) {
        next.delete(rowNumber);
      } else {
        next.add(rowNumber);
      }
      return next;
    });
  }

  function startEditingCell(rowNumber: number, column: string, currentValue: unknown) {
    setEditingCell({ rowNumber, column });
    setEditingValue(displayValue(currentValue));
  }

  function saveEditingCell() {
    if (!editingCell) return;
    const { rowNumber, column } = editingCell;
    const nextValue = editingValue === '' ? null : editingValue;
    setResult((current) => {
      if (!current) return current;
      return {
        ...current,
        rows: current.rows.map((row) =>
          row.row_number === rowNumber
            ? {
                ...row,
                values: {
                  ...row.values,
                  [column]: nextValue,
                },
              }
            : row,
        ),
      };
    });
    setEditingCell(null);
  }

  function cancelEditingCell() {
    setEditingCell(null);
  }

  async function handleDownloadEditedExcel() {
    if (!result) return;
    setDownloading(true);
    setError(null);
    try {
      const payload = await exportValidatedExcel({
        filename: result.filename,
        columns: result.columns,
        rows: result.rows.map((row) => row.values),
        row_issues: result.rows.map((row) =>
          row.has_error && !resolvedRows.has(row.row_number) ? row.error_messages.join('; ') : '',
        ),
      });
      downloadExcel(payload);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to download edited Excel file'));
    } finally {
      setDownloading(false);
    }
  }

  function handleRestoreBackup() {
    if (!sessionBackup) return;
    setValidationType(sessionBackup.validationType);
    setResult(sessionBackup.result);
    setDisabledRuleIds(new Set(sessionBackup.disabledRuleIds));
    setResolvedRows(new Set(sessionBackup.resolvedRows));
    setEditingCell(null);
    setError(null);
    setMessage(`Restored previous validation session for ${sessionBackup.result.filename}.`);
  }

  async function handleDownloadBackupExcel() {
    if (!sessionBackup) return;
    setDownloading(true);
    setError(null);
    try {
      const resolvedSet = new Set(sessionBackup.resolvedRows);
      const payload = await exportValidatedExcel({
        filename: sessionBackup.result.filename,
        columns: sessionBackup.result.columns,
        rows: sessionBackup.result.rows.map((row) => row.values),
        row_issues: sessionBackup.result.rows.map((row) =>
          row.has_error && !resolvedSet.has(row.row_number) ? row.error_messages.join('; ') : '',
        ),
      });
      downloadExcel(payload);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to download backup Excel file'));
    } finally {
      setDownloading(false);
    }
  }

  function handleDismissBackup() {
    setSessionBackup(null);
    void clearSessionBackup(VALIDATION_BACKUP_KEY);
  }

  function toggleRule(ruleId: string, checked: boolean) {
    setDisabledRuleIds((current) => {
      const next = new Set(current);
      if (checked) {
        next.delete(ruleId);
      } else {
        next.add(ruleId);
      }
      return next;
    });
    setResult(null);
    setResolvedRows(new Set());
    setEditingCell(null);
    setMessage(null);
    setError(null);
  }

  function handleValidationTypeChange(nextType: ExcelValidationType) {
    setValidationType(nextType);
    setResult(null);
    setResolvedRows(new Set());
    setEditingCell(null);
    setMessage(null);
    setError(null);
  }

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Excel Validation"
        subtitle="Upload a new or renewal Excel file and review row-level validation results."
      />

      {loading && <LinearProgress />}
      {message && <Alert severity="success">{message}</Alert>}
      {error && <Alert severity="error">{error}</Alert>}

      <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
        <Stack spacing={2}>
          <Stack direction={{ xs: 'column', md: 'row' }} spacing={1.5} alignItems={{ md: 'center' }}>
            <Button component="label" variant="outlined" startIcon={<UploadFileIcon />}>
              Choose Excel
              <input hidden type="file" accept=".xlsx,.xls" onChange={(event) => handleFileChange(event.target.files)} />
            </Button>

            <FormControl size="small" sx={{ minWidth: 180 }}>
              <InputLabel id="excel-validation-type-label">Type</InputLabel>
              <Select
                labelId="excel-validation-type-label"
                label="Type"
                value={validationType}
                onChange={(event) => handleValidationTypeChange(event.target.value as ExcelValidationType)}
              >
                <MenuItem value="new">New</MenuItem>
                <MenuItem value="renew">Renew</MenuItem>
              </Select>
            </FormControl>

            <Button variant="contained" onClick={handleValidate} disabled={!selectedFile || loading}>
              Validate
            </Button>

            <Typography variant="body2" color="text.secondary" sx={{ minWidth: 0, wordBreak: 'break-word' }}>
              {selectedFile ? selectedFile.name : 'No file selected'}
            </Typography>
          </Stack>

          <Box>
            <Typography variant="subtitle2" sx={{ mb: 1 }}>
              Validation Rules
            </Typography>
            <Stack spacing={1}>
              {visibleRules.map((rule, index) => (
                <Stack
                  key={rule.id}
                  direction="row"
                  spacing={1}
                  alignItems="center"
                  sx={{ py: 0.5 }}
                >
                  <Checkbox
                    size="small"
                    checked={!disabledRuleIds.has(rule.id)}
                    onChange={(event) => toggleRule(rule.id, event.target.checked)}
                    disabled={loading}
                  />
                  <Chip size="small" label={index + 1} sx={{ width: 32, flexShrink: 0 }} />
                  <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                    <Typography
                      variant="body2"
                      sx={{
                        color: disabledRuleIds.has(rule.id) ? 'text.disabled' : 'text.primary',
                        textDecoration: disabledRuleIds.has(rule.id) ? 'line-through' : 'none',
                      }}
                    >
                      {rule.label}
                    </Typography>
                  </Box>
                  <Chip size="small" variant="outlined" label={operationLabel(rule.operation)} />
                </Stack>
              ))}
            </Stack>
          </Box>
        </Stack>
      </Paper>

      {!result && sessionBackup && (
        <Alert
          severity="info"
          action={
            <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
              <Button color="inherit" size="small" variant="outlined" onClick={handleRestoreBackup} disabled={downloading}>
                Restore Session
              </Button>
              <Button
                color="inherit"
                size="small"
                variant="contained"
                startIcon={<DownloadIcon />}
                onClick={handleDownloadBackupExcel}
                disabled={downloading}
              >
                Download Last Changes Excel
              </Button>
              <Button color="inherit" size="small" onClick={handleDismissBackup} disabled={downloading}>
                Dismiss
              </Button>
            </Stack>
          }
        >
          Saved session found for <strong>{sessionBackup.result.filename}</strong> (
          {new Date(sessionBackup.savedAt).toLocaleString()}).
        </Alert>
      )}

      {result && (
        <Paper variant="outlined" sx={{ borderRadius: 1, overflow: 'hidden' }}>
          <Box sx={{ p: 2 }}>
            <Stack
              direction={{ xs: 'column', md: 'row' }}
              spacing={1}
              alignItems={{ md: 'center' }}
              justifyContent="space-between"
            >
              <Stack direction={{ xs: 'column', md: 'row' }} spacing={1} alignItems={{ md: 'center' }} useFlexGap sx={{ flexWrap: 'wrap' }}>
                <Chip label={`File: ${result.filename}`} />
                <Chip label={`Type: ${result.validation_type === 'new' ? 'New' : 'Renew'}`} />
                <Chip color="success" label={`Valid: ${result.summary.valid_rows}`} />
                <Chip color={openErrorCount > 0 ? 'error' : 'success'} label={`Open Errors: ${openErrorCount}`} />
                <Chip color={resolvedErrorCount > 0 ? 'primary' : 'default'} label={`Resolved: ${resolvedErrorCount}`} />
                <Chip label={`Columns: ${result.columns.length}`} />
              </Stack>
              <Button
                variant="outlined"
                startIcon={<DownloadIcon />}
                onClick={handleDownloadEditedExcel}
                disabled={downloading || result.rows.length === 0}
                sx={{ flexShrink: 0, whiteSpace: 'nowrap' }}
              >
                {downloading ? 'Preparing...' : 'Download Edited Excel'}
              </Button>
            </Stack>
            <Stack direction="row" spacing={1} sx={{ mt: 1, flexWrap: 'wrap' }}>
              {result.summary.rules.map((rule) => (
                <Chip key={rule.id} size="small" variant="outlined" label={operationLabel(rule.operation)} />
              ))}
            </Stack>
          </Box>

          <TableContainer sx={{ maxHeight: 620, overflow: 'auto' }}>
            <Table stickyHeader size="small" sx={{ minWidth: Math.max(960, result.columns.length * 150 + 420) }}>
              <TableHead>
                <TableRow>
                  <TableCell sx={{ minWidth: 88 }}>Row</TableCell>
                  {result.columns.map((column) => (
                    <TableCell key={column} sx={{ minWidth: 150 }}>
                      {column}
                    </TableCell>
                  ))}
                  <TableCell
                    sx={{
                      ...stickyErrorCellSx,
                      bgcolor: 'background.paper',
                      zIndex: 4,
                      fontWeight: 600,
                    }}
                  >
                    Error
                  </TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {result.rows.map((row) => {
                  const isResolved = resolvedRows.has(row.row_number);
                  const hasOpenError = row.has_error && !isResolved;
                  return (
                    <TableRow
                      key={row.row_number}
                      hover
                      sx={{
                        bgcolor: hasOpenError ? '#fff1f0' : isResolved ? '#edf7ed' : undefined,
                        '&:hover': {
                          bgcolor: hasOpenError ? '#ffdedb' : isResolved ? '#dff0df' : undefined,
                        },
                      }}
                    >
                      <TableCell>{row.row_number}</TableCell>
                      {result.columns.map((column) => {
                        const isEditing =
                          hasOpenError && editingCell?.rowNumber === row.row_number && editingCell?.column === column;
                        return (
                          <TableCell
                            key={column}
                            onDoubleClick={() => {
                              if (hasOpenError && !isEditing) {
                                startEditingCell(row.row_number, column, row.values[column]);
                              }
                            }}
                            title={hasOpenError && !isEditing ? 'Double-click to edit' : undefined}
                            sx={hasOpenError && !isEditing ? { cursor: 'pointer' } : undefined}
                          >
                            {isEditing ? (
                              <Stack direction="row" spacing={0.5} alignItems="center">
                                <TextField
                                  size="small"
                                  autoFocus
                                  value={editingValue}
                                  onChange={(event) => setEditingValue(event.target.value)}
                                  onKeyDown={(event) => {
                                    if (event.key === 'Enter') {
                                      event.preventDefault();
                                      saveEditingCell();
                                    } else if (event.key === 'Escape') {
                                      event.preventDefault();
                                      cancelEditingCell();
                                    }
                                  }}
                                  sx={{ minWidth: 120 }}
                                />
                                <IconButton
                                  size="small"
                                  color="success"
                                  aria-label="Save cell value"
                                  onClick={saveEditingCell}
                                >
                                  <CheckIcon fontSize="small" />
                                </IconButton>
                                <IconButton
                                  size="small"
                                  color="error"
                                  aria-label="Cancel cell edit"
                                  onClick={cancelEditingCell}
                                >
                                  <CloseIcon fontSize="small" />
                                </IconButton>
                              </Stack>
                            ) : (
                              displayValue(row.values[column])
                            )}
                          </TableCell>
                        );
                      })}
                      <TableCell
                        sx={{
                          ...stickyErrorCellSx,
                          bgcolor: hasOpenError ? '#fff1f0' : isResolved ? '#edf7ed' : 'background.paper',
                          zIndex: 2,
                        }}
                      >
                        <Stack spacing={1}>
                          <Stack direction="row" spacing={1} alignItems="center">
                            {row.has_error ? (
                              <Chip
                                size="small"
                                color={isResolved ? 'success' : 'error'}
                                icon={isResolved ? <CheckCircleIcon /> : <ErrorOutlineIcon />}
                                label={isResolved ? 'Resolved' : 'Error'}
                              />
                            ) : (
                              <Chip size="small" color="success" icon={<CheckCircleIcon />} label="Valid" />
                            )}
                            {row.has_error && (
                              <Button size="small" variant="outlined" onClick={() => toggleResolved(row.row_number)}>
                                {isResolved ? 'Reopen' : 'Mark Resolved'}
                              </Button>
                            )}
                          </Stack>
                          {row.errors.length > 0 && (
                            <Stack spacing={0.5}>
                              {row.errors.map((validationError) => (
                                <Box key={`${row.row_number}-${validationError.rule_id}`}>
                                  <Typography variant="caption" color="text.secondary">
                                    {validationError.field}
                                  </Typography>
                                  <Typography variant="body2" sx={{ whiteSpace: 'normal' }}>
                                    {validationError.message}
                                  </Typography>
                                </Box>
                              ))}
                            </Stack>
                          )}
                        </Stack>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </TableContainer>
        </Paper>
      )}
    </Stack>
  );
}
