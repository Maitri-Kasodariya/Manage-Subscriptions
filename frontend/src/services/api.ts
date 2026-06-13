import axios from 'axios';
import type {
  Center,
  ExcelImportRowsResponse,
  ExcelPreviewResponse,
  ImportCommitResponse,
  ImportCommitRow,
  HealthResponse,
  ImportValidationResponse,
  PaginatedResponse,
  Subscription,
  SubscriptionExistsResponse,
} from '../types/api';

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000',
  timeout: 60000,
});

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

export async function getSubscription(id: string) {
  const response = await api.get<Subscription>(`/subscriptions/${encodeURIComponent(id)}`);
  return response.data;
}

export async function uploadImportPreview(file: File) {
  const formData = new FormData();
  formData.append('file', file);

  const response = await api.post<ExcelPreviewResponse>('/imports/preview', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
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

export async function validateImportRows(file: File, mapping: Record<string, string>) {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('mapping', JSON.stringify(mapping));

  const response = await api.post<ImportValidationResponse>('/imports/validate', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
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
