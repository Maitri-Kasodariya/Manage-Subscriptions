import RefreshIcon from '@mui/icons-material/Refresh';
import { Alert, Button, Chip, Grid, LinearProgress, Paper, Stack, Typography } from '@mui/material';
import { useEffect, useState } from 'react';
import PageHeader from '../components/PageHeader';
import { getCenters, getHealth, getSubscriptions } from '../services/api';

export default function Dashboard() {
  const [apiStatus, setApiStatus] = useState('unknown');
  const [databaseStatus, setDatabaseStatus] = useState('unknown');
  const [centerTotal, setCenterTotal] = useState<number | null>(null);
  const [subscriptionTotal, setSubscriptionTotal] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadDashboard() {
    setLoading(true);
    setError(null);
    try {
      const [health, centers, subscriptions] = await Promise.all([
        getHealth(),
        getCenters({ limit: 1 }),
        getSubscriptions({ limit: 1 }),
      ]);
      setApiStatus(health.status);
      setDatabaseStatus(health.database);
      setCenterTotal(centers.total);
      setSubscriptionTotal(subscriptions.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load dashboard');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadDashboard();
  }, []);

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Dashboard"
        subtitle="Current local API and database status."
        actions={
          <Button startIcon={<RefreshIcon />} variant="contained" onClick={loadDashboard}>
            Refresh
          </Button>
        }
      />
      {loading && <LinearProgress />}
      {error && <Alert severity="warning">{error}</Alert>}
      <Grid container spacing={2}>
        <Grid item xs={12} sm={6} lg={3}>
          <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
            <Typography color="text.secondary">API</Typography>
            <Chip label={apiStatus} color={apiStatus === 'ok' ? 'success' : 'default'} sx={{ mt: 1 }} />
          </Paper>
        </Grid>
        <Grid item xs={12} sm={6} lg={3}>
          <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
            <Typography color="text.secondary">Database</Typography>
            <Chip
              label={databaseStatus}
              color={databaseStatus === 'connected' ? 'success' : 'default'}
              sx={{ mt: 1 }}
            />
          </Paper>
        </Grid>
        <Grid item xs={12} sm={6} lg={3}>
          <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
            <Typography color="text.secondary">Centers</Typography>
            <Typography variant="h4">{centerTotal?.toLocaleString() ?? '-'}</Typography>
          </Paper>
        </Grid>
        <Grid item xs={12} sm={6} lg={3}>
          <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
            <Typography color="text.secondary">Subscriptions</Typography>
            <Typography variant="h4">{subscriptionTotal?.toLocaleString() ?? '-'}</Typography>
          </Paper>
        </Grid>
      </Grid>
    </Stack>
  );
}
