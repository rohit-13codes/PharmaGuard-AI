export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  environment: string;
}

export interface ReadinessCheck {
  configured: boolean;
  connected: boolean;
  pgvector_available: boolean | null;
  detail: string;
}

export interface ReadinessResponse {
  status: string;
  app_name: string;
  version: string;
  database: ReadinessCheck;
}

export interface PlatformInfoResponse {
  app_name: string;
  version: string;
  environment: string;
  intended_use: string;
  safety_disclaimer: string;
}
