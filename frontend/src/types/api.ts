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

export type ExcelRowColor = 'yellow' | 'green' | null;

export type ExcelImportRowsResponse = {
  filename: string;
  columns: string[];
  rows: ExcelPreviewRow[];
  row_colors?: ExcelRowColor[];
  total_rows: number;
};

export type ExcelDownloadPayload = {
  filename: string;
  content_type: string;
  base64: string;
};

export type SubscriptionClassification = 'new' | 'renewal';
export type RowClassification = SubscriptionClassification | 'unclassified';
export type RenewalRowStatus = 'committed' | 'issue' | 'failed' | 'pending';

export type UnclassifiedExcelRow = {
  key: string;
  source_file: string;
  row_number: number;
  subscription_type: string | number | boolean | null;
  reason: 'missing_column' | 'empty' | 'unrecognized' | 'manual';
  subscription_no: string | number | boolean | null;
  receipt_no: string | number | boolean | null;
  name: string | null;
  center: string | number | boolean | null;
  city: string | number | boolean | null;
  mobile: string | number | boolean | null;
};

export type ExcelSegregationResponse = {
  summary: {
    files: number;
    total_rows: number;
    new_rows: number;
    renewal_rows: number;
    unclassified_rows: number;
    skipped_rows: number;
  };
  source_files: {
    filename: string;
    total_rows: number;
    new_rows: number;
    renewal_rows: number;
    unclassified_rows: number;
    has_subscription_type_column: boolean;
  }[];
  new: {
    columns: string[];
    rows: ExcelPreviewRow[];
    total_rows: number;
    download: ExcelDownloadPayload;
  };
  renewal: {
    columns: string[];
    rows: ExcelPreviewRow[];
    total_rows: number;
    download: ExcelDownloadPayload;
  };
  unclassified_rows: UnclassifiedExcelRow[];
  skipped_rows: ExcelPreviewRow[];
};

export type ExcelValidationType = 'new' | 'renew';

export type ExcelValidationRule = {
  id: string;
  flow: ExcelValidationType;
  field: string;
  fields?: string[];
  any_of_field_groups?: { fields: string[]; label: string }[];
  label: string;
  operation: string;
  expected_value?: string;
  allowed_values?: string[];
  country_field?: string;
  database_table?: string;
  database_column?: string;
};

export type ExcelValidationError = {
  rule_id: string;
  field: string;
  message: string;
};

export type ExcelValidationRow = {
  row_number: number;
  values: ExcelPreviewRow;
  errors: ExcelValidationError[];
  error_messages: string[];
  has_error: boolean;
};

export type ExcelValidationResponse = {
  filename: string;
  validation_type: ExcelValidationType;
  columns: string[];
  rows: ExcelValidationRow[];
  summary: {
    total_rows: number;
    valid_rows: number;
    invalid_rows: number;
    rules: ExcelValidationRule[];
  };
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
  Renewal_No?: string | null;
  Language?: string | null;
  Title?: string | null;
  FName?: string | null;
  MName?: string | null;
  LName?: string | null;
  Address?: string | null;
  Center?: string | null;
  City?: string | null;
  State?: string | null;
  Country?: string | null;
  Pin?: string | null;
  Contact_Person?: string | null;
  PhoneNo?: string | null;
  MobileNo?: string | null;
  Booked_at_center?: string | null;
  Subscription_No_of_year?: string | null;
  Sub_StartDate?: string | null;
  Sub_ExpDate?: string | null;
  Sub_NoOfCopies?: string | null;
  Copy_Issued?: string | null;
  Comments?: string | null;
  Remarks?: string | null;
  ACC?: string | null;
  Remarks2?: string | null;
  Remarks3?: string | null;
  DeliveredAt?: string | null;
  DeliveredFrom?: string | null;
  Transport?: string | null;
  AbbL?: string | null;
  AbblLastCopy?: string | null;
  SubStopStatus?: string | null;
  SubStopComment?: string | null;
  ReceiptDate?: string | null;
  LoginUser?: string | null;
  LastUpdatedDate?: string | null;
  SadhakEmailid?: string | null;
  MCCordName?: string | null;
  MCCordPhno?: string | null;
  MCCordEmailid?: string | null;
  DataVerificationLogin?: string | null;
  DataVerificationDate?: string | null;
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
