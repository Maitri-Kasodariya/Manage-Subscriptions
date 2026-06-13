import AddIcon from '@mui/icons-material/Add';
import DeleteIcon from '@mui/icons-material/Delete';
import SearchIcon from '@mui/icons-material/Search';
import SettingsIcon from '@mui/icons-material/Settings';
import {
  Box,
  Button,
  Checkbox,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControl,
  FormControlLabel,
  FormGroup,
  Grid,
  IconButton,
  InputLabel,
  LinearProgress,
  Link,
  MenuItem,
  Paper,
  Select,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
  type SelectChangeEvent,
} from '@mui/material';
import { useEffect, useMemo, useState } from 'react';
import PageHeader from '../components/PageHeader';
import { getApiErrorMessage, getSubscriptions } from '../services/api';
import type { Subscription } from '../types/api';

type FilterCondition = 'AND' | 'OR';
type FilterOperator = 'contains' | 'equals' | 'starts_with' | 'ends_with' | 'fuzzy' | 'before' | 'after';
type FilterField =
  | 'Subscription_No'
  | 'Receipt_No'
  | 'Subscription_Type'
  | 'Language'
  | 'Title'
  | 'FName'
  | 'MName'
  | 'LName'
  | 'Center'
  | 'City'
  | 'State'
  | 'Country'
  | 'Pin'
  | 'MobileNo'
  | 'Sub_StartDate'
  | 'Sub_ExpDate'
  | 'ACC'
  | 'SubStopStatus';

type SubscriptionColumn =
  | 'Subscription_No'
  | 'Receipt_No'
  | 'Subscription_Type'
  | 'Language'
  | 'Title'
  | 'FName'
  | 'MName'
  | 'LName'
  | 'Center'
  | 'City'
  | 'State'
  | 'Country'
  | 'Pin'
  | 'MobileNo'
  | 'Sub_StartDate'
  | 'Sub_ExpDate'
  | 'ACC'
  | 'SubStopStatus';

type SubscriptionFilter = {
  id: number;
  condition: FilterCondition;
  field: FilterField;
  operator: FilterOperator;
  value: string;
  threshold: number;
};

const filterFields: Array<{ value: FilterField; label: string; kind: 'text' | 'date' }> = [
  { value: 'Subscription_No', label: 'Subscription_No', kind: 'text' },
  { value: 'Receipt_No', label: 'Receipt_No', kind: 'text' },
  { value: 'Subscription_Type', label: 'Subscription_Type', kind: 'text' },
  { value: 'Language', label: 'Language', kind: 'text' },
  { value: 'Title', label: 'Title', kind: 'text' },
  { value: 'FName', label: 'FName', kind: 'text' },
  { value: 'MName', label: 'MName', kind: 'text' },
  { value: 'LName', label: 'LName', kind: 'text' },
  { value: 'Center', label: 'Center', kind: 'text' },
  { value: 'City', label: 'City', kind: 'text' },
  { value: 'State', label: 'State', kind: 'text' },
  { value: 'Country', label: 'Country', kind: 'text' },
  { value: 'Pin', label: 'Pin', kind: 'text' },
  { value: 'MobileNo', label: 'MobileNo', kind: 'text' },
  { value: 'Sub_StartDate', label: 'Sub_StartDate', kind: 'date' },
  { value: 'Sub_ExpDate', label: 'Sub_ExpDate', kind: 'date' },
  { value: 'ACC', label: 'ACC', kind: 'text' },
  { value: 'SubStopStatus', label: 'SubStopStatus', kind: 'text' },
];

const textOperators: Array<{ value: FilterOperator; label: string }> = [
  { value: 'contains', label: 'Contains' },
  { value: 'equals', label: 'Equals' },
  { value: 'starts_with', label: 'Starts with' },
  { value: 'ends_with', label: 'Ends with' },
  { value: 'fuzzy', label: 'Fuzzy match' },
];

const dateOperators: Array<{ value: FilterOperator; label: string }> = [
  { value: 'equals', label: 'On' },
  { value: 'before', label: 'On or before' },
  { value: 'after', label: 'On or after' },
];

const pageSizeOptions = [20, 50, 100];

const columnOptions: Array<{ value: SubscriptionColumn; label: string }> = [
  { value: 'Subscription_No', label: 'Subscription' },
  { value: 'Receipt_No', label: 'Receipt' },
  { value: 'Subscription_Type', label: 'Type' },
  { value: 'Language', label: 'Language' },
  { value: 'Title', label: 'Title' },
  { value: 'FName', label: 'First Name' },
  { value: 'MName', label: 'Middle Name' },
  { value: 'LName', label: 'Last Name' },
  { value: 'Center', label: 'Center' },
  { value: 'City', label: 'City' },
  { value: 'State', label: 'State' },
  { value: 'Country', label: 'Country' },
  { value: 'Pin', label: 'PIN' },
  { value: 'MobileNo', label: 'Mobile' },
  { value: 'Sub_StartDate', label: 'Start Date' },
  { value: 'Sub_ExpDate', label: 'Expiry Date' },
  { value: 'ACC', label: 'Account' },
  { value: 'SubStopStatus', label: 'Status' },
];

const defaultSelectedColumns: SubscriptionColumn[] = [
  'Subscription_No',
  'FName',
  'MName',
  'LName',
  'ACC',
  'Center',
  'Language',
  'Subscription_Type',
  'SubStopStatus',
];

function createFilter(id: number): SubscriptionFilter {
  return {
    id,
    condition: 'AND',
    field: 'FName',
    operator: 'contains',
    value: '',
    threshold: 50,
  };
}

export default function Subscriptions() {
  const [filters, setFilters] = useState<SubscriptionFilter[]>([createFilter(1)]);
  const [subscriptions, setSubscriptions] = useState<Subscription[]>([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [limit, setLimit] = useState<number | null>(20);
  const [selectedColumns, setSelectedColumns] = useState<SubscriptionColumn[]>(defaultSelectedColumns);
  const [draftColumns, setDraftColumns] = useState<SubscriptionColumn[]>(defaultSelectedColumns);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const currentPage = limit ? Math.floor(skip / limit) + 1 : 1;
  const totalPages = limit ? Math.max(1, Math.ceil(total / limit)) : 1;
  const canGoPrevious = skip > 0 && Boolean(limit);
  const canGoNext = Boolean(limit) && skip + (limit ?? 0) < total;

  const activeFilters = useMemo(
    () =>
      filters
        .filter((filter) => filter.value.trim())
        .map((filter, index) => ({
          condition: index === 0 ? 'AND' : filter.condition,
          field: filter.field,
          operator: filter.operator,
          value: filter.value.trim(),
          threshold: filter.operator === 'fuzzy' ? filter.threshold : undefined,
        })),
    [filters],
  );

  function updateFilter(id: number, patch: Partial<SubscriptionFilter>) {
    setFilters((currentFilters) =>
      currentFilters.map((filter) => {
        if (filter.id !== id) return filter;

        const nextFilter = { ...filter, ...patch };
        const field = filterFields.find((item) => item.value === nextFilter.field);
        const allowedOperators = field?.kind === 'date' ? dateOperators : textOperators;

        if (!allowedOperators.some((operator) => operator.value === nextFilter.operator)) {
          nextFilter.operator = allowedOperators[0].value;
        }

        return nextFilter;
      }),
    );
  }

  function addFilter() {
    setFilters((currentFilters) => [...currentFilters, createFilter(Date.now())]);
  }

  function removeFilter(id: number) {
    setFilters((currentFilters) => {
      if (currentFilters.length === 1) {
        return [createFilter(Date.now())];
      }
      return currentFilters.filter((filter) => filter.id !== id);
    });
  }

  function openColumnSettings() {
    setDraftColumns(selectedColumns);
    setSettingsOpen(true);
  }

  function toggleDraftColumn(column: SubscriptionColumn) {
    setDraftColumns((currentColumns) => {
      if (currentColumns.includes(column)) {
        return currentColumns.filter((currentColumn) => currentColumn !== column);
      }
      return [...currentColumns, column];
    });
  }

  function applyColumnSettings() {
    const nextColumns = draftColumns.length > 0 ? draftColumns : defaultSelectedColumns;
    setSelectedColumns(nextColumns);
    setSettingsOpen(false);
    void loadSubscriptions(0, nextColumns);
  }

  async function loadSubscriptions(nextSkip = skip, columnsToLoad = selectedColumns) {
    setLoading(true);
    setError(null);

    try {
      const apiColumns = Array.from(new Set([...columnsToLoad, 'Subscription_No']));
      const response = await getSubscriptions({
        filters: activeFilters.length > 0 ? JSON.stringify(activeFilters) : undefined,
        columns: apiColumns.join(','),
        skip: nextSkip,
        limit,
      });
      setSubscriptions(response.items);
      setTotal(response.total);
      setSkip(response.skip);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load subscriptions'));
    } finally {
      setLoading(false);
    }
  }

  function handleSearch() {
    void loadSubscriptions(0);
  }

  function openCreateSubscription() {
    window.open(
      `${window.location.origin}${window.location.pathname}?page=create-subscription`,
      '_blank',
      'noopener,noreferrer',
    );
  }

  function openEditSubscription(id: string) {
    window.open(
      `${window.location.origin}${window.location.pathname}?page=edit-subscription&id=${encodeURIComponent(id)}`,
      '_blank',
      'noopener,noreferrer',
    );
  }

  function handlePageSizeChange(event: SelectChangeEvent<string>) {
    const value = event.target.value;
    setSkip(0);
    setLimit(value === 'all' ? null : Number(value));
  }

  useEffect(() => {
    void loadSubscriptions(0);
  }, []);

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Subscriptions"
        subtitle={`${total.toLocaleString()} matching subscriptions`}
        actions={
          <Stack direction="row" spacing={1}>
            <Button startIcon={<AddIcon />} variant="outlined" onClick={openCreateSubscription}>
              New Subscription
            </Button>
            <IconButton aria-label="Column settings" onClick={openColumnSettings}>
              <SettingsIcon />
            </IconButton>
            <Button startIcon={<SearchIcon />} variant="contained" onClick={handleSearch}>
              Search
            </Button>
          </Stack>
        }
      />

      <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
        <Stack spacing={1.5}>
          {filters.map((filter, index) => {
            const selectedField = filterFields.find((field) => field.value === filter.field);
            const operators = selectedField?.kind === 'date' ? dateOperators : textOperators;

            return (
              <Grid container spacing={1.5} key={filter.id} alignItems="center">
                <Grid item xs={12} md={1.5}>
                  <FormControl size="small" fullWidth disabled={index === 0}>
                    <InputLabel>Logic</InputLabel>
                    <Select
                      label="Logic"
                      value={filter.condition}
                      onChange={(event) =>
                        updateFilter(filter.id, { condition: event.target.value as FilterCondition })
                      }
                    >
                      <MenuItem value="AND">AND</MenuItem>
                      <MenuItem value="OR">OR</MenuItem>
                    </Select>
                  </FormControl>
                </Grid>
                <Grid item xs={12} md={3}>
                  <FormControl size="small" fullWidth>
                    <InputLabel>Field</InputLabel>
                    <Select
                      label="Field"
                      value={filter.field}
                      onChange={(event) =>
                        updateFilter(filter.id, { field: event.target.value as FilterField })
                      }
                    >
                      {filterFields.map((field) => (
                        <MenuItem key={field.value} value={field.value}>
                          {field.label}
                        </MenuItem>
                      ))}
                    </Select>
                  </FormControl>
                </Grid>
                <Grid item xs={12} md={2.25}>
                  <FormControl size="small" fullWidth>
                    <InputLabel>Operator</InputLabel>
                    <Select
                      label="Operator"
                      value={filter.operator}
                      onChange={(event) =>
                        updateFilter(filter.id, { operator: event.target.value as FilterOperator })
                      }
                    >
                      {operators.map((operator) => (
                        <MenuItem key={operator.value} value={operator.value}>
                          {operator.label}
                        </MenuItem>
                      ))}
                    </Select>
                  </FormControl>
                </Grid>
                <Grid item xs={12} md={filter.operator === 'fuzzy' ? 2.75 : 4.25}>
                  <TextField
                    label="Value"
                    size="small"
                    type={selectedField?.kind === 'date' ? 'date' : 'text'}
                    value={filter.value}
                    onChange={(event) => updateFilter(filter.id, { value: event.target.value })}
                    onKeyDown={(event) => {
                      if (event.key === 'Enter') handleSearch();
                    }}
                    InputLabelProps={selectedField?.kind === 'date' ? { shrink: true } : undefined}
                    fullWidth
                  />
                </Grid>
                {filter.operator === 'fuzzy' && (
                  <Grid item xs={12} md={1.5}>
                    <TextField
                      label="Match %"
                      size="small"
                      type="number"
                      value={filter.threshold}
                      inputProps={{ min: 0, max: 100, step: 1 }}
                      onChange={(event) =>
                        updateFilter(filter.id, {
                          threshold: Math.min(100, Math.max(0, Number(event.target.value))),
                        })
                      }
                      onKeyDown={(event) => {
                        if (event.key === 'Enter') handleSearch();
                      }}
                      fullWidth
                    />
                  </Grid>
                )}
                <Grid item xs={12} md={1}>
                  <IconButton aria-label="Remove filter" onClick={() => removeFilter(filter.id)}>
                    <DeleteIcon />
                  </IconButton>
                </Grid>
              </Grid>
            );
          })}

          <Box>
            <Button startIcon={<AddIcon />} onClick={addFilter}>
              Add Filter
            </Button>
          </Box>
        </Stack>
      </Paper>

      <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
        <Grid container spacing={1.5} alignItems="center">
          <Grid item xs={12} sm={4} md={2.5}>
            <FormControl size="small" fullWidth>
              <InputLabel>Page size</InputLabel>
              <Select label="Page size" value={limit === null ? 'all' : String(limit)} onChange={handlePageSizeChange}>
                {pageSizeOptions.map((option) => (
                  <MenuItem key={option} value={String(option)}>
                    {option}
                  </MenuItem>
                ))}
                <MenuItem value="all">All records</MenuItem>
              </Select>
            </FormControl>
          </Grid>
          <Grid item xs={12} sm={4} md={2.5}>
            <TextField
              label="Skip"
              size="small"
              type="number"
              value={skip}
              onChange={(event) => setSkip(Math.max(0, Number(event.target.value)))}
              fullWidth
            />
          </Grid>
          <Grid item xs={12} sm={4} md={2}>
            <Button variant="outlined" onClick={() => loadSubscriptions(skip)} fullWidth>
              Apply
            </Button>
          </Grid>
          <Grid item xs={12} md={5}>
            <Stack direction="row" spacing={1} justifyContent={{ xs: 'flex-start', md: 'flex-end' }}>
              <Button
                variant="outlined"
                disabled={!canGoPrevious}
                onClick={() => loadSubscriptions(Math.max(0, skip - (limit ?? 0)))}
              >
                Previous
              </Button>
              <Button variant="outlined" disabled={!canGoNext} onClick={() => loadSubscriptions(skip + (limit ?? 0))}>
                Next
              </Button>
              <Typography sx={{ alignSelf: 'center' }} color="text.secondary">
                Page {currentPage} of {totalPages}
              </Typography>
            </Stack>
          </Grid>
        </Grid>
      </Paper>

      {loading && <LinearProgress />}
      {error && <Typography color="error">{error}</Typography>}

      <Paper variant="outlined" sx={{ borderRadius: 1, overflow: 'hidden' }}>
        <Table size="small">
          <TableHead>
            <TableRow>
              {selectedColumns.map((column) => (
                <TableCell key={column}>{columnOptions.find((option) => option.value === column)?.label}</TableCell>
              ))}
            </TableRow>
          </TableHead>
          <TableBody>
            {subscriptions.map((subscription, index) => (
              <TableRow key={subscription.Subscription_No ?? index}>
                {selectedColumns.map((column, columnIndex) => {
                  const value = subscription[column] ?? '';
                  const subscriptionId = subscription.Subscription_No;
                  return (
                    <TableCell key={column}>
                      {columnIndex === 0 && subscriptionId ? (
                        <Link
                          component="button"
                          type="button"
                          underline="hover"
                          onClick={() => openEditSubscription(subscriptionId)}
                        >
                          {value}
                        </Link>
                      ) : (
                        value
                      )}
                    </TableCell>
                  );
                })}
              </TableRow>
            ))}
            {subscriptions.length === 0 && (
              <TableRow>
                <TableCell colSpan={selectedColumns.length}>
                  <Typography color="text.secondary">No subscriptions found.</Typography>
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </Paper>

      <Dialog open={settingsOpen} onClose={() => setSettingsOpen(false)} fullWidth maxWidth="xs">
        <DialogTitle>Columns</DialogTitle>
        <DialogContent>
          <FormGroup>
            {columnOptions.map((column) => (
              <FormControlLabel
                key={column.value}
                control={
                  <Checkbox
                    checked={draftColumns.includes(column.value)}
                    onChange={() => toggleDraftColumn(column.value)}
                  />
                }
                label={column.label}
              />
            ))}
          </FormGroup>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setSettingsOpen(false)}>Cancel</Button>
          <Button variant="contained" onClick={applyColumnSettings}>
            Apply
          </Button>
        </DialogActions>
      </Dialog>
    </Stack>
  );
}
