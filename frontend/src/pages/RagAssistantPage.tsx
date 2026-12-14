import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ConfirmDialog } from "../components/ConfirmDialog";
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
  RagChunkDetailOut,
  RagDocumentOut,
  RagEvaluationOut,
  RagQueryResponse
} from "../types/api";

export function RagAssistantPage() {
  const { hasAnyRole } = useAuth();
  const canUpload = hasAnyRole("researcher", "admin");
  const canQuery = hasAnyRole("researcher", "analyst", "admin");

  const [docs, setDocs] = useState<RagDocumentOut[]>([]);
  const [evals, setEvals] = useState<RagEvaluationOut | null>(null);
  const [title, setTitle] = useState("");
  const [visibility, setVisibility] = useState<"private" | "shared">("private");
  const [file, setFile] = useState<File | null>(null);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<RagQueryResponse | null>(null);
  const [activeChunk, setActiveChunk] = useState<RagChunkDetailOut | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<RagDocumentOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [docList, evalData] = await Promise.all([
        canQuery ? platformApi.listRagDocuments() : Promise.resolve([]),
        platformApi.getRagEvaluations()
      ]);
      setDocs(docList);
      setEvals(evalData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load RAG data.");
    } finally {
      setLoading(false);
    }
  }, [canQuery]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleUpload = async (e: FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setSubmitting(true);
    setError(null);
    try {
      await platformApi.uploadRagDocument(file, title, visibility);
      setFile(null);
      setTitle("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Document upload failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleAsk = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setActiveChunk(null);
    try {
      setAnswer(await platformApi.queryRag(question));
    } catch (err) {
      setError(err instanceof Error ? err.message : "RAG query failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const openCitation = async (docId: string, chunkId: string) => {
    try {
      setActiveChunk(await platformApi.getRagChunk(docId, chunkId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load passage.");
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await platformApi.deleteRagDocument(deleteTarget.id);
      setDeleteTarget(null);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold">AI Research Assistant (RAG)</h2>
          <p className="text-xs text-slate-600 dark:text-slate-400">
            Upload authorized PDF/TXT/Markdown documents and ask questions with
            verified page-level citations.
          </p>
        </div>
        {evals && (
          <div className="flex gap-2">
            <Badge tone="emerald">
              Recall@3: {evals.recall_at_3.toFixed(2)}
            </Badge>
            <Badge tone="sky">
              Citation Resolution: {evals.citation_resolution_rate.toFixed(2)}
            </Badge>
          </div>
        )}
      </div>

      {!canQuery && (
        <CaveatBanner
          title="Role Notice"
          items={[
            "Viewer accounts have read-only dashboard access and cannot query or upload private RAG documents."
          ]}
        />
      )}

      {canUpload && (
        <form
          onSubmit={handleUpload}
          className="grid gap-3 sm:grid-cols-4 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
        >
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Document title (optional)"
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
          />
          <select
            value={visibility}
            onChange={(e) =>
              setVisibility(e.target.value as "private" | "shared")
            }
            aria-label="Document visibility"
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="private">Private (Owner only)</option>
            <option value="shared">Shared (Team)</option>
          </select>
          <input
            type="file"
            accept=".pdf,.txt,.md"
            required
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="text-xs"
          />
          <button
            type="submit"
            disabled={submitting || !file}
            className="rounded-lg bg-sky-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-sky-700 disabled:opacity-60 cursor-pointer"
          >
            Upload &amp; Index
          </button>
        </form>
      )}

      {canQuery && (
        <form
          onSubmit={handleAsk}
          className="flex gap-2 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
        >
          <input
            type="text"
            required
            minLength={3}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a research question grounded in your accessible documents..."
            className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
          />
          <button
            type="submit"
            disabled={submitting}
            className="rounded-lg bg-sky-600 px-4 py-2 text-xs font-medium text-white hover:bg-sky-700 disabled:opacity-60 cursor-pointer"
          >
            Ask Assistant
          </button>
        </form>
      )}

      {loading && <LoadingCard label="Loading authorized documents..." />}
      {error && <ErrorAlert message={error} onRetry={() => void load()} />}

      {answer && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">Grounded Response</h3>
            <Badge tone={answer.abstained ? "amber" : "emerald"}>
              {answer.abstained ? "Abstained (Insufficient Evidence)" : "Cited"}
            </Badge>
          </div>
          <pre className="whitespace-pre-wrap font-sans text-xs text-slate-800 dark:text-slate-200">
            {answer.answer}
          </pre>

          {answer.citations.length > 0 && (
            <div className="space-y-2 border-t border-slate-100 pt-3 dark:border-slate-800">
              <p className="text-xs font-semibold">Verified Citations</p>
              <div className="flex flex-wrap gap-2">
                {answer.citations.map((cit) => (
                  <button
                    key={cit.chunk_id}
                    type="button"
                    onClick={() =>
                      void openCitation(cit.document_id, cit.chunk_id)
                    }
                    className="rounded-lg border border-sky-200 bg-sky-50 px-3 py-1.5 text-xs text-sky-800 hover:bg-sky-100 dark:border-sky-800 dark:bg-sky-950 dark:text-sky-200 cursor-pointer"
                  >
                    [{cit.citation_index}] {cit.document_title} (p.{" "}
                    {cit.page_number})
                  </button>
                ))}
              </div>
            </div>
          )}

          {activeChunk && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs dark:border-slate-700 dark:bg-slate-800">
              <p className="font-semibold">
                Source Passage: {activeChunk.document_title} • Page{" "}
                {activeChunk.page_number} (Chunk #{activeChunk.chunk_index})
              </p>
              <p className="mt-1 whitespace-pre-wrap">
                {activeChunk.content_text}
              </p>
            </div>
          )}

          <CaveatBanner
            title="AI Research Assistant Notice"
            items={[answer.disclaimer, ...answer.limitations]}
          />
        </section>
      )}

      {!loading && canQuery && (
        <section className="space-y-3">
          <h3 className="text-sm font-semibold">
            Accessible Authorized Documents ({docs.length})
          </h3>
          {docs.length === 0 ? (
            <EmptyState
              title="No accessible documents"
              description="Upload a .pdf, .txt, or .md document above to begin."
            />
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {docs.map((doc) => (
                <div
                  key={doc.id}
                  className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
                >
                  <div>
                    <p className="text-sm font-medium">{doc.title}</p>
                    <p className="text-xs text-slate-500">
                      {doc.file_name} • {doc.page_count} page(s) •{" "}
                      {doc.chunk_count} chunk(s) • {doc.visibility}
                    </p>
                  </div>
                  {canUpload && (
                    <button
                      type="button"
                      onClick={() => setDeleteTarget(doc)}
                      className="text-xs text-rose-600 hover:underline cursor-pointer"
                    >
                      Delete
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Delete Research Document?"
        message={`Delete "${deleteTarget?.title ?? ""}" and all indexed chunks and vectors? This cannot be undone.`}
        confirmLabel="Delete Document"
        onConfirm={() => void confirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
