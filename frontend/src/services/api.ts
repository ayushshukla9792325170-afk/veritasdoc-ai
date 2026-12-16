import type {
  AnalyticsData,
  ChatAskResponse,
  Collection,
  CollectionSummaries,
  Contradiction,
  DocumentDetail,
  DocumentItem,
  EvaluationRun,
  ExtractedFact,
  SearchResponse,
} from "../types";

const RAW_API_ORIGIN = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/+$/, "");
const API_BASE = `${RAW_API_ORIGIN}/api`;

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${API_BASE}${path}`, init);
  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`;
    try {
      const err = await resp.json();
      msg = err.detail || msg;
    } catch {
      // ignore parse failure
    }
    throw new Error(msg);
  }
  if (resp.status === 204) {
    return undefined as T;
  }
  return resp.json() as Promise<T>;
}

export const api = {
  // Collections
  listCollections: () => request<Collection[]>("/collections"),
  createCollection: (name: string, description: string) =>
    request<Collection>("/collections", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, description }),
    }),
  deleteCollection: (id: string) => request<void>(`/collections/${id}`, { method: "DELETE" }),

  // Documents
  listDocuments: (params?: { collection_id?: string; status?: string; q?: string }) => {
    const sp = new URLSearchParams();
    if (params?.collection_id) sp.set("collection_id", params.collection_id);
    if (params?.status) sp.set("status", params.status);
    if (params?.q) sp.set("q", params.q);
    const qs = sp.toString();
    return request<DocumentItem[]>(`/documents${qs ? `?${qs}` : ""}`);
  },
  getDocument: (id: string) => request<DocumentDetail>(`/documents/${id}`),
  getDocumentFileUrl: (id: string) => `${API_BASE}/documents/${id}/file`,
  uploadDocuments: (collectionId: string, files: File[]) => {
    const fd = new FormData();
    fd.append("collection_id", collectionId);
    fd.append("auto_process", "true");
    files.forEach((f) => fd.append("files", f));
    return request<{ uploaded: DocumentItem[]; jobs: Array<{ job_id: string; document_id: string; status: string }> }>(
      "/documents/upload",
      { method: "POST", body: fd }
    );
  },
  reprocessDocument: (id: string) => request<{ job_id: string }>(`/documents/${id}/process`, { method: "POST" }),
  deleteDocument: (id: string) => request<void>(`/documents/${id}`, { method: "DELETE" }),

  // Search
  search: (payload: {
    query: string;
    collection_id?: string;
    mode: "keyword" | "semantic" | "hybrid";
    document_id?: string;
    page_number?: number;
    date_filter?: string;
    top_k?: number;
    exact_phrase?: boolean;
  }) =>
    request<SearchResponse>("/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  // Summaries
  getSummaries: (collectionId: string) => request<CollectionSummaries>(`/summaries/${collectionId}`),
  generateSummaries: (collectionId: string, forceRegenerate = true) =>
    request<CollectionSummaries>("/summaries/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ collection_id: collectionId, force_regenerate: forceRegenerate }),
    }),

  // Chat / Ask AI
  askQuestion: (payload: {
    collection_id: string;
    question: string;
    session_id?: string;
    response_time_target_seconds?: number;
  }) =>
    request<ChatAskResponse>("/chat/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  async askQuestionStream(
    payload: {
      collection_id: string;
      question: string;
      session_id?: string;
      response_time_target_seconds?: number;
    },
    onToken: (text: string) => void
  ): Promise<ChatAskResponse> {
    const resp = await fetch(`${API_BASE}/chat/ask/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resp.ok || !resp.body) {
      return api.askQuestion(payload);
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finalResult: ChatAskResponse | null = null;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() || "";
      for (const block of blocks) {
        const lines = block.split("\n");
        const ev = lines.find((l) => l.startsWith("event:"))?.slice(6).trim();
        const dataLine = lines.find((l) => l.startsWith("data:"))?.slice(5).trim();
        if (!dataLine) continue;
        const parsed = JSON.parse(dataLine);
        if (ev === "token" && parsed.text) {
          onToken(parsed.text);
        } else if (ev === "complete") {
          finalResult = parsed as ChatAskResponse;
        }
      }
    }
    if (!finalResult) {
      throw new Error("Stream ended without completion payload.");
    }
    return finalResult;
  },

  // Contradictions
  listContradictions: (params?: { collection_id?: string; category?: string; review_status?: string }) => {
    const sp = new URLSearchParams();
    if (params?.collection_id) sp.set("collection_id", params.collection_id);
    if (params?.category) sp.set("category", params.category);
    if (params?.review_status) sp.set("review_status", params.review_status);
    const qs = sp.toString();
    return request<Contradiction[]>(`/contradictions${qs ? `?${qs}` : ""}`);
  },
  scanContradictions: (collectionId: string) =>
    request<Contradiction[]>(`/contradictions/scan/${collectionId}`, { method: "POST" }),
  reviewContradiction: (id: string, reviewStatus: string, reviewNotes = "") =>
    request<Contradiction>(`/contradictions/${id}/review`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ review_status: reviewStatus, review_notes: reviewNotes }),
    }),

  // Facts
  listFacts: (params?: { collection_id?: string; fact_type?: string; q?: string }) => {
    const sp = new URLSearchParams();
    if (params?.collection_id) sp.set("collection_id", params.collection_id);
    if (params?.fact_type) sp.set("fact_type", params.fact_type);
    if (params?.q) sp.set("q", params.q);
    const qs = sp.toString();
    return request<ExtractedFact[]>(`/facts${qs ? `?${qs}` : ""}`);
  },

  // Analytics & Evaluation
  getAnalytics: (collectionId?: string) =>
    request<AnalyticsData>(`/analytics${collectionId ? `?collection_id=${encodeURIComponent(collectionId)}` : ""}`),
  runEvaluation: (collectionId: string, datasetName = "Collection Evaluation Benchmark") =>
    request<EvaluationRun>("/analytics/evaluate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ collection_id: collectionId, dataset_name: datasetName }),
    }),
};
