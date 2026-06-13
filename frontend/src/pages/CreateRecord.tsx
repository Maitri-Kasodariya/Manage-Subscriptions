import SaveIcon from '@mui/icons-material/Save';
import {
  Alert,
  Box,
  Button,
  Divider,
  Grid,
  LinearProgress,
  Paper,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { useMemo, useState } from 'react';
import PageHeader from '../components/PageHeader';
import { createCenter, createSubscription, getApiErrorMessage } from '../services/api';
import type { CenterCreate, SubscriptionCreate } from '../types/api';

type CreateRecordProps = {
  recordType: 'center' | 'subscription';
};

type FieldDefinition = {
  name: string;
  label: string;
  required?: boolean;
  type?: 'text' | 'datetime-local';
};

const centerFields: FieldDefinition[] = [
  { name: 'Center', label: 'Center', required: true },
  { name: 'Remarks3', label: 'Remarks3' },
  { name: 'DeliveredAt', label: 'DeliveredAt' },
  { name: 'DeliveredFrom', label: 'DeliveredFrom' },
  { name: 'Transport', label: 'Transport' },
  { name: 'CoordinatorName', label: 'CoordinatorName' },
  { name: 'CoordinatorMobNo', label: 'CoordinatorMobNo' },
  { name: 'CoordinatorEmail', label: 'CoordinatorEmail' },
];

const subscriptionFields: FieldDefinition[] = [
  { name: 'Subscription_No', label: 'Subscription_No', required: true },
  { name: 'Receipt_No', label: 'Receipt_No', required: true },
  { name: 'Subscription_Type', label: 'Subscription_Type', required: true },
  { name: 'Language', label: 'Language', required: true },
  { name: 'Title', label: 'Title', required: true },
  { name: 'FName', label: 'FName', required: true },
  { name: 'MName', label: 'MName' },
  { name: 'LName', label: 'LName', required: true },
  { name: 'ACC', label: 'ACC', required: true },
  { name: 'Center', label: 'Center', required: true },
  { name: 'City', label: 'City', required: true },
  { name: 'State', label: 'State', required: true },
  { name: 'Country', label: 'Country', required: true },
  { name: 'Pin', label: 'Pin', required: true },
  { name: 'Booked_at_center', label: 'Booked_at_center', required: true },
  { name: 'Subscription_No_of_year', label: 'Subscription_No_of_year', required: true },
  { name: 'Renewal_No', label: 'Renewal_No' },
  { name: 'Address', label: 'Address' },
  { name: 'Contact_Person', label: 'Contact_Person' },
  { name: 'PhoneNo', label: 'PhoneNo' },
  { name: 'MobileNo', label: 'MobileNo' },
  { name: 'Sub_StartDate', label: 'Sub_StartDate', type: 'datetime-local' },
  { name: 'Sub_ExpDate', label: 'Sub_ExpDate', type: 'datetime-local' },
  { name: 'Sub_NoOfCopies', label: 'Sub_NoOfCopies' },
  { name: 'Copy_Issued', label: 'Copy_Issued' },
  { name: 'Comments', label: 'Comments' },
  { name: 'Remarks', label: 'Remarks' },
  { name: 'Remarks2', label: 'Remarks2' },
  { name: 'Remarks3', label: 'Remarks3' },
  { name: 'DeliveredAt', label: 'DeliveredAt' },
  { name: 'DeliveredFrom', label: 'DeliveredFrom' },
  { name: 'Transport', label: 'Transport' },
  { name: 'AbbL', label: 'AbbL' },
  { name: 'AbblLastCopy', label: 'AbblLastCopy' },
  { name: 'SubStopStatus', label: 'SubStopStatus' },
  { name: 'SubStopComment', label: 'SubStopComment' },
  { name: 'ReceiptDate', label: 'ReceiptDate', type: 'datetime-local' },
  { name: 'LoginUser', label: 'LoginUser' },
  { name: 'LastUpdatedDate', label: 'LastUpdatedDate', type: 'datetime-local' },
  { name: 'SadhakEmailid', label: 'SadhakEmailid' },
  { name: 'MCCordName', label: 'MCCordName' },
  { name: 'MCCordPhno', label: 'MCCordPhno' },
  { name: 'MCCordEmailid', label: 'MCCordEmailid' },
  { name: 'DataVerificationLogin', label: 'DataVerificationLogin' },
  { name: 'DataVerificationDate', label: 'DataVerificationDate', type: 'datetime-local' },
];

function initialValues(fields: FieldDefinition[]) {
  return Object.fromEntries(fields.map((field) => [field.name, '']));
}

function cleanPayload(values: Record<string, string>) {
  return Object.fromEntries(
    Object.entries(values).map(([key, value]) => {
      const trimmedValue = value.trim();
      return [key, trimmedValue === '' ? null : trimmedValue];
    }),
  );
}

export default function CreateRecord({ recordType }: CreateRecordProps) {
  const fields = recordType === 'center' ? centerFields : subscriptionFields;
  const requiredFields = useMemo(() => fields.filter((field) => field.required), [fields]);
  const optionalFields = useMemo(() => fields.filter((field) => !field.required), [fields]);
  const [values, setValues] = useState<Record<string, string>>(() => initialValues(fields));
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const title = recordType === 'center' ? 'Create Center' : 'Create Subscription';
  const primaryField = recordType === 'center' ? 'Center' : 'Subscription_No';

  function updateValue(field: string, value: string) {
    setValues((currentValues) => ({ ...currentValues, [field]: value }));
  }

  async function handleSubmit() {
    setLoading(true);
    setMessage(null);
    setError(null);

    try {
      const missingFields = requiredFields
        .filter((field) => !values[field.name]?.trim())
        .map((field) => field.label);

      if (missingFields.length > 0) {
        setError(`Please fill these mandatory fields: ${missingFields.join(', ')}`);
        return;
      }

      const payload = cleanPayload(values);
      const created =
        recordType === 'center'
          ? await createCenter(payload as CenterCreate)
          : await createSubscription(payload as SubscriptionCreate);

      const createdPrimaryValue = (created as Record<string, string | number | boolean | null | undefined>)[primaryField];
      setMessage(`${title.replace('Create ', '')} ${createdPrimaryValue ?? values[primaryField]} created successfully.`);
      setValues(initialValues(fields));
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to create record'));
    } finally {
      setLoading(false);
    }
  }

  function renderField(field: FieldDefinition) {
    return (
      <Grid item xs={12} sm={6} md={4} key={field.name}>
        <TextField
          label={field.label}
          required={field.required}
          type={field.type ?? 'text'}
          value={values[field.name] ?? ''}
          onChange={(event) => updateValue(field.name, event.target.value)}
          InputLabelProps={field.type === 'datetime-local' ? { shrink: true } : undefined}
          size="small"
          fullWidth
        />
      </Grid>
    );
  }

  return (
    <Stack spacing={2}>
      <PageHeader
        title={title}
        subtitle="Fill the mandatory fields, then submit to create one record."
        actions={
          <Button startIcon={<SaveIcon />} variant="contained" onClick={handleSubmit} disabled={loading}>
            Submit
          </Button>
        }
      />

      {loading && <LinearProgress />}
      {message && <Alert severity="success">{message}</Alert>}
      {error && <Alert severity="error">{error}</Alert>}

      <Paper variant="outlined" sx={{ p: 2, borderRadius: 1 }}>
        <Stack spacing={2}>
          <Box>
            <Typography variant="subtitle1" sx={{ mb: 1 }}>
              Mandatory Fields
            </Typography>
            <Grid container spacing={1.5}>
              {requiredFields.map(renderField)}
            </Grid>
          </Box>

          {optionalFields.length > 0 && (
            <>
              <Divider />
              <Box>
                <Typography variant="subtitle1" sx={{ mb: 1 }}>
                  Optional Fields
                </Typography>
                <Grid container spacing={1.5}>
                  {optionalFields.map(renderField)}
                </Grid>
              </Box>
            </>
          )}
        </Stack>
      </Paper>
    </Stack>
  );
}
