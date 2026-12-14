import { useEffect, useState } from "react";
import {
  fetchHealth,
  fetchPlatformInfo,
  fetchReadiness
} from "../services/systemApi";
import type {
  HealthResponse,
  PlatformInfoResponse,
  ReadinessResponse
} from "../types/system";

export function SystemStatusPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [info, setInfo] = useState<PlatformInfoResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadStatus = async () => {
    setLoading(true);
    setError(null);
    try {
      const [h, r, i] = await Promise.all([
        fetchHealth(),
        fetchReadiness(),
        fetchPlatformInfo()
      ]);
      setHealth(h);
      setReadiness(r);
      setInfo(i);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to reach backend API."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadStatus();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
            System Health &amp; Environment Baseline
          </h2>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Verifies FastAPI backend connectivity and PostgreSQL / pgvector
            readiness.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadStatus()}
          className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-medium text-white hover:bg-sky-700 cursor-pointer"
        >
          Refresh Checks
        </button>
      </div>

      {loading && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
          Checking backend services...
        </div>
      )}

      {!loading && error && (
        <div
          role="alert"
          className="rounded-xl border border-red-200 bg-red-50 p-6 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/50 dark:text-red-200"
        >
          <strong>Backend unreachable:</strong> {error}
        </div>
      )}

      {!loading && !error && (
        <div className="grid gap-4 md:grid-cols-2">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-200">
              API Liveness (/health)
            </h3>
            <p className="mt-2 text-2xl font-bold text-emerald-700 dark:text-emerald-400">
              {health?.status.toUpperCase()}
            </p>
            <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
              Version {health?.version} • Environment: {health?.environment}
            </p>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-200">
              Database Readiness (/ready)
            </h3>
            <p
              className={`mt-2 text-2xl font-bold ${
                readiness?.status === "ready"
                  ? "text-emerald-700 dark:text-emerald-400"
                  : "text-amber-700 dark:text-amber-400"
              }`}
            >
              {readiness?.status.toUpperCase()}
            </p>
            <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
              {readiness?.database.detail}
            </p>
          </section>
        </div>
      )}

      {info && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-200">
            Intended Use &amp; Safety Caveat
          </h3>
          <p className="mt-1 text-sm text-slate-700 dark:text-slate-300">
            {info.intended_use}
          </p>
          <p className="mt-2 text-xs text-slate-600 dark:text-slate-400">
            {info.safety_disclaimer}
          </p>
        </section>
      )}
    </div>
  );
}
