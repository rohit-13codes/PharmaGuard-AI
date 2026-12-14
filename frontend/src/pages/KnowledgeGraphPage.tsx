import { useCallback, useEffect, useState } from "react";
import {
  Badge,
  CaveatBanner,
  EmptyState,
  ErrorAlert,
  LoadingCard
} from "../components/StatusStates";
import { useAuth } from "../hooks/useAuth";
import { platformApi } from "../services/platformApi";
import type { KnowledgeGraphSubgraph, MedicineListItem } from "../types/api";

export function KnowledgeGraphPage() {
  const { selectedMedicineId, setSelectedMedicine } = useAuth();
  const [medicines, setMedicines] = useState<MedicineListItem[]>([]);
  const [includeNlp, setIncludeNlp] = useState(false);
  const [subgraph, setSubgraph] = useState<KnowledgeGraphSubgraph | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    platformApi
      .searchMedicines("", 1)
      .then((resp) => {
        setMedicines(resp.items);
        if (!selectedMedicineId && resp.items.length > 0) {
          setSelectedMedicine(resp.items[0].id, resp.items[0].preferred_name);
        }
      })
      .catch(() => {
        // Handled by graph fetch state.
      });
  }, [selectedMedicineId, setSelectedMedicine]);

  const loadGraph = useCallback(async () => {
    if (!selectedMedicineId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      setSubgraph(
        await platformApi.getKnowledgeGraph(
          "medicine",
          selectedMedicineId,
          includeNlp
        )
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load knowledge graph."
      );
    } finally {
      setLoading(false);
    }
  }, [selectedMedicineId, includeNlp]);

  useEffect(() => {
    void loadGraph();
  }, [loadGraph]);

  const neighborNodes =
    subgraph?.nodes.filter((n) => n.id !== subgraph.center_node_id) ?? [];
  const centerNode = subgraph?.nodes.find(
    (n) => n.id === subgraph.center_node_id
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold">Knowledge Graph</h2>
          <p className="text-xs text-slate-600 dark:text-slate-400">
            Explore provenance-tagged medicine, reaction, interaction,
            publication, and clinical-trial relationships.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            aria-label="Center medicine"
            value={selectedMedicineId}
            onChange={(e) => {
              const med = medicines.find((m) => m.id === e.target.value);
              if (med) setSelectedMedicine(med.id, med.preferred_name);
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
          >
            {medicines.length === 0 && <option value="">No medicines</option>}
            {medicines.map((med) => (
              <option key={med.id} value={med.id}>
                {med.preferred_name}
              </option>
            ))}
          </select>

          <label className="flex items-center gap-1.5 text-xs">
            <input
              type="checkbox"
              checked={includeNlp}
              onChange={(e) => setIncludeNlp(e.target.checked)}
            />
            Include NLP candidates
          </label>
        </div>
      </div>

      {loading && <LoadingCard label="Building provenance knowledge graph..." />}
      {error && <ErrorAlert message={error} onRetry={() => void loadGraph()} />}

      {!loading && !error && !subgraph && (
        <EmptyState
          title="Select a medicine to explore"
          description="Ingest RxNorm or openFDA records and pick a medicine from Drug Explorer."
        />
      )}

      {!loading && !error && subgraph && (
        <div className="space-y-6">
          <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h3 className="text-sm font-semibold mb-3">
              Radial Relationship Map ({subgraph.nodes.length} nodes,{" "}
              {subgraph.edges.length} edges)
            </h3>
            <svg
              viewBox="0 0 640 320"
              role="img"
              aria-label="PharmaGuard knowledge graph"
              className="w-full h-72 rounded-lg bg-slate-50 dark:bg-slate-950"
            >
              {neighborNodes.map((node, idx) => {
                const angle =
                  (2 * Math.PI * idx) / Math.max(1, neighborNodes.length);
                const x = 320 + Math.cos(angle) * 210;
                const y = 160 + Math.sin(angle) * 115;
                return (
                  <g key={node.id}>
                    <line
                      x1={320}
                      y1={160}
                      x2={x}
                      y2={y}
                      stroke="#94a3b8"
                      strokeWidth={1.5}
                    />
                    <circle cx={x} cy={y} r={18} fill="#e0f2fe" stroke="#0284c7" />
                    <text
                      x={x}
                      y={y + 30}
                      textAnchor="middle"
                      className="fill-slate-700 dark:fill-slate-300 text-[10px]"
                    >
                      {node.label.slice(0, 22)}
                    </text>
                  </g>
                );
              })}
              <circle cx={320} cy={160} r={28} fill="#0284c7" />
              <text
                x={320}
                y={164}
                textAnchor="middle"
                className="fill-white text-[11px] font-semibold"
              >
                {(centerNode?.label ?? "Center").slice(0, 14)}
              </text>
            </svg>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 overflow-x-auto">
            <h3 className="text-sm font-semibold mb-3">
              Edge Provenance &amp; Evidence Classification
            </h3>
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                  <th className="py-2 pr-3">Relationship</th>
                  <th className="py-2 pr-3">Evidence Type</th>
                  <th className="py-2 pr-3">Review Status</th>
                  <th className="py-2">Causality Implied</th>
                </tr>
              </thead>
              <tbody>
                {subgraph.edges.map((edge) => (
                  <tr
                    key={edge.id}
                    className="border-b border-slate-100 dark:border-slate-800/60"
                  >
                    <td className="py-2 pr-3 font-medium">{edge.edge_type}</td>
                    <td className="py-2 pr-3">
                      <Badge
                        tone={edge.is_nlp_candidate ? "purple" : "sky"}
                      >
                        {edge.evidence_type}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3">{edge.review_status}</td>
                    <td className="py-2">
                      {edge.implies_causality ? "Yes" : "No"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          <CaveatBanner items={subgraph.caveats} />
        </div>
      )}
    </div>
  );
}
