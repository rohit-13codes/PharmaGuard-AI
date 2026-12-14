import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Badge,
  EmptyState,
  ErrorAlert,
  LoadingCard
} from "../components/StatusStates";
import { useAuth } from "../hooks/useAuth";
import type { PageRoute } from "../layouts/AppShell";
import { platformApi } from "../services/platformApi";
import type { MedicineDetailOut, MedicineListItem } from "../types/api";

export function DrugExplorerPage({
  onNavigate
}: {
  onNavigate: (route: PageRoute) => void;
}) {
  const { setSelectedMedicine } = useAuth();
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<MedicineListItem[]>([]);
  const [selectedDetail, setSelectedDetail] = useState<MedicineDetailOut | null>(
    null
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const search = useCallback(async (q: string) => {
    setLoading(true);
    setError(null);
    try {
      const resp = await platformApi.searchMedicines(q);
      setItems(resp.items);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to search medicines."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void search("");
  }, [search]);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void search(query);
  };

  const inspectMedicine = async (id: string) => {
    setError(null);
    try {
      const detail = await platformApi.getMedicine(id);
      setSelectedDetail(detail);
      setSelectedMedicine(detail.id, detail.preferred_name);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load medicine details."
      );
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold">Drug Explorer</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Search normalized medicines by generic name, brand name, or RxCUI and
          inspect source mappings.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="flex gap-2">
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search e.g. Ibuprofen or RxCUI 5640"
          className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-sky-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-white"
        />
        <button
          type="submit"
          className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-medium text-white hover:bg-sky-700 cursor-pointer"
        >
          Search
        </button>
      </form>

      {loading && <LoadingCard label="Searching normalized medicines..." />}
      {error && <ErrorAlert message={error} onRetry={() => void search(query)} />}

      {!loading && !error && items.length === 0 && (
        <EmptyState
          title="No medicines found"
          description="Try another generic name or ingest RxNorm seed data in Phase 2/3."
        />
      )}

      {!loading && !error && items.length > 0 && (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h3 className="text-sm font-semibold mb-3">
              Normalized Concepts ({items.length})
            </h3>
            <ul className="divide-y divide-slate-100 dark:divide-slate-800">
              {items.map((med) => (
                <li
                  key={med.id}
                  className="flex items-center justify-between py-2.5 gap-3"
                >
                  <div>
                    <p className="text-sm font-medium">{med.preferred_name}</p>
                    <p className="text-xs text-slate-500">
                      RxCUI: {med.rxcui ?? "Unmapped"} •{" "}
                      {med.is_generic ? "Generic" : "Branded"}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => void inspectMedicine(med.id)}
                    className="rounded-lg border border-slate-200 px-3 py-1 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800 cursor-pointer"
                  >
                    Inspect
                  </button>
                </li>
              ))}
            </ul>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            {!selectedDetail ? (
              <p className="text-xs text-slate-500">
                Select a medicine to inspect its normalized identity, active
                ingredients, identifiers, and drill-downs.
              </p>
            ) : (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="text-base font-semibold">
                      {selectedDetail.preferred_name}
                    </h3>
                    <p className="text-xs text-slate-500">
                      Key: {selectedDetail.normalized_key} • RxCUI:{" "}
                      {selectedDetail.rxcui ?? "N/A"}
                    </p>
                  </div>
                  <Badge tone="sky">
                    {selectedDetail.provenance.source_key ?? "terminology"}
                  </Badge>
                </div>

                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Ingredients
                  </h4>
                  {selectedDetail.ingredients.length === 0 ? (
                    <p className="mt-1 text-xs text-slate-500">
                      No ingredient rows recorded.
                    </p>
                  ) : (
                    <ul className="mt-1 space-y-1 text-xs">
                      {selectedDetail.ingredients.map((ing) => (
                        <li key={ing.ingredient_name}>
                          {ing.ingredient_name}{" "}
                          {ing.ingredient_rxcui
                            ? `(RxCUI ${ing.ingredient_rxcui})`
                            : ""}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    External Identifiers
                  </h4>
                  <div className="mt-1 flex flex-wrap gap-1.5">
                    {selectedDetail.identifiers.map((ident) => (
                      <Badge key={`${ident.id_type}-${ident.id_value}`}>
                        {ident.id_type}: {ident.id_value}
                      </Badge>
                    ))}
                  </div>
                </div>

                <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
                  <button
                    type="button"
                    onClick={() => onNavigate("safety")}
                    className="rounded-lg bg-sky-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-sky-700 cursor-pointer"
                  >
                    View Safety Reports
                  </button>
                  <button
                    type="button"
                    onClick={() => onNavigate("signals")}
                    className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 cursor-pointer"
                  >
                    View Signals
                  </button>
                  <button
                    type="button"
                    onClick={() => onNavigate("graph")}
                    className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 cursor-pointer"
                  >
                    Explore Graph
                  </button>
                </div>
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
