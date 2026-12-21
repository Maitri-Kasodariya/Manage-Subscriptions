import axios from 'axios';
import type {
  Center,
  CenterCreate,
  ExcelDownloadPayload,
  ExcelImportRowsResponse,
  ExcelPreviewRow,
  ExcelSegregationResponse,
  ExcelValidationResponse,
  ExcelValidationType,
  ImportCommitResponse,
  ImportCommitRow,
  HealthResponse,
  PaginatedResponse,
  RenewalRowStatus,
  Subscription,
  RowClassification,
  SubscriptionClassification,
  SubscriptionCreate,
  SubscriptionExistsResponse,
} from '../types/api';

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000',
  timeout: 60000,
});

function formatValidationDetail(detail: unknown): string | null {
  if (typeof detail === 'string') return detail;

  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (typeof item === 'string') return item;
        if (typeof item === 'object' && item !== null) {
          const record = item as { loc?: unknown[]; msg?: unknown; type?: unknown };
          const fieldPath = Array.isArray(record.loc)
            ? record.loc.filter((part) => part !== 'body').join('.')
            : '';
          const message = typeof record.msg === 'string' ? record.msg : JSON.stringify(item);
          return fieldPath ? `${fieldPath}: ${message}` : message;
        }
        return String(item);
      })
      .join('; ');
  }

  if (typeof detail === 'object' && detail !== null) {
    return JSON.stringify(detail);
  }

  return null;
}

export function getApiErrorMessage(error: unknown, fallback = 'Something went wrong') {
  if (axios.isAxiosError(error)) {
    if (error.code === 'ECONNABORTED') {
      return 'Request timed out. The backend or database is taking too long to respond.';
    }

    if (!error.response) {
      return 'Cannot reach the backend server. Check that FastAPI is running at http://127.0.0.1:8000.';
    }

    const status = error.response.status;
    const detail = formatValidationDetail((error.response.data as { detail?: unknown } | undefined)?.detail);

    if (status === 409) return detail ?? 'This record already exists.';
    if (status === 422) return detail ?? 'Some required fields are missing or invalid.';
    if (status === 404) return detail ?? 'Record was not found.';
    if (status >= 500) return detail ?? 'Backend error while processing the request.';

    return detail ?? `Request failed with status ${status}.`;
  }

  return error instanceof Error ? error.message : fallback;
}

export async function getHealth() {
  const response = await api.get<HealthResponse>('/health');
  return response.data;
}

export async function getCenters(params: {
  search?: string;
  filters?: string;
  columns?: string;
  skip?: number;
  limit?: number | null;
}) {
  const cleanedParams = Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== undefined && value !== null && value !== ''),
  );
  const response = await api.get<PaginatedResponse<Center>>('/centers', { params: cleanedParams });
  return response.data;
}

export async function getSubscriptions(params: {
  subscription_no?: string;
  account_number?: string;
  subscriber_name?: string;
  center?: string;
  language?: string;
  subscription_type?: string;
  status?: string;
  filters?: string;
  columns?: string;
  skip?: number;
  limit?: number | null;
}) {
  const cleanedParams = Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== undefined && value !== null && value !== ''),
  );
  const response = await api.get<PaginatedResponse<Subscription>>('/subscriptions', {
    params: cleanedParams,
  });
  return response.data;
}

export async function createCenter(payload: CenterCreate) {
  const response = await api.post<Center>('/centers', payload);
  return response.data;
}

export async function getCenter(id: string) {
  const response = await api.get<Center>(`/centers/${encodeURIComponent(id)}`);
  return response.data;
}

export async function updateCenter(id: string, payload: Partial<CenterCreate>) {
  const response = await api.put<Center>(`/centers/${encodeURIComponent(id)}`, payload);
  return response.data;
}

export async function deleteCenter(id: string) {
  await api.delete(`/centers/${encodeURIComponent(id)}`);
}

export async function getSubscription(id: string) {
  const response = await api.get<Subscription>(`/subscriptions/${encodeURIComponent(id)}`);
  return response.data;
}

export async function createSubscription(payload: SubscriptionCreate) {
  const response = await api.post<Subscription>('/subscriptions', payload);
  return response.data;
}

export async function updateSubscription(id: string, payload: Partial<SubscriptionCreate>) {
  const response = await api.put<Subscription>(`/subscriptions/${encodeURIComponent(id)}`, payload);
  return response.data;
}

export async function deleteSubscription(id: string) {
  await api.delete(`/subscriptions/${encodeURIComponent(id)}`);
}

export async function uploadImportRows(file: File) {
  const formData = new FormData();
  formData.append('file', file);

  const response = await api.post<ExcelImportRowsResponse>('/imports/read', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
}

export async function segregateNewRenewalExcel(
  files: File[],
  options?: {
    defaultClassification?: SubscriptionClassification | '';
    rowClassifications?: Record<string, RowClassification>;
    subscriptionNoOverrides?: Record<string, string>;
  },
) {
  const formData = new FormData();
  files.forEach((file) => formData.append('files', file));
  if (options?.defaultClassification) {
    formData.append('default_classification', options.defaultClassification);
  }
  if (options?.rowClassifications && Object.keys(options.rowClassifications).length > 0) {
    formData.append('row_classifications', JSON.stringify(options.rowClassifications));
  }
  if (options?.subscriptionNoOverrides && Object.keys(options.subscriptionNoOverrides).length > 0) {
    formData.append('subscription_no_overrides', JSON.stringify(options.subscriptionNoOverrides));
  }

  const response = await api.post<ExcelSegregationResponse>('/excel-management/new-renewal-segregation', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
}

export async function validateExcelFile(file: File, validationType: ExcelValidationType, enabledRuleIds?: string[]) {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('import_type', validationType);
  if (enabledRuleIds) formData.append('enabled_rule_ids', JSON.stringify(enabledRuleIds));

  const response = await api.post<ExcelValidationResponse>('/excel-validation/validate', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
}

export async function exportValidatedExcel(payload: {
  filename: string | null;
  columns: string[];
  rows: ExcelPreviewRow[];
  row_issues?: string[];
}) {
  const response = await api.post<ExcelDownloadPayload>('/excel-validation/export', payload);
  return response.data;
}

export async function exportRenewalStatusExcel(payload: {
  filename: string | null;
  columns: string[];
  rows: ExcelPreviewRow[];
  row_statuses: RenewalRowStatus[];
}) {
  const response = await api.post<ExcelDownloadPayload>('/imports/export-status-excel', payload);
  return response.data;
}

export async function commitImportRows(rows: ImportCommitRow[]) {
  const response = await api.post<ImportCommitResponse>('/imports/commit', { rows });
  return response.data;
}

export async function checkSubscriptionExists(subscriptionNo: string) {
  const response = await api.get<SubscriptionExistsResponse>(
    `/imports/subscriptions/${encodeURIComponent(subscriptionNo)}/exists`,
  );
  return response.data;
}

export function centerListingReportPdfUrl(params: {
  delivered_from: string;
  report_period: string;
  subscription_end_date: string;
  generated_date?: string;
  disposition?: 'inline' | 'attachment';
}) {
  const query = new URLSearchParams();
  query.set('delivered_from', params.delivered_from);
  query.set('report_period', params.report_period);
  query.set('subscription_end_date', params.subscription_end_date);
  query.set('disposition', params.disposition ?? 'inline');
  if (params.generated_date) query.set('generated_date', params.generated_date);

  return `${api.defaults.baseURL}/reports/center-listing/pdf?${query.toString()}`;
}

export function centerLabelsReportPdfUrl(params: {
  delivered_from: string;
  subscription_end_date: string;
  label_text: string;
  transport_filters?: string;
  disposition?: 'inline' | 'attachment';
}) {
  const query = new URLSearchParams();
  query.set('delivered_from', params.delivered_from);
  query.set('subscription_end_date', params.subscription_end_date);
  query.set('label_text', params.label_text);
  query.set('disposition', params.disposition ?? 'inline');
  if (params.transport_filters) query.set('transport_filters', params.transport_filters);

  return `${api.defaults.baseURL}/reports/center-labels/pdf?${query.toString()}`;
}

export function handDeliveryReportPdfUrl(params: {
  delivered_from: string;
  report_period: string;
  subscription_end_date: string;
  generated_date?: string;
  disposition?: 'inline' | 'attachment';
}) {
  const query = new URLSearchParams();
  query.set('delivered_from', params.delivered_from);
  query.set('report_period', params.report_period);
  query.set('subscription_end_date', params.subscription_end_date);
  query.set('disposition', params.disposition ?? 'inline');
  if (params.generated_date) query.set('generated_date', params.generated_date);

  return `${api.defaults.baseURL}/reports/hand-delivery/pdf?${query.toString()}`;
}

export function courierSummaryReportPdfUrl(params: {
  delivered_from: string;
  report_period: string;
  subscription_end_date: string;
  top_right_text: string;
  transport_filters?: string;
  generated_date?: string;
  disposition?: 'inline' | 'attachment';
}) {
  const query = new URLSearchParams();
  query.set('delivered_from', params.delivered_from);
  query.set('report_period', params.report_period);
  query.set('subscription_end_date', params.subscription_end_date);
  query.set('top_right_text', params.top_right_text);
  query.set('disposition', params.disposition ?? 'inline');
  if (params.transport_filters) query.set('transport_filters', params.transport_filters);
  if (params.generated_date) query.set('generated_date', params.generated_date);

  return `${api.defaults.baseURL}/reports/courier-summary/pdf?${query.toString()}`;
}

export function postReportPdfUrl(params: {
  delivered_from: string;
  report_period: string;
  subscription_end_date: string;
  generated_date?: string;
  disposition?: 'inline' | 'attachment';
}) {
  const query = new URLSearchParams();
  query.set('delivered_from', params.delivered_from);
  query.set('report_period', params.report_period);
  query.set('subscription_end_date', params.subscription_end_date);
  query.set('disposition', params.disposition ?? 'inline');
  if (params.generated_date) query.set('generated_date', params.generated_date);

  return `${api.defaults.baseURL}/reports/post/pdf?${query.toString()}`;
}

export function postLabelsReportPdfUrl(params: {
  delivered_from: string;
  subscription_end_date: string;
  label_text: string;
  disposition?: 'inline' | 'attachment';
}) {
  const query = new URLSearchParams();
  query.set('delivered_from', params.delivered_from);
  query.set('subscription_end_date', params.subscription_end_date);
  query.set('label_text', params.label_text);
  query.set('disposition', params.disposition ?? 'inline');

  return `${api.defaults.baseURL}/reports/post-labels/pdf?${query.toString()}`;
}

export function osSummaryReportPdfUrl(params: {
  delivered_from?: string;
  report_period: string;
  subscription_end_date: string;
  generated_date?: string;
  disposition?: 'inline' | 'attachment';
}) {
  const query = new URLSearchParams();
  if (params.delivered_from?.trim()) query.set('delivered_from', params.delivered_from.trim());
  query.set('report_period', params.report_period);
  query.set('subscription_end_date', params.subscription_end_date);
  query.set('disposition', params.disposition ?? 'inline');
  if (params.generated_date) query.set('generated_date', params.generated_date);

  return `${api.defaults.baseURL}/reports/os-summary/pdf?${query.toString()}`;
}

export function osLabelsReportPdfUrl(params: {
  delivered_from?: string;
  subscription_end_date: string;
  label_text: string;
  disposition?: 'inline' | 'attachment';
}) {
  const query = new URLSearchParams();
  if (params.delivered_from?.trim()) query.set('delivered_from', params.delivered_from.trim());
  query.set('subscription_end_date', params.subscription_end_date);
  query.set('label_text', params.label_text);
  query.set('disposition', params.disposition ?? 'inline');

  return `${api.defaults.baseURL}/reports/os-labels/pdf?${query.toString()}`;
}
