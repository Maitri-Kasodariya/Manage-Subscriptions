import CloudUploadIcon from '@mui/icons-material/CloudUpload';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import UploadFileIcon from '@mui/icons-material/UploadFile';
import {
  Accordion,
  AccordionDetails,
  AccordionSummary,
  Alert,
  Box,
  Button,
  Chip,
  FormControl,
  Grid,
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
  Typography,
  type SelectChangeEvent,
} from '@mui/material';
import { useState } from 'react';
import PageHeader from '../components/PageHeader';
import { uploadImportPreview, validateImportRows } from '../services/api';
import { saveLatestImportValidation } from '../services/importValidationStore';
import type { ExcelPreviewResponse } from '../types/api';

type Mapping = Record<string, string>;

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

const requiredFields = [
  'Receipt_No',
  'Subscription_Type',
  'Language',
  'Title',
  'FName',
  'LName',
  'Center',
  'City',
  'State',
  'Country',
  'Pin',
  'Contact_Person',
  'Booked_at_center',
  'Subscription_No_of_year',
  'ACC',
];
const importantFields = [...requiredFields, 'Subscription_No', 'MName', 'Address', 'Sub_StartDate', 'Sub_ExpDate'];

const fieldAliases: Record<string, string[]> = {
  Subscription_No: ['subscription no', 'subscription number', 'sub no', 'sub number', 'id'],
  Receipt_No: ['receipt no', 'receipt number', 'receipt'],
  Subscription_Type: ['subscription type', 'type', 'new renewal', 'new/renewal'],
  Renewal_No: ['renewal no', 'renewal number'],
  Language: ['language', 'lang', 'language type'],
  FName: ['fname', 'first name', 'subscriber name', 'name', 'full name'],
  MName: ['mname', 'middle name'],
  LName: ['lname', 'last name', 'surname'],
  Address: ['address', 'addr'],
  Center: ['center', 'centre', 'center name', 'centre name'],
  City: ['city'],
  State: ['state'],
  Country: ['country'],
  Pin: ['pin', 'pincode', 'postal code', 'zip'],
  Contact_Person: ['contact person', 'contact1', 'contact 1', 'contact no 1', 'contact number 1'],
  PhoneNo: ['phone', 'phone no', 'phone number'],
  MobileNo: ['mobile', 'mobile no', 'mobile number'],
  Sub_StartDate: ['start date', 'subscription start date', 'sub start date', 'from date'],
  Sub_ExpDate: ['expiry date', 'exp date', 'subscription expiry date', 'sub exp date', 'to date'],
  Sub_NoOfCopies: ['copies', 'no of copies', 'number of copies'],
  ACC: ['acc', 'account', 'account no', 'account number'],
  ReceiptDate: ['receipt date'],
  SadhakEmailid: ['email', 'email id', 'sadhak email'],
};

function normalizeName(value: string) {
  return value.toLowerCase().replace(/[^a-z0-9]/g, '');
}

function scoreMatch(field: string, column: string) {
  const normalizedField = normalizeName(field);
  const normalizedColumn = normalizeName(column);
  const aliases = [field, ...(fieldAliases[field] ?? [])].map(normalizeName);

  if (aliases.includes(normalizedColumn)) return 100;
  if (normalizedField === normalizedColumn) return 98;
  if (aliases.some((alias) => alias && normalizedColumn.includes(alias))) return 90;
  if (aliases.some((alias) => alias && alias.includes(normalizedColumn))) return 82;
  if (normalizedColumn.includes(normalizedField) || normalizedField.includes(normalizedColumn)) return 78;
  return 0;
}

function autoMapColumns(columns: string[]) {
  const mapping: Mapping = {};
  const usedColumns = new Set<string>();

  subscriptionFields.forEach((field) => {
    const bestMatch = columns
      .filter((column) => !usedColumns.has(column))
      .map((column) => ({ column, score: scoreMatch(field, column) }))
      .sort((first, second) => second.score - first.score)[0];

    if (bestMatch && bestMatch.score >= 78) {
      mapping[field] = bestMatch.column;
      usedColumns.add(bestMatch.column);
    } else {
      mapping[field] = '';
    }
  });

  return mapping;
}

export default function ImportExcel() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<ExcelPreviewResponse | null>(null);
  const [mapping, setMapping] = useState<Mapping>({});
  const [loading, setLoading] = useState(false);
  const [validating, setValidating] = useState(false);
  const [validationMessage, setValidationMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  function handleFileChange(fileList: FileList | null) {
    const file = fileList?.[0] ?? null;
    setSelectedFile(file);
    setPreview(null);
    setMapping({});
    setValidationMessage(null);
    setError(null);
  }

  async function handlePreview() {
    if (!selectedFile) {
      setError('Choose an Excel file first.');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const response = await uploadImportPreview(selectedFile);
      setPreview(response);
      setMapping(autoMapColumns(response.columns));
      setValidationMessage(null);
    } catch (err) {
      setPreview(null);
      setMapping({});
      setError(err instanceof Error ? err.message : 'Unable to preview Excel file');
    } finally {
      setLoading(false);
    }
  }

  function updateMapping(field: string, event: SelectChangeEvent<string>) {
    setMapping((currentMapping) => ({
      ...currentMapping,
      [field]: event.target.value,
    }));
  }

  async function handleValidate() {
    if (!selectedFile || !preview) {
      setError('Preview an Excel file before validation.');
      return;
    }

    if (missingRequiredFields.length > 0) {
      setError(`Map required fields before validation: ${missingRequiredFields.join(', ')}`);
      return;
    }

    setValidating(true);
    setError(null);
    setValidationMessage(null);

    try {
      const response = await validateImportRows(selectedFile, mapping);
      saveLatestImportValidation(response);
      setValidationMessage(
        `Validation complete: ${response.summary.review_required_rows} review required, ${response.summary.new_rows} new, ${response.summary.renewal_rows} renewal.`,
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to validate Excel rows');
    } finally {
      setValidating(false);
    }
  }

  function openReviewErrors() {
    window.dispatchEvent(new CustomEvent('app:navigate', { detail: 'review-errors' }));
  }

  const mappedCount = Object.values(mapping).filter(Boolean).length;
  const missingRequiredFields = requiredFields.filter((field) => !mapping[field]);
  const orderedFields = [...importantFields, ...subscriptionFields.filter((field) => !importantFields.includes(field))];

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Import Excel"
        subtitle="Preview uploaded Excel files before any database import."
        actions={
          <Stack direction="row" spacing={1}>
            <Button
              startIcon={<CloudUploadIcon />}
              variant="contained"
              onClick={handlePreview}
              disabled={!selectedFile || loading}
            >
              Preview
            </Button>
            {preview && (
              <Button
                variant="outlined"
                onClick={handleValidate}
                disabled={validating || missingRequiredFields.length > 0}
              >
                Validate Rows
              </Button>
            )}
          </Stack>
        }
      />

      <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} alignItems={{ sm: 'center' }}>
          <Button startIcon={<UploadFileIcon />} variant="outlined" component="label">
            Choose Excel File
            <input hidden type="file" accept=".xlsx,.xls" onChange={(event) => handleFileChange(event.target.files)} />
          </Button>
          <Box sx={{ minWidth: 0 }}>
            <Typography variant="body2" color="text.secondary">
              Selected file
            </Typography>
            <Typography sx={{ wordBreak: 'break-word' }}>{selectedFile?.name ?? 'No file selected'}</Typography>
          </Box>
        </Stack>
      </Paper>

      {(loading || validating) && <LinearProgress />}
      {error && <Alert severity="warning">{error}</Alert>}
      {validationMessage && (
        <Alert
          severity="success"
          action={
            <Button color="inherit" size="small" onClick={openReviewErrors}>
              Open Review Errors
            </Button>
          }
        >
          {validationMessage}
        </Alert>
      )}

      {preview && (
        <>
          <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
            <Stack spacing={2}>
              <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} alignItems={{ sm: 'center' }}>
                <Typography variant="h6" sx={{ flexGrow: 1 }}>
                  {preview.filename}
                </Typography>
                <Chip label={`${preview.total_rows.toLocaleString()} total rows`} color="primary" variant="outlined" />
                <Chip label={`${preview.preview_rows.toLocaleString()} preview rows`} variant="outlined" />
              </Stack>
              <Box>
                <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
                  Detected columns
                </Typography>
                <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap">
                  {preview.columns.map((column) => (
                    <Chip key={column} label={column} size="small" />
                  ))}
                </Stack>
              </Box>
            </Stack>
          </Paper>

          <Accordion defaultExpanded disableGutters sx={{ border: 1, borderColor: 'divider', borderRadius: 1 }}>
            <AccordionSummary expandIcon={<ExpandMoreIcon />}>
              <Box sx={{ flexGrow: 1 }}>
                <Typography variant="h6">Column Mapping</Typography>
                <Typography variant="body2" color={missingRequiredFields.length > 0 ? 'error' : 'text.secondary'}>
                  {mappedCount} subscription fields mapped
                  {missingRequiredFields.length > 0
                    ? ` - required missing: ${missingRequiredFields.join(', ')}`
                    : ' - required fields mapped'}
                </Typography>
              </Box>
            </AccordionSummary>
            <AccordionDetails>
              <Grid container spacing={1.5}>
                {orderedFields.map((field) => {
                  const isRequired = requiredFields.includes(field);
                  const isMissing = isRequired && !mapping[field];

                  return (
                    <Grid item xs={12} md={6} lg={4} key={field}>
                      <FormControl size="small" fullWidth required={isRequired} error={isMissing}>
                        <InputLabel>{field}</InputLabel>
                        <Select
                          label={field}
                          value={mapping[field] ?? ''}
                          onChange={(event) => updateMapping(field, event)}
                        >
                          <MenuItem value="">
                            <em>{isRequired ? 'Required' : 'Not mapped'}</em>
                          </MenuItem>
                          {preview.columns.map((column) => (
                            <MenuItem key={`${field}-${column}`} value={column}>
                              {column}
                            </MenuItem>
                          ))}
                        </Select>
                      </FormControl>
                    </Grid>
                  );
                })}
              </Grid>
            </AccordionDetails>
          </Accordion>

          <Paper variant="outlined" sx={{ borderRadius: 1, overflow: 'hidden' }}>
            <Box sx={{ px: 2, py: 1.5 }}>
              <Typography variant="h6">Preview Table</Typography>
            </Box>
            <TableContainer sx={{ maxHeight: 560 }}>
              <Table size="small" stickyHeader>
                <TableHead>
                  <TableRow>
                    {preview.columns.map((column) => (
                      <TableCell key={column}>{column}</TableCell>
                    ))}
                  </TableRow>
                </TableHead>
                <TableBody>
                  {preview.rows.map((row, rowIndex) => (
                    <TableRow key={`${preview.filename}-${rowIndex}`}>
                      {preview.columns.map((column) => (
                        <TableCell key={column}>{row[column] === null ? '' : String(row[column])}</TableCell>
                      ))}
                    </TableRow>
                  ))}
                  {preview.rows.length === 0 && (
                    <TableRow>
                      <TableCell colSpan={Math.max(preview.columns.length, 1)}>
                        <Typography color="text.secondary">No rows found in this file.</Typography>
                      </TableCell>
                    </TableRow>
                  )}
                </TableBody>
              </Table>
            </TableContainer>
          </Paper>
        </>
      )}
    </Stack>
  );
}
