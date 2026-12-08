export interface DatabaseHealth {
  configured: boolean;
  status: "not_configured" | "connected" | "unreachable";
  detail?: string;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  database: DatabaseHealth;
}
