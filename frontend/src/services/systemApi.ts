import type {
  HealthResponse,
  PlatformInfoResponse,
  ReadinessResponse
} from "../types/system";

async function parseJson<T>(response: Response): Promise<T> {
  return (await response.json()) as T;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch("/health");
  if (!response.ok) {
    throw new Error(`Health check failed (${response.status})`);
  }
  return parseJson<HealthResponse>(response);
}

export async function fetchReadiness(): Promise<ReadinessResponse> {
  const response = await fetch("/ready");
  if (!response.ok && response.status !== 503) {
    throw new Error(`Readiness check failed (${response.status})`);
  }
  return parseJson<ReadinessResponse>(response);
}

export async function fetchPlatformInfo(): Promise<PlatformInfoResponse> {
  const response = await fetch("/api/v1/info");
  if (!response.ok) {
    throw new Error(`Info request failed (${response.status})`);
  }
  return parseJson<PlatformInfoResponse>(response);
}
