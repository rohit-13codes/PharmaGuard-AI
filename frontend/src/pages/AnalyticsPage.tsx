import { useCallback, useEffect, useState } from "react";
import { BarChartCard } from "../components/BarChartCard";
import {
  CaveatBanner,
  ErrorAlert,
  LoadingCard
} from "../components/StatusStates";
import { useAuth } from "../hooks/useAuth";
import { platformApi } from "../services/platformApi";
import type { SafetySummaryOut } from "../types/api";

export function AnalyticsPage() {
  const { hasAnyRole, selectedMedicineId, selectedMedicineName } = useAuth();
  const canExport = hasAnyRole("analyst", "researcher", "admin");

  const [summary, setSummary] = useState<SafetySummaryOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [exportMessage, setExportMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setSummary(
        await platformApi.getSafetySummary(selectedMedicineId || undefined)
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load analytics."
      );
    } finally {
      setLoading(false);
    }
  }, [selectedMedicineId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleExport = async (format: "json" | "csv") => {
    setExportMessage(null);
    setError(null);
    try {
      const payload = await platformApi.exportSafetySummary({
        format,
        medicine_id: selectedMedicineId || null
      });
      const content =
        typeof payload === "string"
          ? payload
          : JSON.stringify(payload, null, 2);
      const blob = new Blob([content], {
        type: format === "csv" ? "text/csv" : "application/json"
      });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `pharmaguard_safety_summary.${format}`;
      link.click();
      URL.revokeObjectURL(url);
      setExportMessage(
        `Exported reproducible ${format.toUpperCase()} summary with source provenance and caveats.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed.");
    }
  };

  if (loading) return <LoadingCard label="Loading pharmaceutical analytics..." />;
  if (error) return <ErrorAlert message={error} onRetry={() => void load()} />;
  if (!summary) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold">Pharmaceutical Analytics</h2>
          <p className="text-xs text-slate-600 dark:text-slate-400">
            Descriptive reaction distributions and time trends
            {selectedMedicineName ? ` for ${selectedMedicineName}` : ""} with
            explicit denominators and reproducible exports.
          </p>
        </div>

        {canExport && (
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => void handleExport("json")}
              className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 cursor-pointer"
            >
              Export JSON
            </button>
            <button
              type="button"
              onClick={() => void handleExport("csv")}
              className="rounded-lg bg-sky-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-sky-700 cursor-pointer"
            >
              Export CSV
            </button>
          </div>
        )}
      </div>

      {exportMessage && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
          {exportMessage}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <BarChartCard
          title="Top Reported Reactions"
          unitLabel="Deduplicated Reports"
          denominator={summary.denominator_reports}
          sourceNote="Source: Validated openFDA/FAERS deduplicated reports (is_latest_version = true)."
          items={summary.top_reactions.map((r) => ({
            label: r.reaction_term,
            value: r.report_count
          }))}
        />

        <BarChartCard
          title="Monthly Reporting Trend"
          unitLabel="Reports / Month"
          denominator={summary.denominator_reports}
          sourceNote={`Missing receive_date: ${summary.missingness.missing_receive_date_count} report(s).`}
          items={summary.monthly_trend.map((m) => ({
            label: m.month,
            value: m.report_count
          }))}
        />
      </div>

      <CaveatBanner items={summary.caveats} />
    </div>
  );
}
