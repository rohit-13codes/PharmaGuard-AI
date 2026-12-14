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
import type {
  SafetyReportDetailOut,
  SafetyReportListItem,
  SafetySummaryOut
} from "../types/api";

export function SafetyIntelligencePage() {
  const { selectedMedicineId, selectedMedicineName } = useAuth();
  const [q, setQ] = useState("");
  const [reaction, setReaction] = useState("");
  const [serious, setSerious] = useState("");
  const [reports, setReports] = useState<SafetyReportListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [summary, setSummary] = useState<SafetySummaryOut | null>(null);
  const [detail, setDetail] = useState<SafetyReportDetailOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [repResp, sumResp] = await Promise.all([
        platformApi.listSafetyReports({
          medicineId: selectedMedicineId || undefined,
          q: q || undefined,
          reaction: reaction || undefined,
          serious: serious || undefined
        }),
        platformApi.getSafetySummary(selectedMedicineId || undefined)
      ]);
      setReports(repResp.items);
      setTotal(repResp.total);
      setSummary(sumResp);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load safety reports."
      );
    } finally {
      setLoading(false);
    }
  }, [selectedMedicineId, q, reaction, serious]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleFilter = (e: FormEvent) => {
    e.preventDefault();
    void load();
  };

  const inspectReport = async (id: string) => {
    try {
      setDetail(await platformApi.getSafetyReport(id));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load report detail."
      );
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold">Safety Intelligence</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Inspect deduplicated adverse-event reports
          {selectedMedicineName ? ` for ${selectedMedicineName}` : ""}, reaction
          patterns, missingness, and source records.
        </p>
      </div>

      <form
        onSubmit={handleFilter}
        className="grid gap-3 sm:grid-cols-4 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
      >
        <input
          type="text"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Medicine filter"
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
        />
        <input
          type="text"
          value={reaction}
          onChange={(e) => setReaction(e.target.value)}
          placeholder="Reaction term"
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
        />
        <select
          value={serious}
          onChange={(e) => setSerious(e.target.value)}
          aria-label="Seriousness filter"
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
        >
          <option value="">All seriousness</option>
          <option value="true">Serious only</option>
          <option value="false">Non-serious only</option>
        </select>
        <button
          type="submit"
          className="rounded-lg bg-sky-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-sky-700 cursor-pointer"
        >
          Apply Filters
        </button>
      </form>

      {summary && (
        <div className="grid gap-3 sm:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <p className="text-xs text-slate-500">Denominator (N)</p>
            <p className="text-lg font-bold">{summary.denominator_reports}</p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <p className="text-xs text-slate-500">Serious / Non-Serious</p>
            <p className="text-lg font-bold">
              {summary.serious_reports} / {summary.non_serious_reports}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <p className="text-xs text-slate-500">Missing Date / Country</p>
            <p className="text-lg font-bold">
              {summary.missingness.missing_receive_date_count} /{" "}
              {summary.missingness.missing_country_count}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <p className="text-xs text-slate-500">Matching Reports</p>
            <p className="text-lg font-bold">{total}</p>
          </div>
        </div>
      )}

      {loading && <LoadingCard label="Loading safety reports..." />}
      {error && <ErrorAlert message={error} onRetry={() => void load()} />}

      {!loading && !error && reports.length === 0 && (
        <EmptyState
          title="No safety reports match filters"
          description="Clear filters or run Phase 3 openFDA ETL to load validated reports."
        />
      )}

      {!loading && !error && reports.length > 0 && (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                  <th className="py-2 pr-3">Report ID</th>
                  <th className="py-2 pr-3">Drugs</th>
                  <th className="py-2 pr-3">Reactions</th>
                  <th className="py-2 pr-3">Serious</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody>
                {reports.map((rep) => (
                  <tr
                    key={rep.id}
                    className="border-b border-slate-100 dark:border-slate-800/60"
                  >
                    <td className="py-2 pr-3 font-mono text-[11px]">
                      {rep.external_report_id} v{rep.report_version}
                    </td>
                    <td className="py-2 pr-3">{rep.drug_names.join(", ")}</td>
                    <td className="py-2 pr-3">
                      {rep.reaction_terms.join(", ")}
                    </td>
                    <td className="py-2 pr-3">
                      <Badge tone={rep.serious ? "rose" : "slate"}>
                        {rep.serious === null
                          ? "Unknown"
                          : rep.serious
                            ? "Yes"
                            : "No"}
                      </Badge>
                    </td>
                    <td className="py-2">
                      <button
                        type="button"
                        onClick={() => void inspectReport(rep.id)}
                        className="text-sky-600 hover:underline cursor-pointer"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            {!detail ? (
              <p className="text-xs text-slate-500">
                Select a report to view raw vs. normalized terms, version
                history, outcomes, and source provenance.
              </p>
            ) : (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold">
                    Report {detail.external_report_id} (v{detail.report_version})
                  </h3>
                  <Badge tone="sky">
                    Versions: {detail.available_versions.join(", ")}
                  </Badge>
                </div>
                <p className="text-slate-500">
                  Receive Date: {detail.receive_date ?? "Missing"} • Country:{" "}
                  {detail.country ?? "Missing"} • Raw Ref:{" "}
                  {detail.raw_payload_ref}
                </p>
                <div>
                  <strong>Drugs:</strong>{" "}
                  {detail.drugs
                    .map(
                      (d) =>
                        `${d.raw_drug_name} (${d.mapping_method ?? "raw"})`
                    )
                    .join("; ")}
                </div>
                <div>
                  <strong>Reactions:</strong>{" "}
                  {detail.reactions.map((r) => r.raw_reaction_term).join(", ")}
                </div>
                <div>
                  <strong>Outcomes:</strong>{" "}
                  {detail.outcomes.length
                    ? detail.outcomes.map((o) => o.outcome_type).join(", ")
                    : "None flagged"}
                </div>
                <CaveatBanner items={[detail.safety_caveat]} />
              </div>
            )}
          </section>
        </div>
      )}

      {summary && <CaveatBanner items={summary.caveats} />}
    </div>
  );
}
