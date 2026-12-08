import { apiClient } from "./apiClient";
import type { HealthResponse } from "../types/health";

export async function fetchBackendHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>("/health");
  return data;
}
