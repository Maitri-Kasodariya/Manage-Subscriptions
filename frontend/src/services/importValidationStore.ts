import type { ImportValidationResponse } from '../types/api';

let latestValidation: ImportValidationResponse | null = null;

const latestImportValidationKey = 'latestImportValidation';

export function saveLatestImportValidation(validation: ImportValidationResponse) {
  latestValidation = validation;

  try {
    window.localStorage.setItem(latestImportValidationKey, JSON.stringify(validation));
  } catch {
    window.localStorage.removeItem(latestImportValidationKey);
  }
}

export function getLatestImportValidation() {
  if (latestValidation) return latestValidation;

  try {
    const rawValidation = window.localStorage.getItem(latestImportValidationKey);
    return rawValidation ? (JSON.parse(rawValidation) as ImportValidationResponse) : null;
  } catch {
    return null;
  }
}
