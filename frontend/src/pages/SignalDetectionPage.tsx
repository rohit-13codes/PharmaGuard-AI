import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Badge,
  CaveatBanner,
  EmptyState,
  ErrorAlert,
  LoadingCard
} from "../components/StatusStates";
import { useAuth } from "../hooks/useAuth";
import { platformApi } from "../services/platformApi";
import type { SafetySignalOut } from "../types/api";

export function SignalDetectionPage() {
  const { hasAnyRole, selectedMedicineId, selectedMedicineName } = useAuth();
  const canCompute = hasAnyRole("analyst", "researcher", "admin");

  const [signals, setSignals] = useState<SafetySignalOut[]>([]);
  const [minCount, setMinCount] = useState(3);
  const [minRatio, setMinRatio] = useState(2.0);
  const [thresholdOnly, setThresholdOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [computing, setComputing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadSignals = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await platformApi.listSignals(
        selectedMedicineId || undefined,
        thresholdOnly
      );
      setSignals(resp.items);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load safety signals."
      );
    } finally {
      setLoading(false);
    }
  }, [selectedMedicineId, thresholdOnly]);

  useEffect(() => {
    void loadSignals();
  }, [loadSignals]);

  const handleCompute = async (e: FormEvent) => {
    e.preventDefault();
    setComputing(true);
    setError(null);
    try {
      await platformApi.computeSignals({
        medicine_id: selectedMedicineId || null,
        metric_types: ["PRR", "ROR"],
        min_count: minCount,
        min_ratio: minRatio
      });
      await loadSignals();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Signal computation failed."
      );
    } finally {
      setComputing(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold">Signal Detection (PRR &amp; ROR)</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Inspect transparent 2×2 contingency counts, 95% confidence intervals,
          and statistical thresholds
          {selectedMedicineName ? ` for ${selectedMedicineName}` : ""}.
        </p>
      </div>

      {canCompute && (
        <form
          onSubmit={handleCompute}
          className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
        >
          <div>
            <label
              htmlFor="sig-min-count"
              className="block text-xs font-medium text-slate-600 dark:text-slate-300"
            >
              Min Count (a)
            </label>
            <input
              id="sig-min-count"
              type="number"
              min={1}
              max={100}
              value={minCount}
              onChange={(e) => setMinCount(Number(e.target.value))}
              className="mt-1 w-24 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div>
            <label
              htmlFor="sig-min-ratio"
              className="block text-xs font-medium text-slate-600 dark:text-slate-300"
            >
              Min PRR/ROR
            </label>
            <input
              id="sig-min-ratio"
              type="number"
              min={1}
              step={0.5}
              value={minRatio}
              onChange={(e) => setMinRatio(Number(e.target.value))}
              className="mt-1 w-24 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <label className="flex items-center gap-2 text-xs">
            <input
              type="checkbox"
              checked={thresholdOnly}
              onChange={(e) => setThresholdOnly(e.target.checked)}
            />
            Threshold met only
          </label>
          <button
            type="submit"
            disabled={computing}
            className="rounded-lg bg-sky-600 px-4 py-2 text-xs font-medium text-white hover:bg-sky-700 disabled:opacity-60 cursor-pointer"
          >
            {computing ? "Computing..." : "Run PRR / ROR Analysis"}
          </button>
        </form>
      )}

      {loading && <LoadingCard label="Loading disproportionality signals..." />}
      {error && <ErrorAlert message={error} onRetry={() => void loadSignals()} />}

      {!loading && !error && signals.length === 0 && (
        <EmptyState
          title="No signals computed yet"
          description="Use 'Run PRR / ROR Analysis' (Analyst+) after loading validated safety reports."
        />
      )}

      {!loading && !error && signals.length > 0 && (
        <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                <th className="py-2 pr-3">Medicine</th>
                <th className="py-2 pr-3">Reaction</th>
                <th className="py-2 pr-3">Metric</th>
                <th className="py-2 pr-3">2×2 (a/b/c/d)</th>
                <th className="py-2 pr-3">Estimate (95% CI)</th>
                <th className="py-2">Threshold</th>
              </tr>
            </thead>
            <tbody>
              {signals.map((sig) => (
                <tr
                  key={sig.id}
                  className="border-b border-slate-100 dark:border-slate-800/60"
                >
                  <td className="py-2 pr-3 font-medium">{sig.medicine_name}</td>
                  <td className="py-2 pr-3">{sig.reaction_term}</td>
                  <td className="py-2 pr-3">
                    <Badge tone="sky">{sig.metric_type}</Badge>
                  </td>
                  <td className="py-2 pr-3 font-mono text-[11px]">
                    {sig.a_count} / {sig.b_count} / {sig.c_count} / {sig.d_count}
                  </td>
                  <td className="py-2 pr-3 tabular-nums">
                    {sig.estimate !== null
                      ? `${sig.estimate.toFixed(2)} (${sig.ci_lower_95?.toFixed(2)}–${sig.ci_upper_95?.toFixed(2)})`
                      : "Null (guard)"}
                  </td>
                  <td className="py-2">
                    <Badge tone={sig.threshold_met ? "amber" : "slate"}>
                      {sig.threshold_met ? "Signal Flagged" : "Below Threshold"}
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      <CaveatBanner
        items={[
          "Disproportionality metrics (PRR/ROR) measure reporting association in spontaneous reports; they do not establish causality, incidence, or comparative drug risk."
        ]}
      />
    </div>
  );
}
