import ErrorOutlineIcon from '@mui/icons-material/ErrorOutline';
import { Alert, Paper, Stack, Typography } from '@mui/material';
import PageHeader from '../components/PageHeader';

export default function ReviewErrors() {
  return (
    <Stack spacing={2}>
      <PageHeader title="Review Errors" subtitle="Imported-row issues and database validation results." />
      <Paper variant="outlined" sx={{ p: 3, borderRadius: 1 }}>
        <Alert severity="info" icon={<ErrorOutlineIcon />}>
          Error review data will appear here after the import validation API is added.
        </Alert>
        <Typography color="text.secondary" sx={{ mt: 2 }}>
          This page is intentionally read-only for now.
        </Typography>
      </Paper>
    </Stack>
  );
}
