import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Badge,
  CaveatBanner,
  EmptyState,
  ErrorAlert,
  LoadingCard
} from "../components/StatusStates";
import { platformApi } from "../services/platformApi";
import type { ClinicalTrialOut, PublicationOut } from "../types/api";

export function ClinicalResearchPage() {
  const [query, setQuery] = useState("");
  const [oaOnly, setOaOnly] = useState(false);
  const [hasResultsOnly, setHasResultsOnly] = useState(false);
  const [pubs, setPubs] = useState<PublicationOut[]>([]);
  const [trials, setTrials] = useState<ClinicalTrialOut[]>([]);
  const [bibtex, setBibtex] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [pResp, tResp] = await Promise.all([
        platformApi.listPublications(query, oaOnly),
        platformApi.listTrials(query, hasResultsOnly ? true : undefined)
      ]);
      setPubs(pResp.items);
      setTrials(tResp.items);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load research records."
      );
    } finally {
      setLoading(false);
    }
  }, [query, oaOnly, hasResultsOnly]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void load();
  };

  const showCitation = async (pubId: string) => {
    try {
      const resp = await platformApi.getCitation(pubId);
      setBibtex(resp.bibtex);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to fetch citation."
      );
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold">Clinical Research</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Search PubMed / PMC Open Access publications and ClinicalTrials.gov
          studies with explicit protocol vs. posted-results distinction.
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
          placeholder="Search keyword, PMID, or NCT ID"
          className="flex-1 min-w-[200px] rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
        />
        <label className="flex items-center gap-1.5 text-xs">
          <input
            type="checkbox"
            checked={oaOnly}
            onChange={(e) => setOaOnly(e.target.checked)}
          />
          Open Access only
        </label>
        <label className="flex items-center gap-1.5 text-xs">
          <input
            type="checkbox"
            checked={hasResultsOnly}
            onChange={(e) => setHasResultsOnly(e.target.checked)}
          />
          Trials with posted results
        </label>
        <button
          type="submit"
          className="rounded-lg bg-sky-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-sky-700 cursor-pointer"
        >
          Search
        </button>
      </form>

      {bibtex && (
        <div className="rounded-xl border border-sky-200 bg-sky-50 p-4 text-xs dark:border-sky-800 dark:bg-sky-950/40">
          <div className="flex justify-between items-center">
            <strong>BibTeX Citation</strong>
            <button
              type="button"
              onClick={() => setBibtex(null)}
              className="text-sky-700 hover:underline cursor-pointer"
            >
              Close
            </button>
          </div>
          <pre className="mt-2 overflow-x-auto font-mono text-[11px]">
            {bibtex}
          </pre>
        </div>
      )}

      {loading && <LoadingCard label="Searching literature and trials..." />}
      {error && <ErrorAlert message={error} onRetry={() => void load()} />}

      {!loading && !error && (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="space-y-3">
            <h3 className="text-sm font-semibold">
              Peer-Reviewed Publications ({pubs.length})
            </h3>
            {pubs.length === 0 ? (
              <EmptyState
                title="No publications found"
                description="Run PubMed ingestion/ETL or broaden your search."
              />
            ) : (
              pubs.map((pub) => (
                <article
                  key={pub.id}
                  className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 space-y-2"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="sky">Peer-Reviewed Publication</Badge>
                    {pub.is_open_access && (
                      <Badge tone="emerald">Open Access</Badge>
                    )}
                    {pub.pmid && <Badge>PMID {pub.pmid}</Badge>}
                  </div>
                  <h4 className="text-sm font-semibold">{pub.title}</h4>
                  {pub.abstract && (
                    <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-3">
                      {pub.abstract}
                    </p>
                  )}
                  <div className="flex items-center justify-between pt-1 text-xs">
                    <a
                      href={pub.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-sky-600 hover:underline"
                    >
                      View Source Record
                    </a>
                    <button
                      type="button"
                      onClick={() => void showCitation(pub.id)}
                      className="text-slate-600 hover:underline dark:text-slate-300 cursor-pointer"
                    >
                      BibTeX Citation
                    </button>
                  </div>
                </article>
              ))
            )}
          </section>

          <section className="space-y-3">
            <h3 className="text-sm font-semibold">
              ClinicalTrials.gov Records ({trials.length})
            </h3>
            {trials.length === 0 ? (
              <EmptyState
                title="No clinical trials found"
                description="Run ClinicalTrials.gov ingestion/ETL or broaden your search."
              />
            ) : (
              trials.map((trial) => (
                <article
                  key={trial.id}
                  className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 space-y-2"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge
                      tone={
                        trial.record_type === "posted_trial_results"
                          ? "emerald"
                          : "amber"
                      }
                    >
                      {trial.record_type === "posted_trial_results"
                        ? "Posted Trial Results"
                        : "Registered Protocol"}
                    </Badge>
                    <Badge>{trial.nct_id}</Badge>
                    <Badge>{trial.status}</Badge>
                  </div>
                  <h4 className="text-sm font-semibold">{trial.title}</h4>
                  <p className="text-xs text-slate-500">
                    Conditions: {trial.conditions.join(", ") || "N/A"} •
                    Interventions: {trial.interventions.join(", ") || "N/A"}
                  </p>
                  <a
                    href={trial.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-block text-xs text-sky-600 hover:underline"
                  >
                    View on ClinicalTrials.gov
                  </a>
                </article>
              ))
            )}
          </section>
        </div>
      )}

      <CaveatBanner
        items={[
          "A registered trial is not necessarily completed or positive; abstracts and registry summaries are not substitutes for full critical appraisal."
        ]}
      />
    </div>
  );
}
