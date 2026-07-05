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
  Typography,
} from '@mui/material';
import { useMemo, useState } from 'react';
import PageHeader from '../components/PageHeader';
import { getApiErrorMessage, segregateNewRenewalExcel } from '../services/api';
import type { ExcelDownloadPayload, ExcelPreviewRow, ExcelSegregationResponse } from '../types/api';

type PreviewKind = 'new' | 'renewal';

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

export default function ExcelManagement() {
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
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

  const preview = result?.[activePreview];
  const previewColumns = preview?.columns ?? [];

  function handleFileChange(fileList: FileList | null) {
    const incomingFiles = Array.from(fileList ?? []);
    setSelectedFiles((currentFiles) => {
      const fileMap = new Map(currentFiles.map((file) => [`${file.name}-${file.size}-${file.lastModified}`, file]));
      incomingFiles.forEach((file) => {
        fileMap.set(`${file.name}-${file.size}-${file.lastModified}`, file);
      });
      return Array.from(fileMap.values());
    });
    setResult(null);
    setMessage(null);
    setError(null);
  }

  function removeSelectedFile(fileToRemove: File) {
    const removeKey = `${fileToRemove.name}-${fileToRemove.size}-${fileToRemove.lastModified}`;
    setSelectedFiles((currentFiles) =>
      currentFiles.filter((file) => `${file.name}-${file.size}-${file.lastModified}` !== removeKey),
    );
    setResult(null);
    setMessage(null);
    setError(null);
  }

  function clearSelectedFiles() {
    setSelectedFiles([]);
    setResult(null);
    setMessage(null);
    setError(null);
  }

  async function handleSegregate() {
    if (selectedFiles.length === 0) {
      setError('Choose at least one Excel file first.');
      return;
    }

    setLoading(true);
    setError(null);
    setMessage(null);
    setResult(null);

    try {
      const response = await segregateNewRenewalExcel(selectedFiles);
      setResult(response);
      setMessage(
        `Segregated ${response.summary.total_rows} rows into ${response.summary.new_rows} new and ${response.summary.renewal_rows} renewal rows.`,
      );
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to segregate Excel files'));
    } finally {
      setLoading(false);
    }
  }

  return (
    <Stack spacing={2}>
      <PageHeader title="Excel Management" subtitle="New Renewal excel segregation." />

      {loading && <LinearProgress />}
      {message && <Alert severity="success">{message}</Alert>}
      {error && <Alert severity="error">{error}</Alert>}

      <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
        <Stack direction={{ xs: 'column', md: 'row' }} spacing={1.5} alignItems={{ md: 'center' }}>
          <Button component="label" variant="outlined" startIcon={<UploadFileIcon />}>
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
          <Button variant="contained" onClick={handleSegregate} disabled={selectedFiles.length === 0 || loading}>
            Transform
          </Button>
          <Button variant="text" onClick={clearSelectedFiles} disabled={selectedFiles.length === 0 || loading}>
            Clear
          </Button>
          <Box sx={{ minWidth: 0, flexGrow: 1 }}>
            <Typography variant="body2" color="text.secondary" sx={{ wordBreak: 'break-word' }}>
              {selectedFileLabel}
            </Typography>
            {selectedFiles.length > 0 && (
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
            )}
          </Box>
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
                color={result.summary.skipped_rows > 0 ? 'warning' : 'default'}
                label={`Skipped: ${result.summary.skipped_rows}`}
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
                  </TableRow>
                </TableHead>
                <TableBody>
                  {result.source_files.map((file) => (
                    <TableRow key={file.filename}>
                      <TableCell>{file.filename}</TableCell>
                      <TableCell align="right">{file.total_rows}</TableCell>
                      <TableCell align="right">{file.new_rows}</TableCell>
                      <TableCell align="right">{file.renewal_rows}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </Paper>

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

            {preview && (
              <Box sx={{ p: 2 }}>
                <PreviewTable columns={previewColumns} rows={preview.rows} totalRows={preview.total_rows} />
              </Box>
            )}
          </Paper>

          {result.skipped_rows.length > 0 && (
            <Alert severity="warning">
              {result.summary.skipped_rows} rows were skipped because their subscription type was blank or not recognized.
            </Alert>
          )}
        </>
      )}
    </Stack>
  );
}
