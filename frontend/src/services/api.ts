import axios from 'axios';
import type {
  Center,
  ExcelPreviewResponse,
  HealthResponse,
  ImportValidationResponse,
  PaginatedResponse,
  Subscription,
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
