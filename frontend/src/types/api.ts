export type RoleName = "admin" | "researcher" | "analyst" | "viewer";

export interface PaginatedResponse<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
}

export interface ProvenanceMeta {
  source_key: string | null;
  source_name: string | null;
  source_version: string | null;
  retrieved_at: string | null;
  limitations: string[];
}

export interface UserOut {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  roles: RoleName[];
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_at: string;
  user: UserOut;
}

export interface AuditLogOut {
  id: number;
  actor_user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  ip_address: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface DatasetSummaryOut {
  source_key: string;
  source_name: string;
  owner: string;
  priority: string;
  license_name: string;
  official_url: string;
  version_or_release_date: string;
  ingestion_status: string;
  known_limitations: string;
  last_retrieved_at: string | null;
  checksum_sha256: string | null;
}

export interface PipelineRunOut {
  id: string;
  evidence_source_id: string;
  pipeline_name: string;
  external_run_id: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  raw_count: number;
  processed_count: number;
  validated_count: number;
  rejected_count: number;
  superseded_count: number;
  parameters: Record<string, unknown>;
  error_summary: string | null;
}

export interface MedicineListItem {
  id: string;
  preferred_name: string;
  rxcui: string | null;
  tty: string | null;
  is_generic: boolean;
  normalized_at: string;
}

export interface MedicineDetailOut {
  id: string;
  preferred_name: string;
  normalized_key: string;
  rxcui: string | null;
  tty: string | null;
  is_generic: boolean;
  normalized_at: string;
  ingredients: Array<{
    ingredient_name: string;
    ingredient_rxcui: string | null;
    strength_info: string | null;
  }>;
  identifiers: Array<{
    id_type: string;
    id_value: string;
    source_name: string;
  }>;
  provenance: ProvenanceMeta;
}

export interface SafetyReportListItem {
  id: string;
  external_report_id: string;
  report_version: number;
  is_latest_version: boolean;
  receive_date: string | null;
  serious: boolean | null;
  country: string | null;
  drug_names: string[];
  reaction_terms: string[];
  raw_payload_ref: string;
}

export interface SafetyReportDetailOut {
  id: string;
  external_report_id: string;
  report_version: number;
  is_latest_version: boolean;
  receive_date: string | null;
  receipt_date: string | null;
  serious: boolean | null;
  country: string | null;
  reporter_qualification: string | null;
  raw_payload_ref: string;
  drugs: Array<{
    medicine_id: string | null;
    raw_drug_name: string;
    drug_characterization: string | null;
    route: string | null;
    indication: string | null;
    mapping_confidence: number | null;
    mapping_method: string | null;
  }>;
  reactions: Array<{
    adverse_event_id: string | null;
    raw_reaction_term: string;
    outcome_code: string | null;
  }>;
  outcomes: Array<{
    outcome_type: string;
    raw_code: string | null;
  }>;
  available_versions: number[];
  provenance: ProvenanceMeta;
  safety_caveat: string;
}

export interface SafetySummaryOut {
  denominator_reports: number;
  serious_reports: number;
  non_serious_reports: number;
  missingness: {
    missing_receive_date_count: number;
    missing_country_count: number;
    missing_serious_flag_count: number;
  };
  top_reactions: Array<{
    adverse_event_id: string | null;
    reaction_term: string;
    report_count: number;
  }>;
  monthly_trend: Array<{
    month: string;
    report_count: number;
  }>;
  filters_applied: Record<string, unknown>;
  caveats: string[];
}

export interface SafetySignalOut {
  id: string;
  analysis_run_id: string;
  medicine_id: string;
  medicine_name: string;
  adverse_event_id: string;
  reaction_term: string;
  metric_type: "PRR" | "ROR";
  a_count: number;
  b_count: number;
  c_count: number;
  d_count: number;
  estimate: number | null;
  ci_lower_95: number | null;
  ci_upper_95: number | null;
  threshold_met: boolean;
  limitations_note: string;
  created_at: string;
}

export interface SignalComputeResponse {
  analysis_run_id: string;
  denominator_reports: number;
  signals_created: number;
  signals: SafetySignalOut[];
  caveats: string[];
}

export interface PublicationOut {
  id: string;
  record_type: string;
  pmid: string | null;
  pmcid: string | null;
  doi: string | null;
  title: string;
  abstract: string | null;
  journal: string | null;
  pub_date: string | null;
  authors: string[];
  license_info: string | null;
  source_url: string;
  is_open_access: boolean;
  provenance: ProvenanceMeta;
  evidence_caveat: string;
}

export interface ClinicalTrialOut {
  id: string;
  record_type: "posted_trial_results" | "registered_protocol";
  nct_id: string;
  title: string;
  status: string;
  phase: string | null;
  conditions: string[];
  interventions: string[];
  has_posted_results: boolean;
  start_date: string | null;
  completion_date: string | null;
  source_url: string;
  provenance: ProvenanceMeta;
  evidence_caveat: string;
}

export interface NlpExtractionOut {
  id: string;
  analysis_run_id: string | null;
  publication_id: string | null;
  entity_type: string;
  text_span: string;
  char_start: number;
  char_end: number;
  normalized_medicine_id: string | null;
  normalized_adverse_event_id: string | null;
  relation_type: string | null;
  subject_span: string | null;
  object_span: string | null;
  negated: boolean;
  model_name: string;
  model_version: string;
  confidence: number;
  review_status: "candidate" | "approved" | "rejected";
  created_at: string;
}

export interface NlpEvaluationOut {
  dataset_name: string;
  model_name: string;
  model_version: string;
  example_count: number;
  overall_entity_metrics: {
    label: string;
    precision: number;
    recall: number;
    f1: number;
  };
  per_entity_metrics: Array<{
    label: string;
    precision: number;
    recall: number;
    f1: number;
  }>;
  relation_metrics: {
    label: string;
    precision: number;
    recall: number;
    f1: number;
  };
  error_categories: Record<string, number>;
  limitations: string[];
}

export interface InteractionSearchResponse {
  curated_interactions: Array<{
    id: string;
    medicine_a_id: string;
    medicine_a_name: string;
    medicine_b_id: string | null;
    medicine_b_name: string | null;
    adverse_event_id: string | null;
    adverse_event_term: string | null;
    interaction_type: string;
    classification: string;
    evidence_text: string;
    review_status: string;
    is_nlp_candidate: boolean;
    limitations: string;
    provenance: ProvenanceMeta;
  }>;
  total_curated: number;
  page: number;
  page_size: number;
  nlp_candidates: Array<{
    extraction_id: string;
    relation_type: string | null;
    subject_span: string | null;
    object_span: string | null;
    negated: boolean;
    confidence: number;
    review_status: string;
    model_version: string;
  }>;
  safety_caveat: string;
}

export interface KnowledgeGraphSubgraph {
  center_node_id: string;
  nodes: Array<{
    id: string;
    node_type: string;
    label: string;
    metadata: Record<string, unknown>;
  }>;
  edges: Array<{
    id: string;
    source: string;
    target: string;
    edge_type: string;
    evidence_type: string;
    source_version: string | null;
    review_status: string;
    is_nlp_candidate: boolean;
    implies_causality: boolean;
    metadata: Record<string, unknown>;
  }>;
  counts_by_edge_type: Record<string, number>;
  caveats: string[];
}

export interface RagDocumentOut {
  id: string;
  owner_user_id: string;
  visibility: string;
  title: string;
  file_name: string;
  mime_type: string;
  file_size_bytes: number;
  sha256: string;
  page_count: number;
  chunk_count: number;
  ingestion_status: string;
  created_at: string;
}

export interface RagCitationOut {
  citation_index: number;
  document_id: string;
  document_title: string;
  file_name: string;
  chunk_id: string;
  chunk_index: number;
  page_number: number;
  score: number;
  excerpt: string;
  document_created_at: string | null;
}

export interface RagQueryResponse {
  question: string;
  answer: string;
  abstained: boolean;
  citations: RagCitationOut[];
  disclaimer: string;
  limitations: string[];
}

export interface RagChunkDetailOut {
  document_id: string;
  document_title: string;
  file_name: string;
  chunk_id: string;
  chunk_index: number;
  page_number: number;
  section_heading: string | null;
  content_text: string;
}

export interface RagEvaluationOut {
  query_count: number;
  recall_at_3: number;
  mrr: number;
  citation_resolution_rate: number;
  abstention_accuracy: number;
  injection_neutralized: boolean;
}
