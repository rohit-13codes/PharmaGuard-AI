import { useCallback, useEffect, useState } from "react";
import {
  Badge,
  ErrorAlert,
  LoadingCard
} from "../components/StatusStates";
import { platformApi } from "../services/platformApi";
import type { DatasetSummaryOut, PipelineRunOut } from "../types/api";

export function DatasetManagerPage() {
  const [datasets, setDatasets] = useState<DatasetSummaryOut[]>([]);
  const [runs, setRuns] = useState<PipelineRunOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ds, rn] = await Promise.all([
        platformApi.listDatasets(),
        platformApi.listPipelineRuns(1)
      ]);
      setDatasets(ds);
      setRuns(rn.items);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load datasets."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading) return <LoadingCard label="Loading dataset catalogue..." />;
  if (error) return <ErrorAlert message={error} onRetry={() => void load()} />;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold">Dataset Manager</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Inspect dataset catalogue sources, license terms, ingestion versions,
          and ETL validation reconciliation counts.
        </p>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 overflow-x-auto">
        <h3 className="text-sm font-semibold mb-3">
          Dataset Catalogue ({datasets.length})
        </h3>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
              <th className="py-2 pr-3">Source</th>
              <th className="py-2 pr-3">Priority</th>
              <th className="py-2 pr-3">Status</th>
              <th className="py-2 pr-3">Version</th>
              <th className="py-2">License</th>
            </tr>
          </thead>
          <tbody>
            {datasets.map((ds) => (
              <tr
                key={ds.source_key}
                className="border-b border-slate-100 dark:border-slate-800/60"
              >
                <td className="py-2 pr-3 font-medium">
                  <a
                    href={ds.official_url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-sky-600 hover:underline"
                  >
                    {ds.source_name}
                  </a>
                </td>
                <td className="py-2 pr-3">
                  <Badge tone={ds.priority === "P0" ? "sky" : "slate"}>
                    {ds.priority}
                  </Badge>
                </td>
                <td className="py-2 pr-3">
                  <Badge
                    tone={
                      ds.ingestion_status === "ingested" ? "emerald" : "slate"
                    }
                  >
                    {ds.ingestion_status}
                  </Badge>
                </td>
                <td className="py-2 pr-3">{ds.version_or_release_date}</td>
                <td className="py-2 text-slate-500">{ds.license_name}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 overflow-x-auto">
        <h3 className="text-sm font-semibold mb-3">
          Pipeline Runs ({runs.length})
        </h3>
        {runs.length === 0 ? (
          <p className="text-xs text-slate-500">No ETL runs logged yet.</p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                <th className="py-2 pr-3">Pipeline</th>
                <th className="py-2 pr-3">Run ID</th>
                <th className="py-2 pr-3">Raw</th>
                <th className="py-2 pr-3">Validated</th>
                <th className="py-2 pr-3">Rejected</th>
                <th className="py-2">Superseded</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((run) => (
                <tr
                  key={run.id}
                  className="border-b border-slate-100 dark:border-slate-800/60"
                >
                  <td className="py-2 pr-3 font-medium">{run.pipeline_name}</td>
                  <td className="py-2 pr-3 font-mono text-[11px]">
                    {run.external_run_id}
                  </td>
                  <td className="py-2 pr-3 tabular-nums">{run.raw_count}</td>
                  <td className="py-2 pr-3 tabular-nums">
                    {run.validated_count}
                  </td>
                  <td className="py-2 pr-3 tabular-nums">
                    {run.rejected_count}
                  </td>
                  <td className="py-2 tabular-nums">{run.superseded_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}
