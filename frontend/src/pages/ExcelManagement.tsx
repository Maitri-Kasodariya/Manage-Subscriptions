import DownloadIcon from '@mui/icons-material/Download';
import UploadFileIcon from '@mui/icons-material/UploadFile';
import {
  Alert,
  Box,
  Button,
  Chip,
  LinearProgress,
  Paper,
  Stack,
  Tab,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Tabs,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from '@mui/material';
import { useMemo, useState } from 'react';
import PageHeader from '../components/PageHeader';
import { getApiErrorMessage, segregateNewRenewalExcel } from '../services/api';
import type {
  ExcelDownloadPayload,
  ExcelPreviewRow,
  ExcelSegregationResponse,
  SubscriptionClassification,
  UnclassifiedExcelRow,
} from '../types/api';

type PreviewKind = 'new' | 'renewal' | 'unclassified';

function formatUnclassifiedReason(row: UnclassifiedExcelRow) {
  if (row.reason === 'missing_column') return 'Missing column';
  if (row.reason === 'empty') return 'Empty';
  return `Unrecognized (${displayValue(row.subscription_type)})`;
}

function displayValue(value: unknown) {
  if (value === null || value === undefined || value === '') return '';
  return String(value);
}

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

function PreviewTable({
  columns,
  rows,
  totalRows,
}: {
  columns: string[];
  rows: ExcelPreviewRow[];
  totalRows: number;
}) {
  return (
    <>
      <TableContainer sx={{ maxHeight: 520 }}>
        <Table size="small" stickyHeader>
          <TableHead>
            <TableRow>
              {columns.map((column) => (
                <TableCell key={column}>{column}</TableCell>
              ))}
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map((row, index) => (
              <TableRow key={`${displayValue(row.source_file)}-${displayValue(row.row_number)}-${index}`} hover>
                {columns.map((column) => (
                  <TableCell key={column}>{displayValue(row[column])}</TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
      {totalRows > rows.length && (
        <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
          Showing first {rows.length} rows. The download includes all {totalRows} rows.
        </Typography>
      )}
    </>
  );
}

function UnclassifiedTable({
  rows,
  pendingClassifications,
  loading,
  onChangeClassification,
  onBulkClassify,
  onApply,
}: {
  rows: UnclassifiedExcelRow[];
  pendingClassifications: Record<string, SubscriptionClassification>;
  loading: boolean;
  onChangeClassification: (rowKey: string, value: SubscriptionClassification | null) => void;
  onBulkClassify: (classification: SubscriptionClassification) => void;
  onApply: () => void;
}) {
  const pendingCount = rows.filter((row) => pendingClassifications[row.key]).length;

  return (
    <Stack spacing={1.5}>
      <Stack
        direction={{ xs: 'column', md: 'row' }}
        spacing={1}
        alignItems={{ md: 'center' }}
        justifyContent="space-between"
      >
        <Typography variant="body2" color="text.secondary">
          {rows.length} {rows.length === 1 ? 'record has' : 'records have'} a missing, empty, or unrecognized
          subscription type. Classify each as New or Renewal, or bulk-assign all below.
        </Typography>
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} sx={{ flexShrink: 0 }}>
          <Button
            size="small"
            variant="outlined"
            color="success"
            disabled={loading || rows.length === 0}
            onClick={() => onBulkClassify('new')}
          >
            Classify All as New
          </Button>
          <Button
            size="small"
            variant="outlined"
            color="primary"
            disabled={loading || rows.length === 0}
            onClick={() => onBulkClassify('renewal')}
          >
            Classify All as Renewal
          </Button>
          <Button
            size="small"
            variant="contained"
            disabled={loading || pendingCount === 0}
            onClick={onApply}
          >
            Apply Classification ({pendingCount})
          </Button>
        </Stack>
      </Stack>

      <TableContainer sx={{ maxHeight: 520 }}>
        <Table size="small" stickyHeader>
          <TableHead>
            <TableRow>
              <TableCell>File</TableCell>
              <TableCell align="right">Row</TableCell>
              <TableCell>Reason</TableCell>
              <TableCell>Sub No</TableCell>
              <TableCell>Receipt No</TableCell>
              <TableCell>Name</TableCell>
              <TableCell>Center</TableCell>
              <TableCell>City</TableCell>
              <TableCell>Mobile</TableCell>
              <TableCell align="right">Classify As</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map((row) => (
              <TableRow key={row.key} hover>
                <TableCell>{row.source_file}</TableCell>
                <TableCell align="right">{row.row_number}</TableCell>
                <TableCell>{formatUnclassifiedReason(row)}</TableCell>
                <TableCell>{displayValue(row.subscription_no)}</TableCell>
                <TableCell>{displayValue(row.receipt_no)}</TableCell>
                <TableCell>{displayValue(row.name)}</TableCell>
                <TableCell>{displayValue(row.center)}</TableCell>
                <TableCell>{displayValue(row.city)}</TableCell>
                <TableCell>{displayValue(row.mobile)}</TableCell>
                <TableCell align="right">
                  <ToggleButtonGroup
                    size="small"
                    exclusive
                    value={pendingClassifications[row.key] ?? null}
                    onChange={(_, value: SubscriptionClassification | null) => onChangeClassification(row.key, value)}
                    disabled={loading}
                  >
                    <ToggleButton value="new" color="success">
                      New
                    </ToggleButton>
                    <ToggleButton value="renewal" color="primary">
                      Renewal
                    </ToggleButton>
                  </ToggleButtonGroup>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </Stack>
  );
}

export default function ExcelManagement() {
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [rowClassifications, setRowClassifications] = useState<Record<string, SubscriptionClassification>>({});
  const [pendingClassifications, setPendingClassifications] = useState<Record<string, SubscriptionClassification>>({});
  const [result, setResult] = useState<ExcelSegregationResponse | null>(null);
  const [activePreview, setActivePreview] = useState<PreviewKind>('new');
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const selectedFileLabel = useMemo(() => {
    if (selectedFiles.length === 0) return 'No files selected';
    if (selectedFiles.length === 1) return selectedFiles[0].name;
    return `${selectedFiles.length} files selected`;
  }, [selectedFiles]);

  const preview = activePreview === 'new' || activePreview === 'renewal' ? result?.[activePreview] : undefined;
  const previewColumns = preview?.columns ?? [];

  function resetResultsAndClassifications() {
    setResult(null);
    setMessage(null);
    setError(null);
    setRowClassifications({});
    setPendingClassifications({});
  }

  function handleFileChange(fileList: FileList | null) {
    const incomingFiles = Array.from(fileList ?? []);
    setSelectedFiles((currentFiles) => {
      const fileMap = new Map(currentFiles.map((file) => [`${file.name}-${file.size}-${file.lastModified}`, file]));
      incomingFiles.forEach((file) => {
        fileMap.set(`${file.name}-${file.size}-${file.lastModified}`, file);
      });
      return Array.from(fileMap.values());
    });
    resetResultsAndClassifications();
  }

  function removeSelectedFile(fileToRemove: File) {
    const removeKey = `${fileToRemove.name}-${fileToRemove.size}-${fileToRemove.lastModified}`;
    setSelectedFiles((currentFiles) =>
      currentFiles.filter((file) => `${file.name}-${file.size}-${file.lastModified}` !== removeKey),
    );
    resetResultsAndClassifications();
  }

  function clearSelectedFiles() {
    setSelectedFiles([]);
    resetResultsAndClassifications();
  }

  async function runSegregate(nextRowClassifications: Record<string, SubscriptionClassification>) {
    if (selectedFiles.length === 0) {
      setError('Choose at least one Excel file first.');
      return;
    }

    setLoading(true);
    setError(null);
    setMessage(null);

    try {
      const response = await segregateNewRenewalExcel(selectedFiles, {
        rowClassifications: nextRowClassifications,
      });
      setResult(response);
      setRowClassifications(nextRowClassifications);
      setPendingClassifications({});

      if (response.summary.unclassified_rows > 0 && activePreview !== 'unclassified') {
        if (response.summary.new_rows === 0 && response.summary.renewal_rows === 0) {
          setActivePreview('unclassified');
        }
      } else if (response.summary.unclassified_rows === 0 && activePreview === 'unclassified') {
        setActivePreview(response.summary.new_rows > 0 ? 'new' : 'renewal');
      }

      const unclassifiedNote =
        response.summary.unclassified_rows > 0
          ? ` ${response.summary.unclassified_rows} unclassified rows need review.`
          : '';
      setMessage(
        `Segregated ${response.summary.total_rows} rows into ${response.summary.new_rows} new and ${response.summary.renewal_rows} renewal rows.${unclassifiedNote}`,
      );
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to segregate Excel files'));
    } finally {
      setLoading(false);
    }
  }

  function handleSegregate() {
    setResult(null);
    void runSegregate(rowClassifications);
  }

  function handlePendingChange(rowKey: string, value: SubscriptionClassification | null) {
    setPendingClassifications((current) => {
      const next = { ...current };
      if (value) {
        next[rowKey] = value;
      } else {
        delete next[rowKey];
      }
      return next;
    });
  }

  function handleApplyClassifications() {
    const merged = { ...rowClassifications, ...pendingClassifications };
    void runSegregate(merged);
  }

  function handleBulkClassify(classification: SubscriptionClassification) {
    if (!result) return;
    const merged = { ...rowClassifications };
    result.unclassified_rows.forEach((row) => {
      merged[row.key] = classification;
    });
    void runSegregate(merged);
  }

  return (
    <Stack spacing={2}>
      <PageHeader title="Excel Management" subtitle="New Renewal excel segregation." />

      {loading && <LinearProgress />}
      {message && <Alert severity="success">{message}</Alert>}
      {error && <Alert severity="error">{error}</Alert>}

      <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
        <Stack spacing={1.5}>
          <Stack
            direction={{ xs: 'column', sm: 'row' }}
            spacing={1.5}
            useFlexGap
            sx={{ flexWrap: 'wrap', alignItems: { sm: 'center' } }}
          >
            <Button
              component="label"
              variant="outlined"
              startIcon={<UploadFileIcon />}
              sx={{ flexShrink: 0, whiteSpace: 'nowrap' }}
            >
              Add Excel Files
              <input
                hidden
                multiple
                type="file"
                accept=".xlsx,.xls"
                onChange={(event) => {
                  handleFileChange(event.target.files);
                  event.currentTarget.value = '';
                }}
              />
            </Button>
            <Button
              variant="contained"
              onClick={handleSegregate}
              disabled={selectedFiles.length === 0 || loading}
              sx={{ flexShrink: 0, whiteSpace: 'nowrap' }}
            >
              Transform
            </Button>
            <Button
              variant="text"
              onClick={clearSelectedFiles}
              disabled={selectedFiles.length === 0 || loading}
              sx={{ flexShrink: 0, whiteSpace: 'nowrap' }}
            >
              Clear
            </Button>
            {selectedFiles.length === 0 && (
              <Typography variant="body2" color="text.secondary">
                {selectedFileLabel}
              </Typography>
            )}
          </Stack>
          {selectedFiles.length > 0 && (
            <Box sx={{ minWidth: 0 }}>
              <Typography variant="body2" color="text.secondary" sx={{ wordBreak: 'break-word' }}>
                {selectedFileLabel}
              </Typography>
              <Stack direction="row" spacing={0.75} useFlexGap sx={{ flexWrap: 'wrap', mt: 0.75 }}>
                {selectedFiles.map((file) => (
                  <Chip
                    key={`${file.name}-${file.size}-${file.lastModified}`}
                    size="small"
                    label={file.name}
                    onDelete={() => removeSelectedFile(file)}
                    disabled={loading}
                  />
                ))}
              </Stack>
            </Box>
          )}
        </Stack>
      </Paper>

      {result && (
        <>
          <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
            <Stack direction={{ xs: 'column', md: 'row' }} spacing={1} sx={{ mb: 2 }}>
              <Chip label={`Files: ${result.summary.files}`} />
              <Chip label={`Rows: ${result.summary.total_rows}`} />
              <Chip color="success" label={`New: ${result.summary.new_rows}`} />
              <Chip color="primary" label={`Renewal: ${result.summary.renewal_rows}`} />
              <Chip
                color={result.summary.unclassified_rows > 0 ? 'warning' : 'default'}
                label={`Unclassified: ${result.summary.unclassified_rows}`}
              />
            </Stack>

            <TableContainer>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>File</TableCell>
                    <TableCell align="right">Rows</TableCell>
                    <TableCell align="right">New</TableCell>
                    <TableCell align="right">Renewal</TableCell>
                    <TableCell align="right">Unclassified</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {result.source_files.map((file) => (
                    <TableRow key={file.filename}>
                      <TableCell>
                        <Stack direction="row" spacing={1} alignItems="center">
                          <span>{file.filename}</span>
                          {!file.has_subscription_type_column && (
                            <Chip size="small" color="warning" variant="outlined" label="No Type Column" />
                          )}
                        </Stack>
                      </TableCell>
                      <TableCell align="right">{file.total_rows}</TableCell>
                      <TableCell align="right">{file.new_rows}</TableCell>
                      <TableCell align="right">{file.renewal_rows}</TableCell>
                      <TableCell align="right">{file.unclassified_rows}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </Paper>

          {result.unclassified_rows.length > 0 && activePreview !== 'unclassified' && (
            <Alert
              severity="warning"
              action={
                <Button color="inherit" size="small" onClick={() => setActivePreview('unclassified')}>
                  Classify Now
                </Button>
              }
            >
              {result.summary.unclassified_rows} records have a missing, empty, or unrecognized subscription type.
            </Alert>
          )}

          <Paper variant="outlined" sx={{ borderRadius: 1, overflow: 'hidden' }}>
            <Box
              sx={{
                alignItems: { xs: 'stretch', md: 'center' },
                borderBottom: 1,
                borderColor: 'divider',
                display: 'flex',
                flexDirection: { xs: 'column', md: 'row' },
                gap: 1,
                justifyContent: 'space-between',
                px: 2,
              }}
            >
              <Tabs value={activePreview} onChange={(_, value: PreviewKind) => setActivePreview(value)}>
                <Tab value="new" label={`New (${result.new.total_rows})`} />
                <Tab value="renewal" label={`Renewal (${result.renewal.total_rows})`} />
                {result.unclassified_rows.length > 0 && (
                  <Tab value="unclassified" label={`Unclassified (${result.unclassified_rows.length})`} />
                )}
              </Tabs>
              <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} sx={{ py: { xs: 0, md: 1 } }}>
                <Button
                  variant="outlined"
                  startIcon={<DownloadIcon />}
                  onClick={() => downloadExcel(result.new.download)}
                  disabled={result.new.total_rows === 0}
                >
                  New Excel
                </Button>
                <Button
                  variant="outlined"
                  startIcon={<DownloadIcon />}
                  onClick={() => downloadExcel(result.renewal.download)}
                  disabled={result.renewal.total_rows === 0}
                >
                  Renewal Excel
                </Button>
              </Stack>
            </Box>

            {activePreview === 'unclassified' ? (
              <Box sx={{ p: 2 }}>
                <UnclassifiedTable
                  rows={result.unclassified_rows}
                  pendingClassifications={pendingClassifications}
                  loading={loading}
                  onChangeClassification={handlePendingChange}
                  onBulkClassify={handleBulkClassify}
                  onApply={handleApplyClassifications}
                />
              </Box>
            ) : (
              preview && (
                <Box sx={{ p: 2 }}>
                  <PreviewTable columns={previewColumns} rows={preview.rows} totalRows={preview.total_rows} />
                </Box>
              )
            )}
          </Paper>
        </>
      )}
    </Stack>
  );
}
