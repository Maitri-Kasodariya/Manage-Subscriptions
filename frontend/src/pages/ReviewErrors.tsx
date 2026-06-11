import CheckIcon from '@mui/icons-material/Check';
import ErrorOutlineIcon from '@mui/icons-material/ErrorOutline';
import NewReleasesIcon from '@mui/icons-material/NewReleases';
import {
  Alert,
  Box,
  Button,
  Chip,
  FormControl,
  Grid,
  InputLabel,
  MenuItem,
  Pagination,
  Paper,
  Select,
  Stack,
  Tab,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Tabs,
  TextField,
  Typography,
  type SelectChangeEvent,
} from '@mui/material';
import { useEffect, useMemo, useState } from 'react';
import PageHeader from '../components/PageHeader';
import { checkSubscriptionExists, commitImportRows } from '../services/api';
import { getLatestImportValidation } from '../services/importValidationStore';
import type {
  ImportCommitResponse,
  ImportValidationResponse,
  ImportValidationRow,
  ImportValidationRowStatus,
} from '../types/api';

type ReviewTab = 'review' | 'new' | 'renewal' | 'checks';
type RowData = Record<string, string | number | boolean | null>;
type RowState = Record<number, { status: ImportValidationRowStatus; cleaned_data: RowData }>;
const pageSizeOptions = [5, 20, 50, 100];

function readLatestValidation(): ImportValidationResponse | null {
  const validation = getLatestImportValidation();
  if (!validation) return null;

  try {
    const parsedValidation = validation as Partial<ImportValidationResponse>;
    if (!Array.isArray(parsedValidation.rows)) return null;

    return {
      filename: parsedValidation.filename ?? 'Uploaded Excel',
      mapping: parsedValidation.mapping ?? {},
      summary: {
        total_rows: parsedValidation.summary?.total_rows ?? parsedValidation.rows.length,
        review_required_rows: parsedValidation.summary?.review_required_rows ?? 0,
        new_rows: parsedValidation.summary?.new_rows ?? 0,
        renewal_rows: parsedValidation.summary?.renewal_rows ?? 0,
      },
      rows: parsedValidation.rows.map((row, index) => ({
        row_number: row.row_number ?? index + 2,
        status: row.status ?? 'Review Required',
        original_data: row.original_data ?? {},
        cleaned_data: row.cleaned_data ?? {},
        errors: Array.isArray(row.errors) ? row.errors : [],
        observations: Array.isArray(row.observations) ? row.observations : [],
      })),
      checks_followed: Array.isArray(parsedValidation.checks_followed) ? parsedValidation.checks_followed : [],
    };
  } catch {
    return null;
  }
}

function initialRowState(validation: ImportValidationResponse): RowState {
  return Object.fromEntries(
    validation.rows.map((row) => [
      row.row_number,
      {
        status: row.status,
        cleaned_data: { ...row.cleaned_data },
      },
    ]),
  );
}

function rowTitle(row: ImportValidationRow, rowState?: RowState[number]) {
  const data = rowState?.cleaned_data ?? row.cleaned_data;
  const name = [data.FName, data.MName, data.LName].filter(Boolean).join(' ');
  return name || String(data.Subscription_No ?? `Row ${row.row_number}`);
}

function rowsForTab(rows: ImportValidationRow[], rowState: RowState, tab: ReviewTab) {
  if (tab === 'review') return rows.filter((row) => rowState[row.row_number]?.status === 'Review Required');
  if (tab === 'new') return rows.filter((row) => rowState[row.row_number]?.status === 'New');
  if (tab === 'renewal') return rows.filter((row) => rowState[row.row_number]?.status === 'Renewal');
  return [];
}

export default function ReviewErrors() {
  const [validation, setValidation] = useState<ImportValidationResponse | null>(null);
  const [rowState, setRowState] = useState<RowState>({});
  const [activeTab, setActiveTab] = useState<ReviewTab>('review');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(5);
  const [committing, setCommitting] = useState(false);
  const [commitResult, setCommitResult] = useState<ImportCommitResponse | null>(null);
  const [commitError, setCommitError] = useState<string | null>(null);
  const [commitFailures, setCommitFailures] = useState<Record<number, string>>({});
  const [reviewNameSearch, setReviewNameSearch] = useState('');

  useEffect(() => {
    const latestValidation = readLatestValidation();
    setValidation(latestValidation);
    setRowState(latestValidation ? initialRowState(latestValidation) : {});
  }, []);

  const rows = validation?.rows ?? [];
  const tabCounts = useMemo(
    () => ({
      review: rowsForTab(rows, rowState, 'review').length,
      new: rowsForTab(rows, rowState, 'new').length,
      renewal: rowsForTab(rows, rowState, 'renewal').length,
    }),
    [rowState, rows],
  );
  const visibleRows = useMemo(() => {
    const tabRows = rowsForTab(rows, rowState, activeTab);
    if (activeTab !== 'review' || !reviewNameSearch.trim()) return tabRows;

    const search = reviewNameSearch.trim().toLowerCase();
    return tabRows.filter((row) => {
      const data = rowState[row.row_number]?.cleaned_data ?? row.cleaned_data;
      const fullName = [data.FName, data.MName, data.LName].filter(Boolean).join(' ').toLowerCase();
      return fullName.includes(search);
    });
  }, [activeTab, reviewNameSearch, rowState, rows]);
  const pageCount = Math.max(1, Math.ceil(visibleRows.length / pageSize));
  const paginatedRows = useMemo(
    () => visibleRows.slice((page - 1) * pageSize, page * pageSize),
    [page, pageSize, visibleRows],
  );

  useEffect(() => {
    if (page > pageCount) setPage(pageCount);
  }, [page, pageCount]);

  function handleTabChange(value: ReviewTab) {
    setActiveTab(value);
    setPage(1);
  }

  function handleReviewNameSearch(value: string) {
    setReviewNameSearch(value);
    setPage(1);
  }

  function handlePageSizeChange(event: SelectChangeEvent<string>) {
    setPageSize(Number(event.target.value));
    setPage(1);
  }

  function setRowStatus(row: ImportValidationRow, status: ImportValidationRowStatus) {
    setCommitFailures((currentFailures) => {
      const nextFailures = { ...currentFailures };
      delete nextFailures[row.row_number];
      return nextFailures;
    });
    setCommitResult(null);

    setRowState((currentState) => ({
      ...currentState,
      [row.row_number]: {
        status,
        cleaned_data: currentState[row.row_number]?.cleaned_data ?? { ...row.cleaned_data },
      },
    }));
  }

  async function markRowAsRenewal(row: ImportValidationRow) {
    const cleanedData = rowState[row.row_number]?.cleaned_data ?? row.cleaned_data;
    const subscriptionNo = cleanedData.Subscription_No;

    if (subscriptionNo === null || subscriptionNo === undefined || String(subscriptionNo).trim() === '') {
      setCommitFailures((currentFailures) => ({
        ...currentFailures,
        [row.row_number]: 'Subscription_No is required before marking row as Renewal',
      }));
      return;
    }

    try {
      const response = await checkSubscriptionExists(String(subscriptionNo).trim());
      if (!response.exists) {
        setCommitFailures((currentFailures) => ({
          ...currentFailures,
          [row.row_number]: `Subscription_No ${subscriptionNo} does not exist in database, so this row cannot be marked as Renewal`,
        }));
        return;
      }

      setRowStatus(row, 'Renewal');
    } catch (err) {
      setCommitFailures((currentFailures) => ({
        ...currentFailures,
        [row.row_number]: err instanceof Error ? err.message : 'Unable to check Subscription_No in database',
      }));
    }
  }

  function updateCleanedValue(row: ImportValidationRow, field: string, value: string) {
    setRowState((currentState) => {
      const currentRow = currentState[row.row_number] ?? {
        status: row.status,
        cleaned_data: { ...row.cleaned_data },
      };

      return {
        ...currentState,
        [row.row_number]: {
          ...currentRow,
          cleaned_data: {
            ...currentRow.cleaned_data,
            [field]: value,
          },
        },
      };
    });
    setCommitFailures((currentFailures) => {
      const nextFailures = { ...currentFailures };
      delete nextFailures[row.row_number];
      return nextFailures;
    });
    setCommitResult(null);
  }

  async function handleCommit() {
    const commitRows = rows
      .map((row) => {
        const state = rowState[row.row_number];
        return {
          row_number: row.row_number,
          status: state?.status,
          values: state?.cleaned_data ?? row.cleaned_data,
        };
      })
      .filter((row): row is { row_number: number; status: 'New' | 'Renewal'; values: RowData } =>
        row.status === 'New' || row.status === 'Renewal',
      );

    if (commitRows.length === 0) {
      setCommitError('No New or Renewal rows are ready to commit.');
      setCommitResult(null);
      return;
    }

    setCommitting(true);
    setCommitError(null);
    setCommitResult(null);
    setCommitFailures({});

    try {
      const response = await commitImportRows(commitRows);
      setCommitResult(response);
      setCommitFailures(
        Object.fromEntries(
          response.results
            .filter((result) => result.status === 'failed' && result.row_number !== null)
            .map((result) => [result.row_number as number, result.error ?? 'Commit failed']),
        ),
      );
    } catch (err) {
      setCommitError(err instanceof Error ? err.message : 'Unable to commit import rows');
    } finally {
      setCommitting(false);
    }
  }

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Review Errors"
        subtitle={validation ? `${validation.filename} validation result` : 'Validate an Excel file to review rows.'}
      />

      {!validation && (
        <Paper variant="outlined" sx={{ p: 3, borderRadius: 1 }}>
          <Alert severity="info" icon={<ErrorOutlineIcon />}>
            Validate an Excel file from Import Excel first.
          </Alert>
        </Paper>
      )}

      {validation && (
        <>
          <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
            <Stack direction={{ xs: 'column', md: 'row' }} spacing={1} alignItems={{ md: 'center' }}>
              <Typography variant="h6" sx={{ flexGrow: 1 }}>
                Summary
              </Typography>
              <Chip label={`${validation.summary.total_rows} total`} variant="outlined" />
              <Chip label={`${tabCounts.review} review required`} color="warning" variant="outlined" />
              <Chip label={`${tabCounts.new} new`} color="success" variant="outlined" />
              <Chip label={`${tabCounts.renewal} renewal`} color="primary" variant="outlined" />
              <Button
                variant="contained"
                onClick={handleCommit}
                disabled={committing || tabCounts.new + tabCounts.renewal === 0}
              >
                {committing ? 'Committing...' : 'Commit New/Renewal'}
              </Button>
            </Stack>
          </Paper>

          {commitResult && (
            <Alert severity={commitResult.summary.failed_count > 0 ? 'warning' : 'success'}>
              Commit complete: {commitResult.summary.success_count} succeeded, {commitResult.summary.failed_count} failed.
              Failed rows remain in New/Renewal with their error messages.
            </Alert>
          )}
          {commitError && <Alert severity="error">{commitError}</Alert>}

          <Paper variant="outlined" sx={{ borderRadius: 1, overflow: 'hidden' }}>
            <Tabs value={activeTab} onChange={(_, value: ReviewTab) => handleTabChange(value)}>
              <Tab value="review" icon={<ErrorOutlineIcon />} iconPosition="start" label="Review Required" />
              <Tab value="new" icon={<CheckIcon />} iconPosition="start" label="New" />
              <Tab value="renewal" icon={<NewReleasesIcon />} iconPosition="start" label="Renewal" />
              <Tab value="checks" icon={<CheckIcon />} iconPosition="start" label="Checks Followed" />
            </Tabs>
          </Paper>

          {activeTab === 'review' && (
            <Paper variant="outlined" sx={{ p: 1.5, borderRadius: 1 }}>
              <TextField
                label="Search by full name"
                size="small"
                value={reviewNameSearch}
                onChange={(event) => handleReviewNameSearch(event.target.value)}
                fullWidth
              />
            </Paper>
          )}

          {activeTab === 'checks' ? (
            <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
              <Stack spacing={1}>
                {validation.checks_followed.map((check) => (
                  <Alert key={check} severity="info">
                    {check}
                  </Alert>
                ))}
              </Stack>
            </Paper>
          ) : (
            <Stack spacing={2}>
              {visibleRows.length > 0 && (
                <Paper variant="outlined" sx={{ p: 1.5, borderRadius: 1 }}>
                  <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} alignItems={{ sm: 'center' }}>
                    <Typography variant="body2" color="text.secondary" sx={{ flexGrow: 1 }}>
                      Showing {(page - 1) * pageSize + 1}-{Math.min(page * pageSize, visibleRows.length)} of{' '}
                      {visibleRows.length} rows
                    </Typography>
                    <FormControl size="small" sx={{ minWidth: 140 }}>
                      <InputLabel>Rows per page</InputLabel>
                      <Select label="Rows per page" value={String(pageSize)} onChange={handlePageSizeChange}>
                        {pageSizeOptions.map((option) => (
                          <MenuItem key={option} value={String(option)}>
                            {option}
                          </MenuItem>
                        ))}
                      </Select>
                    </FormControl>
                    <Pagination count={pageCount} page={page} onChange={(_, value) => setPage(value)} />
                  </Stack>
                </Paper>
              )}

              {paginatedRows.map((row) => (
                <ReviewRow
                  key={row.row_number}
                  row={row}
                  rowState={rowState[row.row_number]}
                  activeTab={activeTab}
                  onEdit={(field, value) => updateCleanedValue(row, field, value)}
                  onMarkNew={() => setRowStatus(row, 'New')}
                  onMarkRenewal={() => markRowAsRenewal(row)}
                  onMoveToReview={() => setRowStatus(row, 'Review Required')}
                  commitFailure={commitFailures[row.row_number]}
                />
              ))}
              {visibleRows.length === 0 && (
                <Paper variant="outlined" sx={{ p: 3, borderRadius: 1 }}>
                  <Typography color="text.secondary">No rows in this tab.</Typography>
                </Paper>
              )}
            </Stack>
          )}
        </>
      )}
    </Stack>
  );
}

function ReviewRow({
  row,
  rowState,
  activeTab,
  onEdit,
  onMarkNew,
  onMarkRenewal,
  onMoveToReview,
  commitFailure,
}: {
  row: ImportValidationRow;
  rowState?: RowState[number];
  activeTab: ReviewTab;
  onEdit: (field: string, value: string) => void;
  onMarkNew: () => void;
  onMarkRenewal: () => void;
  onMoveToReview: () => void;
  commitFailure?: string;
}) {
  const cleanedData = rowState?.cleaned_data ?? row.cleaned_data;
  const displayFields = Object.keys(cleanedData);
  const isFinalTab = activeTab === 'new' || activeTab === 'renewal';

  return (
    <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
      <Stack spacing={2}>
        <Stack direction={{ xs: 'column', md: 'row' }} spacing={1} alignItems={{ md: 'center' }}>
          <Box sx={{ flexGrow: 1 }}>
            <Typography variant="h6">
              Row {row.row_number}: {rowTitle(row, rowState)}
            </Typography>
          </Box>
          <Chip
            label={rowState?.status ?? row.status}
            color={(rowState?.status ?? row.status) === 'Review Required' ? 'warning' : 'primary'}
            variant="outlined"
          />
        </Stack>

        {(row.errors.length > 0 || row.observations.length > 0) && (
          <Stack spacing={1}>
            {row.errors.map((error) => (
              <Alert key={error} severity="error">
                {error}
              </Alert>
            ))}
            {row.observations.map((observation) => (
              <Alert key={observation} severity="warning">
                {observation}
              </Alert>
            ))}
          </Stack>
        )}

        {commitFailure && <Alert severity="error">{commitFailure}</Alert>}

        {isFinalTab ? (
          <Box>
            <Typography variant="subtitle2" sx={{ mb: 1 }}>
              Final Values
            </Typography>
            <CompactDataTable data={cleanedData} />
          </Box>
        ) : (
          <Grid container spacing={2}>
            <Grid item xs={12} md={6}>
              <Typography variant="subtitle2" sx={{ mb: 1 }}>
                Original Excel Values
              </Typography>
              <CompactDataTable data={row.original_data} />
            </Grid>
            <Grid item xs={12} md={6}>
              <Typography variant="subtitle2" sx={{ mb: 1 }}>
                Edit Values
              </Typography>
              <Grid container spacing={1}>
                {displayFields.map((field) => (
                  <Grid item xs={12} sm={6} key={field}>
                    <TextField
                      label={field}
                      size="small"
                      value={cleanedData[field] ?? ''}
                      onChange={(event) => onEdit(field, event.target.value)}
                      fullWidth
                    />
                  </Grid>
                ))}
              </Grid>
            </Grid>
          </Grid>
        )}

        {activeTab === 'review' && (
          <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap">
            <Button variant="outlined" onClick={onMarkNew}>
              Mark as New
            </Button>
            <Button variant="outlined" onClick={onMarkRenewal}>
              Mark as Renewal
            </Button>
          </Stack>
        )}

        {isFinalTab && (
          <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap">
            <Button variant="outlined" onClick={onMoveToReview}>
              Move back to Review Required
            </Button>
          </Stack>
        )}
      </Stack>
    </Paper>
  );
}

function CompactDataTable({ data }: { data: Record<string, string | number | boolean | null> }) {
  const entries = Object.entries(data).filter(([, value]) => value !== null && value !== '');

  return (
    <TableContainer sx={{ maxHeight: 300, border: 1, borderColor: 'divider', borderRadius: 1 }}>
      <Table size="small" stickyHeader>
        <TableHead>
          <TableRow>
            <TableCell>Field</TableCell>
            <TableCell>Value</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {entries.map(([field, value]) => (
            <TableRow key={field}>
              <TableCell>{field}</TableCell>
              <TableCell>{String(value)}</TableCell>
            </TableRow>
          ))}
          {entries.length === 0 && (
            <TableRow>
              <TableCell colSpan={2}>
                <Typography color="text.secondary">No values.</Typography>
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
    </TableContainer>
  );
}
