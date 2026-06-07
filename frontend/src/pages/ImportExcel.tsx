import CloudUploadIcon from '@mui/icons-material/CloudUpload';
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
import { useState } from 'react';
import PageHeader from '../components/PageHeader';
import { uploadImportPreview } from '../services/api';
import type { ExcelPreviewResponse } from '../types/api';

export default function ImportExcel() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<ExcelPreviewResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function handleFileChange(fileList: FileList | null) {
    const file = fileList?.[0] ?? null;
    setSelectedFile(file);
    setPreview(null);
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
    } catch (err) {
      setPreview(null);
      setError(err instanceof Error ? err.message : 'Unable to preview Excel file');
    } finally {
      setLoading(false);
    }
  }

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Import Excel"
        subtitle="Preview uploaded Excel files before any database import."
        actions={
          <Button
            startIcon={<CloudUploadIcon />}
            variant="contained"
            onClick={handlePreview}
            disabled={!selectedFile || loading}
          >
            Preview
          </Button>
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

      {loading && <LinearProgress />}
      {error && <Alert severity="warning">{error}</Alert>}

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
