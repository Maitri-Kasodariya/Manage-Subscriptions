import DeleteIcon from '@mui/icons-material/Delete';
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
import { useEffect, useMemo, useState } from 'react';
import PageHeader from '../components/PageHeader';
import {
  createCenter,
  createSubscription,
  deleteCenter,
  deleteSubscription,
  getApiErrorMessage,
  getCenter,
  getSubscription,
  updateCenter,
  updateSubscription,
} from '../services/api';
import type { CenterCreate, SubscriptionCreate } from '../types/api';

type CreateRecordProps = {
  recordType: 'center' | 'subscription';
  mode?: 'create' | 'edit';
  recordId?: string;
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

function fieldValue(value: unknown) {
  if (value === null || value === undefined) return '';
  if (typeof value === 'string' && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(value)) {
    return value.slice(0, 16);
  }
  return String(value);
}

function valuesFromRecord(fields: FieldDefinition[], record: Record<string, unknown>) {
  return Object.fromEntries(fields.map((field) => [field.name, fieldValue(record[field.name])]));
}

export default function CreateRecord({ recordType, mode = 'create', recordId = '' }: CreateRecordProps) {
  const fields = recordType === 'center' ? centerFields : subscriptionFields;
  const [values, setValues] = useState<Record<string, string>>(() => initialValues(fields));
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isEditMode = mode === 'edit';
  const entityLabel = recordType === 'center' ? 'Center' : 'Subscription';
  const title = `${isEditMode ? 'Edit' : 'Create'} ${entityLabel}`;
  const primaryField = recordType === 'center' ? 'Center' : 'Subscription_No';
  const requiredFields = useMemo(
    () => fields.filter((field) => (isEditMode ? field.name === primaryField : field.required)),
    [fields, isEditMode, primaryField],
  );
  const optionalFields = useMemo(
    () => fields.filter((field) => (isEditMode ? field.name !== primaryField : !field.required)),
    [fields, isEditMode, primaryField],
  );

  useEffect(() => {
    async function loadRecord() {
      if (!isEditMode) return;
      if (!recordId) {
        setError(`Missing ${primaryField} in the page URL.`);
        return;
      }

      setLoading(true);
      setError(null);
      setMessage(null);

      try {
        const record = recordType === 'center' ? await getCenter(recordId) : await getSubscription(recordId);
        setValues(valuesFromRecord(fields, record as Record<string, unknown>));
      } catch (err) {
        setError(getApiErrorMessage(err, `Unable to load ${entityLabel.toLowerCase()}`));
      } finally {
        setLoading(false);
      }
    }

    void loadRecord();
  }, [entityLabel, fields, isEditMode, primaryField, recordId, recordType]);

  function updateValue(field: string, value: string) {
    setValues((currentValues) => ({ ...currentValues, [field]: value }));
  }

  async function handleSubmit() {
    setLoading(true);
    setMessage(null);
    setError(null);

    try {
      const missingFields = requiredFields
        .filter((field) => !values[field.name]?.trim() && !(isEditMode && field.name === primaryField))
        .map((field) => field.label);

      if (missingFields.length > 0) {
        setError(`Please fill these mandatory fields: ${missingFields.join(', ')}`);
        return;
      }

      const payload = cleanPayload(values);
      const writablePayload = isEditMode
        ? Object.fromEntries(Object.entries(payload).filter(([key]) => key !== primaryField))
        : payload;

      const saved =
        recordType === 'center'
          ? isEditMode
            ? await updateCenter(recordId, writablePayload as Partial<CenterCreate>)
            : await createCenter(writablePayload as CenterCreate)
          : isEditMode
            ? await updateSubscription(recordId, writablePayload as Partial<SubscriptionCreate>)
            : await createSubscription(writablePayload as SubscriptionCreate);

      const savedPrimaryValue = (saved as Record<string, string | number | boolean | null | undefined>)[primaryField];
      setMessage(
        `${entityLabel} ${savedPrimaryValue ?? values[primaryField] ?? recordId} ${
          isEditMode ? 'updated' : 'created'
        } successfully.`,
      );
      if (isEditMode) {
        setValues(valuesFromRecord(fields, saved as Record<string, unknown>));
      } else {
        setValues(initialValues(fields));
      }
    } catch (err) {
      setError(getApiErrorMessage(err, `Unable to ${isEditMode ? 'update' : 'create'} record`));
    } finally {
      setLoading(false);
    }
  }

  async function handleDelete() {
    if (!isEditMode || !recordId) return;
    const confirmed = window.confirm(`Delete ${entityLabel} ${recordId}? This cannot be undone.`);
    if (!confirmed) return;

    setLoading(true);
    setError(null);
    setMessage(null);

    try {
      if (recordType === 'center') {
        await deleteCenter(recordId);
      } else {
        await deleteSubscription(recordId);
      }
      setMessage(`${entityLabel} ${recordId} deleted successfully.`);
    } catch (err) {
      setError(getApiErrorMessage(err, `Unable to delete ${entityLabel.toLowerCase()}`));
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
          disabled={isEditMode && field.name === primaryField}
          fullWidth
        />
      </Grid>
    );
  }

  return (
    <Stack spacing={2}>
      <PageHeader
        title={title}
        subtitle={
          isEditMode
            ? `Update or delete ${entityLabel.toLowerCase()} ${recordId}.`
            : 'Fill the mandatory fields, then submit to create one record.'
        }
        actions={
          <Stack direction="row" spacing={1}>
            {isEditMode && (
              <Button startIcon={<DeleteIcon />} color="error" variant="outlined" onClick={handleDelete} disabled={loading}>
                Delete
              </Button>
            )}
            <Button startIcon={<SaveIcon />} variant="contained" onClick={handleSubmit} disabled={loading}>
              {isEditMode ? 'Update' : 'Submit'}
            </Button>
          </Stack>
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
