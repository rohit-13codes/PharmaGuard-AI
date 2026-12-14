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
import type { InteractionSearchResponse } from "../types/api";

export function DrugInteractionsPage() {
  const { selectedMedicineId, selectedMedicineName } = useAuth();
  const [query, setQuery] = useState("");
  const [includeNlp, setIncludeNlp] = useState(false);
  const [data, setData] = useState<InteractionSearchResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(
        await platformApi.searchInteractions({
          medicineA: selectedMedicineId || undefined,
          q: query || undefined,
          includeNlpCandidates: includeNlp
        })
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load interactions."
      );
    } finally {
      setLoading(false);
    }
  }, [selectedMedicineId, query, includeNlp]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold">Drug Interactions</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Curated drug interaction and SIDER side-effect evidence
          {selectedMedicineName ? ` for ${selectedMedicineName}` : ""}, strictly
          separated from unvalidated NLP candidate co-mentions.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
      >
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search medicine or evidence text"
          className="flex-1 min-w-[200px] rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
        />
        <label className="flex items-center gap-2 text-xs">
          <input
            type="checkbox"
            checked={includeNlp}
            onChange={(e) => setIncludeNlp(e.target.checked)}
          />
          Show unvalidated NLP candidates separately
        </label>
        <button
          type="submit"
          className="rounded-lg bg-sky-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-sky-700 cursor-pointer"
        >
          Search
        </button>
      </form>

      {loading && <LoadingCard label="Loading interaction evidence..." />}
      {error && <ErrorAlert message={error} onRetry={() => void load()} />}

      {!loading && !error && data && (
        <div className="space-y-6">
          <section className="space-y-3">
            <h3 className="text-sm font-semibold">
              Curated Interaction &amp; Side-Effect References (
              {data.total_curated})
            </h3>
            {data.curated_interactions.length === 0 ? (
              <EmptyState
                title="No curated interactions found"
                description="Ingest SIDER or curated interaction references to populate this view."
              />
            ) : (
              <div className="grid gap-3 md:grid-cols-2">
                {data.curated_interactions.map((item) => (
                  <article
                    key={item.id}
                    className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 space-y-1.5"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone="emerald">Curated Reference</Badge>
                      <Badge>{item.classification}</Badge>
                    </div>
                    <p className="text-sm font-semibold">
                      {item.medicine_a_name}
                      {item.medicine_b_name
                        ? ` ↔ ${item.medicine_b_name}`
                        : item.adverse_event_term
                          ? ` → ${item.adverse_event_term}`
                          : ""}
                    </p>
                    <p className="text-xs text-slate-600 dark:text-slate-300">
                      {item.evidence_text}
                    </p>
                    <p className="text-[11px] text-slate-500">
                      Source: {item.provenance.source_name ?? "Curated"}{" "}
                      {item.provenance.source_version ?? ""}
                    </p>
                  </article>
                ))}
              </div>
            )}
          </section>

          {includeNlp && (
            <section className="space-y-3 rounded-xl border border-purple-200 bg-purple-50/50 p-4 dark:border-purple-900 dark:bg-purple-950/20">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-purple-900 dark:text-purple-200">
                  Unvalidated NLP Candidate Co-Mentions (
                  {data.nlp_candidates.length})
                </h3>
                <Badge tone="purple">Requires Human Review</Badge>
              </div>
              {data.nlp_candidates.length === 0 ? (
                <p className="text-xs text-slate-600 dark:text-slate-400">
                  No NLP candidate relations recorded for this filter.
                </p>
              ) : (
                <ul className="space-y-2 text-xs">
                  {data.nlp_candidates.map((cand) => (
                    <li
                      key={cand.extraction_id}
                      className="rounded-lg border border-purple-200 bg-white p-3 dark:border-purple-900 dark:bg-slate-900"
                    >
                      <span className="font-semibold">
                        {cand.subject_span} → {cand.object_span}
                      </span>{" "}
                      ({cand.relation_type}) • Status: {cand.review_status} •
                      Confidence: {cand.confidence.toFixed(2)}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          )}

          <CaveatBanner items={[data.safety_caveat]} />
        </div>
      )}
    </div>
  );
}
