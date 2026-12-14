import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { setAuthToken } from "./services/apiClient";

function jsonResp(body: unknown, status = 200) {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" }
    })
  );
}

function mockBackendApi(roles: string[] = ["admin"]) {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
    const url = String(input);

    if (url.endsWith("/api/v1/auth/login")) {
      return jsonResp({
        access_token: "test-jwt-token",
        token_type: "bearer",
        expires_at: "2026-12-15T00:00:00Z",
        user: {
          id: "u-1",
          email: "admin@pharmaguard.test",
          full_name: "Admin User",
          is_active: true,
          roles,
          created_at: "2026-12-14T00:00:00Z"
        }
      });
    }
    if (url.endsWith("/health")) {
      return jsonResp({
        status: "ok",
        app_name: "PharmaGuard AI",
        version: "0.1.0",
        environment: "test"
      });
    }
    if (url.endsWith("/ready")) {
      return jsonResp({
        status: "ready",
        app_name: "PharmaGuard AI",
        version: "0.1.0",
        database: {
          configured: true,
          connected: true,
          pgvector_available: true,
          detail: "PostgreSQL connection succeeded."
        }
      });
    }
    if (url.endsWith("/api/v1/info")) {
      return jsonResp({
        app_name: "PharmaGuard AI",
        version: "0.1.0",
        environment: "test",
        intended_use: "Research prototype.",
        safety_disclaimer: "Not a medical device."
      });
    }
    if (url.endsWith("/api/v1/datasets")) {
      return jsonResp([
        {
          source_key: "openfda",
          source_name: "openFDA Drug Event API",
          owner: "FDA",
          priority: "P0",
          license_name: "CC0",
          official_url: "https://open.fda.gov/",
          version_or_release_date: "2026-10",
          ingestion_status: "ingested",
          known_limitations: "Spontaneous reports.",
          last_retrieved_at: null,
          checksum_sha256: null
        }
      ]);
    }
    if (url.includes("/api/v1/datasets/runs")) {
      return jsonResp({ items: [], page: 1, page_size: 20, total: 0 });
    }
    if (url.includes("/api/v1/safety/summary")) {
      return jsonResp({
        denominator_reports: 12,
        serious_reports: 5,
        non_serious_reports: 7,
        missingness: {
          missing_receive_date_count: 1,
          missing_country_count: 2,
          missing_serious_flag_count: 0
        },
        top_reactions: [{ adverse_event_id: "ae-1", reaction_term: "Nausea", report_count: 4 }],
        monthly_trend: [{ month: "2025-03", report_count: 12 }],
        filters_applied: {},
        caveats: ["Disproportionality does not prove causality."]
      });
    }
    if (url.includes("/api/v1/medicines?")) {
      return jsonResp({
        items: [
          {
            id: "med-1",
            preferred_name: "Ibuprofen",
            rxcui: "5640",
            tty: "IN",
            is_generic: true,
            normalized_at: "2026-12-14T00:00:00Z"
          }
        ],
        page: 1,
        page_size: 25,
        total: 1
      });
    }
    if (url.includes("/api/v1/safety/signals")) {
      return jsonResp({
        items: [
          {
            id: "sig-1",
            analysis_run_id: "run-1",
            medicine_id: "med-1",
            medicine_name: "Ibuprofen",
            adverse_event_id: "ae-1",
            reaction_term: "Gastric Ulcer",
            metric_type: "PRR",
            a_count: 4,
            b_count: 2,
            c_count: 1,
            d_count: 5,
            estimate: 4.0,
            ci_lower_95: 1.1,
            ci_upper_95: 14.5,
            threshold_met: true,
            limitations_note: "Statistical association only.",
            created_at: "2026-12-14T00:00:00Z"
          }
        ],
        page: 1,
        page_size: 50,
        total: 1
      });
    }
    if (url.includes("/api/v1/knowledge-graph")) {
      return jsonResp({
        center_node_id: "Medicine:med-1",
        nodes: [
          { id: "Medicine:med-1", node_type: "Medicine", label: "Ibuprofen", metadata: {} },
          { id: "AdverseEvent:ae-1", node_type: "AdverseEvent", label: "Gastric Ulcer", metadata: {} }
        ],
        edges: [
          {
            id: "edge-1",
            source: "Medicine:med-1",
            target: "AdverseEvent:ae-1",
            edge_type: "HAS_REPORTED_REACTION",
            evidence_type: "statistical_signal",
            source_version: "0.1.0",
            review_status: "statistical_only",
            is_nlp_candidate: false,
            implies_causality: false,
            metadata: {}
          }
        ],
        counts_by_edge_type: { HAS_REPORTED_REACTION: 1 },
        caveats: ["Edges do not imply causality."]
      });
    }
    if (url.includes("/api/v1/rag/documents")) {
      return jsonResp([]);
    }
    if (url.includes("/api/v1/rag/evaluations")) {
      return jsonResp({
        query_count: 3,
        recall_at_3: 1.0,
        mrr: 1.0,
        citation_resolution_rate: 1.0,
        abstention_accuracy: 1.0,
        injection_neutralized: true
      });
    }
    if (url.includes("/api/v1/admin/users")) {
      return jsonResp({ items: [], page: 1, page_size: 50, total: 0 });
    }
    if (url.includes("/api/v1/admin/audit-logs")) {
      return jsonResp({ items: [], page: 1, page_size: 50, total: 0 });
    }
    return jsonResp({});
  });
}

describe("PharmaGuard AI Frontend", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.location.hash = "";
    setAuthToken(null);
    document.documentElement.classList.remove("dark");
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("defaults to light theme, logs in as admin, and navigates key pages", async () => {
    mockBackendApi(["admin"]);
    render(<App />);

    // Default light theme on login screen + dark theme toggle works.
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: /switch to dark theme/i }));
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: /switch to light theme/i }));
    expect(document.documentElement.classList.contains("dark")).toBe(false);

    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "admin@pharmaguard.test" }
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "StrongPass123!" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    await waitFor(() => {
      expect(screen.getByText("Research Workspace Overview")).toBeInTheDocument();
    });

    const nav = within(
      screen.getByRole("navigation", { name: "Primary navigation" })
    );

    // Admin sees Administration navigation item.
    expect(nav.getByRole("button", { name: "Administration" })).toBeInTheDocument();

    // Navigate to Signal Detection and verify PRR signal renders.
    fireEvent.click(nav.getByRole("button", { name: "Signal Detection" }));
    await waitFor(() => {
      expect(screen.getByText("Gastric Ulcer")).toBeInTheDocument();
      expect(screen.getByText("Signal Flagged")).toBeInTheDocument();
    });

    // Navigate to Analytics and verify BarChartCard renders.
    fireEvent.click(nav.getByRole("button", { name: "Analytics" }));
    await waitFor(() => {
      expect(screen.getByText("Top Reported Reactions")).toBeInTheDocument();
    });

    // Navigate to Knowledge Graph and verify SVG renders.
    fireEvent.click(nav.getByRole("button", { name: "Knowledge Graph" }));
    await waitFor(() => {
      expect(
        screen.getByRole("img", { name: "PharmaGuard knowledge graph" })
      ).toBeInTheDocument();
    });
  });

  it("hides Administration nav for viewer accounts", async () => {
    mockBackendApi(["viewer"]);
    render(<App />);

    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "viewer@pharmaguard.test" }
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "ViewerPass123!" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    await waitFor(() => {
      expect(screen.getByText("Research Workspace Overview")).toBeInTheDocument();
    });

    expect(
      screen.queryByRole("button", { name: "Administration" })
    ).not.toBeInTheDocument();
  });
});
