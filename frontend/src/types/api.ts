export type HealthResponse = {
  status: string;
  database: string;
};

export type PaginatedResponse<T> = {
  items: T[];
  total: number;
  skip: number;
  limit: number | null;
};

export type ExcelPreviewRow = Record<string, string | number | boolean | null>;

export type ExcelPreviewResponse = {
  filename: string;
  columns: string[];
  rows: ExcelPreviewRow[];
  total_rows: number;
  preview_rows: number;
};

export type ExcelImportRowsResponse = {
  filename: string;
  columns: string[];
  rows: ExcelPreviewRow[];
  total_rows: number;
};

export type ImportValidationRowStatus = 'Review Required' | 'New' | 'Renewal';

export type ImportValidationRow = {
  row_number: number;
  status: ImportValidationRowStatus;
  original_data: ExcelPreviewRow;
  cleaned_data: ExcelPreviewRow;
  errors: string[];
  observations: string[];
};

export type ImportValidationResponse = {
  filename: string;
  mapping: Record<string, string>;
  summary: {
    total_rows: number;
    review_required_rows: number;
    new_rows: number;
    renewal_rows: number;
  };
  rows: ImportValidationRow[];
  checks_followed: string[];
};

export type ImportCommitRow = {
  row_number: number;
  status: 'New' | 'Renewal';
  values: ExcelPreviewRow;
};

export type ImportCommitResult = {
  row_number: number | null;
  status: 'success' | 'failed';
  action: 'created' | 'updated' | null;
  error: string | null;
};

export type ImportCommitResponse = {
  summary: {
    requested_rows: number;
    success_count: number;
    failed_count: number;
  };
  results: ImportCommitResult[];
};

export type SubscriptionExistsResponse = {
  subscription_no: string;
  exists: boolean;
};

export type Center = {
  Center?: string;
  Remarks3?: string | null;
  DeliveredAt?: string | null;
  DeliveredFrom?: string | null;
  Transport?: string | null;
  CoordinatorName?: string | null;
  CoordinatorMobNo?: string | null;
  CoordinatorEmail?: string | null;
};

export type CenterCreate = {
  Center: string;
  Remarks3?: string | null;
  DeliveredAt?: string | null;
  DeliveredFrom?: string | null;
  Transport?: string | null;
  CoordinatorName?: string | null;
  CoordinatorMobNo?: string | null;
  CoordinatorEmail?: string | null;
};

export type Subscription = ExcelPreviewRow & {
  Subscription_No?: string;
  Receipt_No?: string | null;
  Subscription_Type?: string | null;
  Language?: string | null;
  Title?: string | null;
  FName?: string | null;
  MName?: string | null;
  LName?: string | null;
  Center?: string | null;
  City?: string | null;
  State?: string | null;
  Country?: string | null;
  Pin?: string | null;
  MobileNo?: string | null;
  Sub_StartDate?: string | null;
  Sub_ExpDate?: string | null;
  ACC?: string | null;
  SubStopStatus?: string | null;
};

export type SubscriptionCreate = Subscription & {
  Subscription_No: string;
  Receipt_No: string;
  Subscription_Type: string;
  Language: string;
  Title: string;
  FName: string;
  LName: string;
  Center: string;
  City: string;
  State: string;
  Country: string;
  Pin: string;
  Booked_at_center: string;
  Subscription_No_of_year: string;
  ACC: string;
};
