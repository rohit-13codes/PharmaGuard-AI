import { apiRequest } from "./apiClient";
import type {
  AuditLogOut,
  ClinicalTrialOut,
  DatasetSummaryOut,
  InteractionSearchResponse,
  KnowledgeGraphSubgraph,
  MedicineDetailOut,
  MedicineListItem,
  NlpEvaluationOut,
  NlpExtractionOut,
  PaginatedResponse,
  PipelineRunOut,
  PublicationOut,
  RagChunkDetailOut,
  RagDocumentOut,
  RagEvaluationOut,
  RagQueryResponse,
  RoleName,
  SafetyReportDetailOut,
  SafetyReportListItem,
  SafetySignalOut,
  SafetySummaryOut,
  SignalComputeResponse,
  TokenResponse,
  UserOut
} from "../types/api";

export const platformApi = {
  login: (email: string, password: string) =>
    apiRequest<TokenResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password })
    }),
  logout: () =>
    apiRequest<void>("/api/v1/auth/logout", {
      method: "POST"
    }),
  me: () => apiRequest<UserOut>("/api/v1/auth/me"),

  listDatasets: () => apiRequest<DatasetSummaryOut[]>("/api/v1/datasets"),
  listPipelineRuns: (page = 1) =>
    apiRequest<PaginatedResponse<PipelineRunOut>>(
      `/api/v1/datasets/runs?page=${page}&page_size=20`
    ),

  searchMedicines: (q = "", page = 1) =>
    apiRequest<PaginatedResponse<MedicineListItem>>(
      `/api/v1/medicines?q=${encodeURIComponent(q)}&page=${page}&page_size=25`
    ),
  getMedicine: (id: string) =>
    apiRequest<MedicineDetailOut>(`/api/v1/medicines/${id}`),

  listSafetyReports: (params: {
    medicineId?: string;
    q?: string;
    reaction?: string;
    serious?: string;
    page?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params.medicineId) qs.set("medicine_id", params.medicineId);
    if (params.q) qs.set("q", params.q);
    if (params.reaction) qs.set("reaction", params.reaction);
    if (params.serious === "true" || params.serious === "false") {
      qs.set("serious", params.serious);
    }
    qs.set("page", String(params.page ?? 1));
    qs.set("page_size", "25");
    return apiRequest<PaginatedResponse<SafetyReportListItem>>(
      `/api/v1/safety/reports?${qs.toString()}`
    );
  },
  getSafetyReport: (id: string) =>
    apiRequest<SafetyReportDetailOut>(`/api/v1/safety/reports/${id}`),
  getSafetySummary: (medicineId?: string) => {
    const qs = medicineId ? `?medicine_id=${encodeURIComponent(medicineId)}` : "";
    return apiRequest<SafetySummaryOut>(`/api/v1/safety/summary${qs}`);
  },
  listSignals: (medicineId?: string, thresholdOnly = false) => {
    const qs = new URLSearchParams({ page: "1", page_size: "50" });
    if (medicineId) qs.set("medicine_id", medicineId);
    if (thresholdOnly) qs.set("threshold_met", "true");
    return apiRequest<PaginatedResponse<SafetySignalOut>>(
      `/api/v1/safety/signals?${qs.toString()}`
    );
  },
  computeSignals: (body: {
    medicine_id?: string | null;
    metric_types: Array<"PRR" | "ROR">;
    min_count: number;
    min_ratio: number;
  }) =>
    apiRequest<SignalComputeResponse>("/api/v1/safety/signals/compute", {
      method: "POST",
      body: JSON.stringify(body)
    }),
  exportSafetySummary: (body: {
    format: "json" | "csv";
    medicine_id?: string | null;
  }) =>
    apiRequest<unknown>("/api/v1/exports/safety-summary", {
      method: "POST",
      body: JSON.stringify(body)
    }),

  listPublications: (q = "", oaOnly = false) =>
    apiRequest<PaginatedResponse<PublicationOut>>(
      `/api/v1/research/publications?q=${encodeURIComponent(q)}&oa_only=${oaOnly}&page=1&page_size=25`
    ),
  getCitation: (pubId: string) =>
    apiRequest<{ bibtex: string; source_url: string }>(
      `/api/v1/research/publications/${pubId}/citation`
    ),
  listTrials: (q = "", hasResults?: boolean) => {
    const qs = new URLSearchParams({ q, page: "1", page_size: "25" });
    if (hasResults !== undefined) qs.set("has_results", String(hasResults));
    return apiRequest<PaginatedResponse<ClinicalTrialOut>>(
      `/api/v1/research/trials?${qs.toString()}`
    );
  },

  searchInteractions: (params: {
    medicineA?: string;
    medicineB?: string;
    q?: string;
    includeNlpCandidates?: boolean;
  }) => {
    const qs = new URLSearchParams();
    if (params.medicineA) qs.set("medicine_a", params.medicineA);
    if (params.medicineB) qs.set("medicine_b", params.medicineB);
    if (params.q) qs.set("q", params.q);
    qs.set("include_nlp_candidates", String(Boolean(params.includeNlpCandidates)));
    return apiRequest<InteractionSearchResponse>(
      `/api/v1/interactions?${qs.toString()}`
    );
  },
  getKnowledgeGraph: (
    centerType: "medicine" | "adverse_event",
    centerId: string,
    includeNlpCandidates = false
  ) =>
    apiRequest<KnowledgeGraphSubgraph>(
      `/api/v1/knowledge-graph?center_type=${centerType}&center_id=${encodeURIComponent(centerId)}&include_nlp_candidates=${includeNlpCandidates}`
    ),

  extractNlp: (text: string) =>
    apiRequest<{
      analysis_run_id: string;
      model_name: string;
      model_version: string;
      extractions: NlpExtractionOut[];
      caveat: string;
    }>("/api/v1/nlp/extract", {
      method: "POST",
      body: JSON.stringify({ text })
    }),
  listNlpExtractions: (reviewStatus = "") => {
    const qs = new URLSearchParams({ page: "1", page_size: "50" });
    if (reviewStatus) qs.set("review_status", reviewStatus);
    return apiRequest<PaginatedResponse<NlpExtractionOut>>(
      `/api/v1/nlp/extractions?${qs.toString()}`
    );
  },
  reviewNlpExtraction: (id: string, reviewStatus: "approved" | "rejected") =>
    apiRequest<NlpExtractionOut>(`/api/v1/nlp/extractions/${id}/review`, {
      method: "PATCH",
      body: JSON.stringify({ review_status: reviewStatus })
    }),
  getNlpEvaluations: () =>
    apiRequest<NlpEvaluationOut>("/api/v1/nlp/evaluations"),

  uploadRagDocument: (file: File, title: string, visibility: "private" | "shared") => {
    const form = new FormData();
    form.append("file", file);
    if (title.trim()) form.append("title", title.trim());
    form.append("visibility", visibility);
    return apiRequest<RagDocumentOut>("/api/v1/rag/documents", {
      method: "POST",
      body: form
    });
  },
  listRagDocuments: () => apiRequest<RagDocumentOut[]>("/api/v1/rag/documents"),
  deleteRagDocument: (docId: string) =>
    apiRequest<void>(`/api/v1/rag/documents/${docId}`, { method: "DELETE" }),
  getRagChunk: (docId: string, chunkId: string) =>
    apiRequest<RagChunkDetailOut>(`/api/v1/rag/documents/${docId}/chunks/${chunkId}`),
  queryRag: (question: string, topK = 3) =>
    apiRequest<RagQueryResponse>("/api/v1/rag/query", {
      method: "POST",
      body: JSON.stringify({ question, top_k: topK })
    }),
  getRagEvaluations: () => apiRequest<RagEvaluationOut>("/api/v1/rag/evaluations"),

  listUsers: () =>
    apiRequest<PaginatedResponse<UserOut>>("/api/v1/admin/users?page=1&page_size=50"),
  createUser: (payload: {
    email: string;
    full_name: string;
    password: string;
    roles: RoleName[];
  }) =>
    apiRequest<UserOut>("/api/v1/admin/users", {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  updateUser: (
    userId: string,
    payload: { is_active?: boolean; roles?: RoleName[] }
  ) =>
    apiRequest<UserOut>(`/api/v1/admin/users/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(payload)
    }),
  listAuditLogs: () =>
    apiRequest<PaginatedResponse<AuditLogOut>>(
      "/api/v1/admin/audit-logs?page=1&page_size=50"
    )
};
