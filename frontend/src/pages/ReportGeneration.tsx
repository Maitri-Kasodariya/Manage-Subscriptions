import DownloadIcon from '@mui/icons-material/Download';
import PictureAsPdfIcon from '@mui/icons-material/PictureAsPdf';
import VisibilityIcon from '@mui/icons-material/Visibility';
import {
  Alert,
  Box,
  Button,
  FormControl,
  Grid,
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
import { centerLabelsReportPdfUrl, centerListingReportPdfUrl, handDeliveryReportPdfUrl } from '../services/api';

type ReportType = 'center-listing' | 'center-labels' | 'hand-delivery';

export default function ReportGeneration() {
  const [reportType, setReportType] = useState<ReportType>('center-listing');
  const [deliveredFrom, setDeliveredFrom] = useState('');
  const [reportPeriod, setReportPeriod] = useState('MAY JUNE 2026');
  const [subscriptionEndDate, setSubscriptionEndDate] = useState('');
  const [labelText, setLabelText] = useState('MJ26');
  const [previewUrl, setPreviewUrl] = useState('');
  const [error, setError] = useState<string | null>(null);

  const canGenerate = useMemo(
    () =>
      deliveredFrom.trim() &&
      subscriptionEndDate &&
      (reportType === 'center-labels' ? labelText.trim() : reportPeriod.trim()),
    [deliveredFrom, labelText, reportPeriod, reportType, subscriptionEndDate],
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

    return centerListingReportPdfUrl({
      delivered_from: deliveredFrom.trim(),
      report_period: reportPeriod.trim(),
      subscription_end_date: subscriptionEndDate,
      disposition,
    });
  }

  function validate() {
    const missing = [];
    if (!deliveredFrom.trim()) missing.push('Delivered From');
    if (!subscriptionEndDate) missing.push('Subscription End Date');
    if (reportType !== 'center-labels' && !reportPeriod.trim()) missing.push('Report Period');
    if (reportType === 'center-labels' && !labelText.trim()) missing.push('Label Text');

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

  function handleDownload() {
    if (!validate()) return;
    window.open(buildUrl('attachment'), '_blank', 'noopener,noreferrer');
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
            <Button startIcon={<DownloadIcon />} variant="contained" onClick={handleDownload} disabled={!canGenerate}>
              Download PDF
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
                onChange={(event) => setReportType(event.target.value as ReportType)}
              >
                <MenuItem value="center-listing">Center Listing Report</MenuItem>
                <MenuItem value="center-labels">Center Labels</MenuItem>
                <MenuItem value="hand-delivery">Hand Delivery</MenuItem>
              </Select>
            </FormControl>
          </Grid>
          <Grid item xs={12} md={3}>
            <TextField
              label="Delivered From"
              size="small"
              value={deliveredFrom}
              onChange={(event) => setDeliveredFrom(event.target.value)}
              placeholder="Example: GOREGAON"
              required
              fullWidth
            />
          </Grid>
          {reportType !== 'center-labels' && (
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
          {reportType === 'center-labels' && (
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
