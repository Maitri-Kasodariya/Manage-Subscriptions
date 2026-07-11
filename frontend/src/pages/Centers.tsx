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
import { getApiErrorMessage, getCenters } from '../services/api';
import type { Center } from '../types/api';

type FilterCondition = 'AND' | 'OR';
type FilterOperator = 'contains' | 'equals' | 'starts_with' | 'ends_with' | 'fuzzy';
type FilterField =
  | 'Center'
  | 'Remarks3'
  | 'DeliveredAt'
  | 'DeliveredFrom'
  | 'Transport'
  | 'CoordinatorName'
  | 'CoordinatorMobNo'
  | 'CoordinatorEmail';

type CenterColumn =
  | 'Center'
  | 'Remarks3'
  | 'DeliveredAt'
  | 'DeliveredFrom'
  | 'Transport'
  | 'CoordinatorName'
  | 'CoordinatorMobNo'
  | 'CoordinatorEmail';

type CenterFilter = {
  id: number;
  condition: FilterCondition;
  field: FilterField;
  operator: FilterOperator;
  value: string;
  threshold: number;
};

const filterFields: Array<{ value: FilterField; label: string }> = [
  { value: 'Center', label: 'Center' },
  { value: 'Remarks3', label: 'Remarks3' },
  { value: 'DeliveredAt', label: 'DeliveredAt' },
  { value: 'DeliveredFrom', label: 'DeliveredFrom' },
  { value: 'Transport', label: 'Transport' },
  { value: 'CoordinatorName', label: 'CoordinatorName' },
  { value: 'CoordinatorMobNo', label: 'CoordinatorMobNo' },
  { value: 'CoordinatorEmail', label: 'CoordinatorEmail' },
];

const operators: Array<{ value: FilterOperator; label: string }> = [
  { value: 'contains', label: 'Contains' },
  { value: 'equals', label: 'Equals' },
  { value: 'starts_with', label: 'Starts with' },
  { value: 'ends_with', label: 'Ends with' },
  { value: 'fuzzy', label: 'Fuzzy match' },
];

const pageSizeOptions = [20, 50, 100];

const columnOptions: Array<{ value: CenterColumn; label: string }> = [
  { value: 'Center', label: 'Center' },
  { value: 'Remarks3', label: 'Remarks' },
  { value: 'DeliveredAt', label: 'Delivered At' },
  { value: 'DeliveredFrom', label: 'Delivered From' },
  { value: 'Transport', label: 'Transport' },
  { value: 'CoordinatorName', label: 'Coordinator Name' },
  { value: 'CoordinatorMobNo', label: 'Coordinator Mobile' },
  { value: 'CoordinatorEmail', label: 'Coordinator Email' },
];

const defaultSelectedColumns: CenterColumn[] = [
  'Center',
  'DeliveredAt',
  'DeliveredFrom',
  'Transport',
  'CoordinatorName',
];

function createFilter(id: number): CenterFilter {
  return {
    id,
    condition: 'AND',
    field: 'Center',
    operator: 'contains',
    value: '',
    threshold: 50,
  };
}

export default function Centers() {
  const [filters, setFilters] = useState<CenterFilter[]>([createFilter(1)]);
  const [centers, setCenters] = useState<Center[]>([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [limit, setLimit] = useState<number | null>(20);
  const [selectedColumns, setSelectedColumns] = useState<CenterColumn[]>(defaultSelectedColumns);
  const [draftColumns, setDraftColumns] = useState<CenterColumn[]>(defaultSelectedColumns);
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

  function updateFilter(id: number, patch: Partial<CenterFilter>) {
    setFilters((currentFilters) =>
      currentFilters.map((filter) => (filter.id === id ? { ...filter, ...patch } : filter)),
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

  function toggleDraftColumn(column: CenterColumn) {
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
    void loadCenters(0, nextColumns);
  }

  async function loadCenters(nextSkip = skip, columnsToLoad = selectedColumns) {
    setLoading(true);
    setError(null);

    try {
      const apiColumns = Array.from(new Set([...columnsToLoad, 'Center']));
      const response = await getCenters({
        filters: activeFilters.length > 0 ? JSON.stringify(activeFilters) : undefined,
        columns: apiColumns.join(','),
        skip: nextSkip,
        limit,
      });
      setCenters(response.items);
      setTotal(response.total);
      setSkip(response.skip);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load centers'));
    } finally {
      setLoading(false);
    }
  }

  function handleSearch() {
    void loadCenters(0);
  }

  function openCreateCenter() {
    window.open(`${window.location.origin}${window.location.pathname}?page=create-center`, '_blank', 'noopener,noreferrer');
  }

  function openEditCenter(id: string) {
    window.open(
      `${window.location.origin}${window.location.pathname}?page=edit-center&id=${encodeURIComponent(id)}`,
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
    void loadCenters(0);
  }, []);

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Centers"
        subtitle={`${total.toLocaleString()} matching centers`}
        actions={
          <Stack direction="row" spacing={1}>
            <Button startIcon={<AddIcon />} variant="outlined" onClick={openCreateCenter}>
              New Center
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
          {filters.map((filter, index) => (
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
                    onChange={(event) => updateFilter(filter.id, { field: event.target.value as FilterField })}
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
                  value={filter.value}
                  onChange={(event) => updateFilter(filter.id, { value: event.target.value })}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') handleSearch();
                  }}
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
          ))}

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
            <Button variant="outlined" onClick={() => loadCenters(skip)} fullWidth>
              Apply
            </Button>
          </Grid>
          <Grid item xs={12} md={5}>
            <Stack direction="row" spacing={1} justifyContent={{ xs: 'flex-start', md: 'flex-end' }}>
              <Button
                variant="outlined"
                disabled={!canGoPrevious}
                onClick={() => loadCenters(Math.max(0, skip - (limit ?? 0)))}
              >
                Previous
              </Button>
              <Button variant="outlined" disabled={!canGoNext} onClick={() => loadCenters(skip + (limit ?? 0))}>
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
        <Box sx={{ maxWidth: '100%', overflowX: 'auto' }}>
          <Table
            size="small"
            sx={{
              minWidth: '100%',
              width: 'max-content',
              '& th, & td': {
                maxWidth: 280,
                minWidth: 140,
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              },
            }}
          >
          <TableHead>
            <TableRow>
              {selectedColumns.map((column) => (
                <TableCell key={column}>{columnOptions.find((option) => option.value === column)?.label}</TableCell>
              ))}
            </TableRow>
          </TableHead>
          <TableBody>
            {centers.map((center, index) => (
              <TableRow key={center.Center ?? index}>
                {selectedColumns.map((column, columnIndex) => {
                  const value = center[column] ?? '';
                  const centerId = center.Center;
                  return (
                    <TableCell key={column}>
                      {columnIndex === 0 && centerId ? (
                        <Link
                          component="button"
                          type="button"
                          underline="hover"
                          onClick={() => openEditCenter(centerId)}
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
            {centers.length === 0 && (
              <TableRow>
                <TableCell colSpan={selectedColumns.length}>
                  <Typography color="text.secondary">No centers found.</Typography>
                </TableCell>
              </TableRow>
            )}
          </TableBody>
          </Table>
        </Box>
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
