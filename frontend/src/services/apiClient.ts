import axios, { AxiosError } from "axios";

const apiBaseUrl =
  import.meta.env.VITE_API_BASE_URL?.trim() || "http://localhost:8000/api/v1";

export interface ApiErrorShape {
  code: string;
  message: string;
  status?: number;
}

let accessTokenProvider: (() => string | null) | null = null;

/** Register a getter returning the active Supabase access token for Bearer auth. */
export function setAccessTokenProvider(provider: (() => string | null) | null): void {
  accessTokenProvider = provider;
}

/**
 * Centralized Axios client used by all frontend API service modules.
 * Page components must import domain APIs from src/services/, never axios directly.
 */
export const apiClient = axios.create({
  baseURL: apiBaseUrl,
  timeout: 15000,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  const token = accessTokenProvider?.();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<{ error?: { code?: string; message?: string }; detail?: string }>) => {
    const normalized: ApiErrorShape = {
      code: error.response?.data?.error?.code ?? "NETWORK_ERROR",
      message:
        error.response?.data?.error?.message ??
        error.response?.data?.detail ??
        error.message ??
        "Unable to reach GramaKart API.",
      status: error.response?.status,
    };
    return Promise.reject(normalized);
  }
);
