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
import type { NlpEvaluationOut, NlpExtractionOut } from "../types/api";

export function BiomedicalNlpPage() {
  const { hasAnyRole } = useAuth();
  const canModify = hasAnyRole("researcher", "admin");

  const [text, setText] = useState(
    "Concurrent warfarin with ibuprofen increased gastrointestinal bleeding risk, without anaphylaxis."
  );
  const [extractions, setExtractions] = useState<NlpExtractionOut[]>([]);
  const [evals, setEvals] = useState<NlpEvaluationOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [extResp, evalResp] = await Promise.all([
        platformApi.listNlpExtractions(),
        platformApi.getNlpEvaluations()
      ]);
      setExtractions(extResp.items);
      setEvals(evalResp);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load NLP data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleExtract = async (e: FormEvent) => {
    e.preventDefault();
    setRunning(true);
    setError(null);
    try {
      await platformApi.extractNlp(text);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Extraction failed.");
    } finally {
      setRunning(false);
    }
  };

  const handleReview = async (
    id: string,
    reviewStatus: "approved" | "rejected"
  ) => {
    try {
      await platformApi.reviewNlpExtraction(id, reviewStatus);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Review update failed.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold">Biomedical NLP</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Extract candidate biomedical entities and relations, review
          extractions, and inspect held-out precision/recall/F1 benchmarks.
        </p>
      </div>

      {canModify && (
        <form
          onSubmit={handleExtract}
          className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
        >
          <label
            htmlFor="nlp-input-text"
            className="block text-xs font-medium text-slate-700 dark:text-slate-300"
          >
            Biomedical Text / Abstract
          </label>
          <textarea
            id="nlp-input-text"
            rows={3}
            required
            value={text}
            onChange={(e) => setText(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white p-2.5 text-xs dark:border-slate-700 dark:bg-slate-800"
          />
          <button
            type="submit"
            disabled={running}
            className="rounded-lg bg-sky-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-sky-700 disabled:opacity-60 cursor-pointer"
          >
            {running ? "Extracting..." : "Run Baseline NER & Relation Extraction"}
          </button>
        </form>
      )}

      {evals && (
        <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold">
              Held-Out Evaluation ({evals.model_name} v{evals.model_version})
            </h3>
            <div className="flex gap-2">
              <Badge tone="emerald">
                Entity F1: {evals.overall_entity_metrics.f1.toFixed(2)}
              </Badge>
              <Badge tone="sky">
                Relation F1: {evals.relation_metrics.f1.toFixed(2)}
              </Badge>
            </div>
          </div>
          <div className="mt-3 grid gap-2 sm:grid-cols-3 text-xs">
            {evals.per_entity_metrics.map((m) => (
              <div
                key={m.label}
                className="rounded-lg border border-slate-100 p-2.5 dark:border-slate-800"
              >
                <p className="font-semibold">{m.label}</p>
                <p className="text-slate-500">
                  P: {m.precision.toFixed(2)} • R: {m.recall.toFixed(2)} • F1:{" "}
                  {m.f1.toFixed(2)}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}

      {loading && <LoadingCard label="Loading NLP extractions..." />}
      {error && <ErrorAlert message={error} onRetry={() => void load()} />}

      {!loading && !error && extractions.length === 0 && (
        <EmptyState
          title="No NLP extractions yet"
          description="Submit an abstract or biomedical text above to generate candidate extractions."
        />
      )}

      {!loading && !error && extractions.length > 0 && (
        <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                <th className="py-2 pr-3">Type</th>
                <th className="py-2 pr-3">Span</th>
                <th className="py-2 pr-3">Negated</th>
                <th className="py-2 pr-3">Confidence</th>
                <th className="py-2 pr-3">Review Status</th>
                {canModify && <th className="py-2">Actions</th>}
              </tr>
            </thead>
            <tbody>
              {extractions.map((ext) => (
                <tr
                  key={ext.id}
                  className="border-b border-slate-100 dark:border-slate-800/60"
                >
                  <td className="py-2 pr-3">
                    <Badge tone="purple">
                      {ext.relation_type ?? ext.entity_type}
                    </Badge>
                  </td>
                  <td className="py-2 pr-3 font-medium">{ext.text_span}</td>
                  <td className="py-2 pr-3">
                    {ext.negated ? <Badge tone="amber">Negated</Badge> : "No"}
                  </td>
                  <td className="py-2 pr-3 tabular-nums">
                    {ext.confidence.toFixed(2)}
                  </td>
                  <td className="py-2 pr-3">
                    <Badge
                      tone={
                        ext.review_status === "approved"
                          ? "emerald"
                          : ext.review_status === "rejected"
                            ? "rose"
                            : "slate"
                      }
                    >
                      {ext.review_status}
                    </Badge>
                  </td>
                  {canModify && (
                    <td className="py-2 flex gap-2">
                      <button
                        type="button"
                        onClick={() => void handleReview(ext.id, "approved")}
                        className="text-emerald-700 hover:underline cursor-pointer"
                      >
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleReview(ext.id, "rejected")}
                        className="text-rose-700 hover:underline cursor-pointer"
                      >
                        Reject
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      {evals && <CaveatBanner items={evals.limitations} />}
    </div>
  );
}
