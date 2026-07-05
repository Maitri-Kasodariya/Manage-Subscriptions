import DownloadIcon from '@mui/icons-material/Download';
import AddIcon from '@mui/icons-material/Add';
import DeleteIcon from '@mui/icons-material/Delete';
import PictureAsPdfIcon from '@mui/icons-material/PictureAsPdf';
import VisibilityIcon from '@mui/icons-material/Visibility';
import {
  Alert,
  Box,
  Button,
  FormControl,
  Grid,
  IconButton,
  InputLabel,
  MenuItem,
  Paper,
  Select,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { useMemo, useState } from 'react';
import PageHeader from '../components/PageHeader';
import {
  centerLabelsReportPdfUrl,
  centerListingReportPdfUrl,
  courierSummaryReportPdfUrl,
  handDeliveryReportPdfUrl,
  osLabelsReportPdfUrl,
  osSummaryReportPdfUrl,
  postLabelsReportPdfUrl,
  postReportPdfUrl,
} from '../services/api';

type ReportType =
  | 'center-listing'
  | 'center-labels'
  | 'hand-delivery'
  | 'courier-summary'
  | 'post'
  | 'post-label'
  | 'os-summary'
  | 'os-labels';
type FilterCondition = 'AND' | 'OR';
type SummaryFilterOperator = 'equals' | 'not_equals';
type SummaryFilter = {
  id: number;
  condition: FilterCondition;
  operator: SummaryFilterOperator;
  value: string;
};

function createSummaryFilter(id: number): SummaryFilter {
  return { id, condition: 'AND', operator: 'equals', value: '' };
}

const osSummaryDefaultCenters = [
  'AUSTRALIA',
  'AUSTRIA',
  'CANADA',
  'GERMANY',
  'GERMANY_ASHRAM_ENGLISH',
  'ITALY',
  'MALAYSIA',
  'NEPAL',
  'NEPAL_KATHMANDU',
  'NEW ZEALAND',
  'SINGAPORE_ASHRAM_ENGLISH',
  'SINGAPORE_ASHRAM_GUJRATI',
  'SINGAPORE_ASHRAM_HINDI',
  'SOUTH AFRICA',
  'SWITZERLAND',
  'U. A. E.',
  'U. S. A.',
  'UK_ASHRAM_ENGLISH',
  'UK',
  'UK_ASHRAM_GUJRATI',
  'UK_ASHRAM_HINDI',
].join(', ');

function filenameSlug(value: string) {
  return value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '') || 'report';
}

function saveBlobWithDownload(blob: Blob, filename: string) {
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export default function ReportGeneration() {
  const [reportType, setReportType] = useState<ReportType>('center-listing');
  const [deliveredFrom, setDeliveredFrom] = useState('');
  const [reportPeriod, setReportPeriod] = useState('');
  const [subscriptionEndDate, setSubscriptionEndDate] = useState('');
  const [labelText, setLabelText] = useState('MJ26');
  const [topRightText, setTopRightText] = useState('');
  const [centerList, setCenterList] = useState(osSummaryDefaultCenters);
  const [transportFilters, setTransportFilters] = useState<SummaryFilter[]>([createSummaryFilter(1)]);
  const [previewUrl, setPreviewUrl] = useState('');
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const canGenerate = useMemo(
    () =>
      (['os-summary', 'os-labels'].includes(reportType) || deliveredFrom.trim()) &&
      subscriptionEndDate &&
      (['center-labels', 'os-labels', 'post-label'].includes(reportType) ? labelText.trim() : reportPeriod.trim()) &&
      (reportType === 'courier-summary' ? topRightText.trim() : true) &&
      (['os-summary', 'os-labels'].includes(reportType) ? centerList.trim() : true),
    [centerList, deliveredFrom, labelText, reportPeriod, reportType, subscriptionEndDate, topRightText],
  );

  const activeTransportFilters = useMemo(
    () =>
      transportFilters
        .filter((filter) => filter.value.trim())
        .map((filter, index) => ({
          condition: index === 0 ? 'AND' : filter.condition,
          operator: filter.operator,
          value: filter.value.trim(),
        })),
    [transportFilters],
  );

  function buildUrl(disposition: 'inline' | 'attachment') {
    if (reportType === 'center-labels') {
      return centerLabelsReportPdfUrl({
        delivered_from: deliveredFrom.trim(),
        subscription_end_date: subscriptionEndDate,
        label_text: labelText.trim(),
        disposition,
      });
    }

    if (reportType === 'hand-delivery') {
      return handDeliveryReportPdfUrl({
        delivered_from: deliveredFrom.trim(),
        report_period: reportPeriod.trim(),
        subscription_end_date: subscriptionEndDate,
        disposition,
      });
    }

    if (reportType === 'courier-summary') {
      return courierSummaryReportPdfUrl({
        delivered_from: deliveredFrom.trim(),
        report_period: reportPeriod.trim(),
        subscription_end_date: subscriptionEndDate,
        top_right_text: topRightText.trim(),
        transport_filters: activeTransportFilters.length > 0 ? JSON.stringify(activeTransportFilters) : undefined,
        disposition,
      });
    }

    if (reportType === 'post') {
      return postReportPdfUrl({
        delivered_from: deliveredFrom.trim(),
        report_period: reportPeriod.trim(),
        subscription_end_date: subscriptionEndDate,
        disposition,
      });
    }

    if (reportType === 'post-label') {
      return postLabelsReportPdfUrl({
        delivered_from: deliveredFrom.trim(),
        subscription_end_date: subscriptionEndDate,
        label_text: labelText.trim(),
        disposition,
      });
    }

    if (reportType === 'os-summary') {
      return osSummaryReportPdfUrl({
        delivered_from: deliveredFrom.trim() || undefined,
        report_period: reportPeriod.trim(),
        subscription_end_date: subscriptionEndDate,
        center_list: centerList.trim(),
        disposition,
      });
    }

    if (reportType === 'os-labels') {
      return osLabelsReportPdfUrl({
        delivered_from: deliveredFrom.trim() || undefined,
        subscription_end_date: subscriptionEndDate,
        center_list: centerList.trim(),
        label_text: labelText.trim(),
        disposition,
      });
    }

    return centerListingReportPdfUrl({
      delivered_from: deliveredFrom.trim(),
      report_period: reportPeriod.trim(),
      subscription_end_date: subscriptionEndDate,
      disposition,
    });
  }

  function validate() {
    const missing = [];
    if (!['os-summary', 'os-labels'].includes(reportType) && !deliveredFrom.trim()) missing.push('Delivered From');
    if (!subscriptionEndDate) missing.push('Subscription End Date');
    if (!['center-labels', 'os-labels', 'post-label'].includes(reportType) && !reportPeriod.trim()) missing.push('Report Period');
    if (['center-labels', 'os-labels', 'post-label'].includes(reportType) && !labelText.trim()) missing.push('Label Text');
    if (reportType === 'courier-summary' && !topRightText.trim()) missing.push('Top Right Text');
    if (['os-summary', 'os-labels'].includes(reportType) && !centerList.trim()) missing.push('Center List');

    if (missing.length > 0) {
      setError(`Please fill: ${missing.join(', ')}`);
      return false;
    }

    setError(null);
    return true;
  }

  function handlePreview() {
    if (!validate()) return;
    setPreviewUrl(`${buildUrl('inline')}&_=${Date.now()}`);
  }

  function downloadFilename() {
    const subject = deliveredFrom.trim() || reportType;
    const suffix = reportPeriod.trim() || labelText.trim() || subscriptionEndDate;
    return `${filenameSlug(subject)}-${filenameSlug(reportType)}-${filenameSlug(suffix)}.pdf`;
  }

  async function handleDownload() {
    if (!validate()) return;
    const filename = downloadFilename();
    setDownloading(true);
    setError(null);
    try {
      const response = await fetch(`${buildUrl('attachment')}&_=${Date.now()}`);
      if (!response.ok) {
        const message = await response.text();
        throw new Error(message || `Download failed with status ${response.status}`);
      }

      const blob = await response.blob();
      saveBlobWithDownload(blob, filename);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to download PDF.');
    } finally {
      setDownloading(false);
    }
  }

  function handleReportTypeChange(nextReportType: ReportType) {
    setReportType(nextReportType);
    if (['os-summary', 'os-labels'].includes(nextReportType)) {
      setCenterList((currentValue) => currentValue.trim() || osSummaryDefaultCenters);
    }
  }

  function updateTransportFilter(id: number, patch: Partial<SummaryFilter>) {
    setTransportFilters((currentFilters) =>
      currentFilters.map((filter) => (filter.id === id ? { ...filter, ...patch } : filter)),
    );
  }

  function addTransportFilter() {
    setTransportFilters((currentFilters) => [...currentFilters, createSummaryFilter(Date.now())]);
  }

  function removeTransportFilter(id: number) {
    setTransportFilters((currentFilters) => {
      if (currentFilters.length === 1) return [createSummaryFilter(Date.now())];
      return currentFilters.filter((filter) => filter.id !== id);
    });
  }

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Report Generation"
        subtitle="Generate printable reports from existing center and subscription data."
        actions={
          <Stack direction="row" spacing={1}>
            <Button startIcon={<VisibilityIcon />} variant="outlined" onClick={handlePreview} disabled={!canGenerate}>
              Preview
            </Button>
            <Button
              startIcon={<DownloadIcon />}
              variant="contained"
              onClick={handleDownload}
              disabled={!canGenerate || downloading}
            >
              {downloading ? 'Downloading...' : 'Download PDF'}
            </Button>
          </Stack>
        }
      />

      {error && <Alert severity="error">{error}</Alert>}

      <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
        <Grid container spacing={1.5} alignItems="center">
          <Grid item xs={12} md={3}>
            <FormControl size="small" fullWidth>
              <InputLabel>Report Type</InputLabel>
              <Select
                label="Report Type"
                value={reportType}
                onChange={(event) => handleReportTypeChange(event.target.value as ReportType)}
              >
                <MenuItem value="center-listing">Center Listing Report</MenuItem>
                <MenuItem value="center-labels">Center Labels</MenuItem>
                <MenuItem value="hand-delivery">Hand Delivery</MenuItem>
                <MenuItem value="courier-summary">Courier Summary</MenuItem>
                <MenuItem value="post">Post</MenuItem>
                <MenuItem value="post-label">Post Label</MenuItem>
                <MenuItem value="os-summary">OS Summary</MenuItem>
                <MenuItem value="os-labels">OS Labels</MenuItem>
              </Select>
            </FormControl>
          </Grid>
          <Grid item xs={12} md={3}>
            <TextField
              label={['os-summary', 'os-labels'].includes(reportType) ? 'Delivered From (optional)' : 'Delivered From'}
              size="small"
              value={deliveredFrom}
              onChange={(event) => setDeliveredFrom(event.target.value)}
              placeholder="Example: GOREGAON"
              helperText={
                ['os-summary', 'os-labels'].includes(reportType)
                  ? 'Leave blank to use each center database value.'
                  : undefined
              }
              required={!['os-summary', 'os-labels'].includes(reportType)}
              fullWidth
            />
          </Grid>
          {!['center-labels', 'os-labels', 'post-label'].includes(reportType) && (
            <Grid item xs={12} md={3}>
              <TextField
                label="Report Period"
                size="small"
                value={reportPeriod}
                onChange={(event) => setReportPeriod(event.target.value)}
                placeholder="MAY JUNE 2026"
                required
                fullWidth
              />
            </Grid>
          )}
          {['center-labels', 'os-labels', 'post-label'].includes(reportType) && (
            <Grid item xs={12} md={3}>
              <TextField
                label="Label Text"
                size="small"
                value={labelText}
                onChange={(event) => setLabelText(event.target.value)}
                placeholder="MJ26"
                required
                fullWidth
              />
            </Grid>
          )}
          {reportType === 'courier-summary' && (
            <Grid item xs={12} md={3}>
              <TextField
                label="Top Right Text"
                size="small"
                value={topRightText}
                onChange={(event) => setTopRightText(event.target.value)}
                placeholder="LALJI MULJI"
                required
                fullWidth
              />
            </Grid>
          )}
          {['os-summary', 'os-labels'].includes(reportType) && (
            <Grid item xs={12}>
              <TextField
                label="Center List"
                size="small"
                value={centerList}
                onChange={(event) => setCenterList(event.target.value)}
                helperText="Use comma-separated or one-per-line center names."
                minRows={2}
                multiline
                required
                fullWidth
              />
            </Grid>
          )}
          <Grid item xs={12} md={3}>
            <TextField
              label="Subscription End Date"
              size="small"
              type="date"
              value={subscriptionEndDate}
              onChange={(event) => setSubscriptionEndDate(event.target.value)}
              InputLabelProps={{ shrink: true }}
              required
              fullWidth
            />
          </Grid>
          {reportType === 'courier-summary' && (
            <Grid item xs={12}>
              <Stack spacing={1}>
                <Typography variant="subtitle2">Transport Filters</Typography>
                {transportFilters.map((filter, index) => (
                  <Grid container spacing={1.5} key={filter.id} alignItems="center">
                    <Grid item xs={12} md={2}>
                      <FormControl size="small" fullWidth disabled={index === 0}>
                        <InputLabel>Logic</InputLabel>
                        <Select
                          label="Logic"
                          value={filter.condition}
                          onChange={(event) =>
                            updateTransportFilter(filter.id, { condition: event.target.value as FilterCondition })
                          }
                        >
                          <MenuItem value="AND">AND</MenuItem>
                          <MenuItem value="OR">OR</MenuItem>
                        </Select>
                      </FormControl>
                    </Grid>
                    <Grid item xs={12} md={2.5}>
                      <FormControl size="small" fullWidth>
                        <InputLabel>Operator</InputLabel>
                        <Select
                          label="Operator"
                          value={filter.operator}
                          onChange={(event) =>
                            updateTransportFilter(filter.id, { operator: event.target.value as SummaryFilterOperator })
                          }
                        >
                          <MenuItem value="equals">Equals</MenuItem>
                          <MenuItem value="not_equals">Not equal</MenuItem>
                        </Select>
                      </FormControl>
                    </Grid>
                    <Grid item xs={12} md={6.5}>
                      <TextField
                        label="Transport"
                        size="small"
                        value={filter.value}
                        onChange={(event) => updateTransportFilter(filter.id, { value: event.target.value })}
                        placeholder="Example: LALJI MULJI, SPEED POST"
                        fullWidth
                      />
                    </Grid>
                    <Grid item xs={12} md={1}>
                      <IconButton aria-label="Remove transport filter" onClick={() => removeTransportFilter(filter.id)}>
                        <DeleteIcon />
                      </IconButton>
                    </Grid>
                  </Grid>
                ))}
                <Box>
                  <Button startIcon={<AddIcon />} onClick={addTransportFilter}>
                    Add Transport Filter
                  </Button>
                </Box>
              </Stack>
            </Grid>
          )}
        </Grid>
      </Paper>

      <Paper variant="outlined" sx={{ borderRadius: 1, overflow: 'hidden' }}>
        <Box sx={{ px: 2, py: 1.25, borderBottom: '1px solid', borderColor: 'divider' }}>
          <Stack direction="row" spacing={1} alignItems="center">
            <PictureAsPdfIcon fontSize="small" />
            <Typography variant="subtitle1">Preview</Typography>
          </Stack>
        </Box>
        {previewUrl ? (
          <Box
            component="iframe"
            title="Center Listing Report Preview"
            src={previewUrl}
            sx={{ width: '100%', height: '72vh', border: 0, bgcolor: '#fff' }}
          />
        ) : (
          <Box sx={{ p: 3 }}>
            <Typography color="text.secondary">Fill the report inputs and click Preview.</Typography>
          </Box>
        )}
      </Paper>
    </Stack>
  );
}
