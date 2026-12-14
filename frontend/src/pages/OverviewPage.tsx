import { useCallback, useEffect, useState } from "react";
import {
  Badge,
  CaveatBanner,
  ErrorAlert,
  LoadingCard
} from "../components/StatusStates";
import type { PageRoute } from "../layouts/AppShell";
import { platformApi } from "../services/platformApi";
import {
  fetchHealth,
  fetchPlatformInfo,
  fetchReadiness
} from "../services/systemApi";
import type {
  DatasetSummaryOut,
  PipelineRunOut,
  SafetySummaryOut
} from "../types/api";
import type {
  HealthResponse,
  PlatformInfoResponse,
  ReadinessResponse
} from "../types/system";

export function OverviewPage({
  onNavigate
}: {
  onNavigate: (route: PageRoute) => void;
}) {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [info, setInfo] = useState<PlatformInfoResponse | null>(null);
  const [datasets, setDatasets] = useState<DatasetSummaryOut[]>([]);
  const [runs, setRuns] = useState<PipelineRunOut[]>([]);
  const [summary, setSummary] = useState<SafetySummaryOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [h, r, i, ds, rn, sm] = await Promise.all([
        fetchHealth(),
        fetchReadiness(),
        fetchPlatformInfo(),
        platformApi.listDatasets(),
        platformApi.listPipelineRuns(1),
        platformApi.getSafetySummary()
      ]);
      setHealth(h);
      setReadiness(r);
      setInfo(i);
      setDatasets(ds);
      setRuns(rn.items.slice(0, 5));
      setSummary(sm);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load overview.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading) return <LoadingCard label="Loading workspace overview..." />;
  if (error) return <ErrorAlert message={error} onRetry={() => void load()} />;

  const ingestedCount = datasets.filter(
    (d) => d.ingestion_status === "ingested"
  ).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
            Research Workspace Overview
          </h2>
          <p className="text-xs text-slate-600 dark:text-slate-400">
            System health, dataset ingestion readiness, and quick module access.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => onNavigate("drugs")}
            className="rounded-lg bg-sky-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-sky-700 cursor-pointer"
          >
            Search Medicines
          </button>
          <button
            type="button"
            onClick={() => onNavigate("signals")}
            className="rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 cursor-pointer"
          >
            Signal Detection
          </button>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs text-slate-500">API Liveness (/health)</p>
          <p className="mt-1 text-xl font-bold text-emerald-700 dark:text-emerald-400">
            {health?.status.toUpperCase()}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            v{health?.version} • {health?.environment}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs text-slate-500">Database (/ready)</p>
          <p
            className={`mt-1 text-xl font-bold ${
              readiness?.status === "ready"
                ? "text-emerald-700 dark:text-emerald-400"
                : "text-amber-700 dark:text-amber-400"
            }`}
          >
            {readiness?.status.toUpperCase()}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            {readiness?.database.detail}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs text-slate-500">Deduplicated Safety Reports</p>
          <p className="mt-1 text-xl font-bold text-slate-900 dark:text-white">
            {summary?.denominator_reports ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Serious: {summary?.serious_reports ?? 0}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs text-slate-500">Catalogue Sources Ingested</p>
          <p className="mt-1 text-xl font-bold text-slate-900 dark:text-white">
            {ingestedCount} / {datasets.length}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Provenance tracked in dataset catalogue
          </p>
        </div>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold">Recent Pipeline Runs</h3>
          <button
            type="button"
            onClick={() => onNavigate("datasets")}
            className="text-xs font-medium text-sky-600 hover:underline cursor-pointer"
          >
            Open Dataset Manager →
          </button>
        </div>
        {runs.length === 0 ? (
          <p className="mt-3 text-xs text-slate-500">
            No ETL pipeline runs recorded yet.
          </p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                  <th className="py-2 pr-4">Pipeline</th>
                  <th className="py-2 pr-4">Run ID</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 pr-4">Validated / Raw</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((run) => (
                  <tr
                    key={run.id}
                    className="border-b border-slate-100 dark:border-slate-800/60"
                  >
                    <td className="py-2 pr-4 font-medium">{run.pipeline_name}</td>
                    <td className="py-2 pr-4 font-mono text-[11px]">
                      {run.external_run_id}
                    </td>
                    <td className="py-2 pr-4">
                      <Badge
                        tone={
                          run.status === "succeeded" ? "emerald" : "amber"
                        }
                      >
                        {run.status}
                      </Badge>
                    </td>
                    <td className="py-2 pr-4 tabular-nums">
                      {run.validated_count} / {run.raw_count}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {info && (
        <CaveatBanner
          title="Platform Intended Use"
          items={[info.intended_use, info.safety_disclaimer]}
        />
      )}
    </div>
  );
}
