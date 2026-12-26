import { ChangeEvent, DragEvent, useCallback, useEffect, useState } from "react";
import {
  Upload,
  Trash2,
  FileText,
  Search,
  Layers,
  Shield,
  UploadCloud,
  CheckCircle2,
  FileSpreadsheet,
} from "lucide-react";
import { api, ApiError } from "../lib/api";
import type { DocumentChunkItem, DocumentItem, RoleType } from "../types/api";

interface DocumentsViewProps {
  token: string;
  userRole: RoleType;
  userId: string;
  initialDocId?: string | null;
}

export function DocumentsView({ token, userRole, userId, initialDocId }: DocumentsViewProps) {
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [uploadedNotice, setUploadedNotice] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<"all" | "sheets" | "docs">("all");
  const [chunkFilter, setChunkFilter] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [selectedDoc, setSelectedDoc] = useState<DocumentItem | null>(null);
  const [chunks, setChunks] = useState<DocumentChunkItem[]>([]);
  const [loadingChunks, setLoadingChunks] = useState(false);

  const canUpload = userRole === "admin" || userRole === "analyst";

  const inspectChunks = useCallback(
    async (doc: DocumentItem) => {
      setSelectedDoc(doc);
      setChunkFilter("");
      setLoadingChunks(true);
      try {
        const list = await api.listDocumentChunks(token, doc.id);
        setChunks(Array.isArray(list) ? list : []);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to load document preview.");
      } finally {
        setLoadingChunks(false);
      }
    },
    [token]
  );

  const fetchDocs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const rawList = await api.listDocuments(token);
      const list = Array.isArray(rawList) ? rawList : [];
      setDocs(list);
      if (initialDocId) {
        const match = list.find((d) => d.id === initialDocId);
        if (match) {
          void inspectChunks(match);
        }
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load documents.");
    } finally {
      setLoading(false);
    }
  }, [token, initialDocId, inspectChunks]);

  useEffect(() => {
    void fetchDocs();
  }, [fetchDocs]);

  async function processFile(file: File) {
    setUploading(true);
    setError(null);
    setUploadedNotice(null);
    try {
      const created = await api.uploadDocument(token, file);
      setUploadedNotice(`Uploaded "${created.filename}" (${created.chunk_count} indexed sections).`);
      await fetchDocs();
      if (created?.id) {
        void inspectChunks(created);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Document upload failed.");
    } finally {
      setUploading(false);
    }
  }

  async function handleFileChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    await processFile(file);
    e.target.value = "";
  }

  async function handleDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragging(false);
    if (!canUpload || uploading) return;
    const file = e.dataTransfer.files?.[0];
    if (file) await processFile(file);
  }

  async function handleDelete(doc: DocumentItem) {
    setError(null);
    try {
      await api.deleteDocument(token, doc.id);
      if (selectedDoc?.id === doc.id) {
        setSelectedDoc(null);
        setChunks([]);
      }
      await fetchDocs();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Delete failed.");
    }
  }

  const sheetCount = docs.filter(
    (d) => d.file_ext === ".xlsx" || d.file_ext === ".csv"
  ).length;
  const totalChunks = docs.reduce((acc, d) => acc + (d.chunk_count || 0), 0);

  const filtered = docs.filter((d) => {
    const matchesQuery = d.filename.toLowerCase().includes(search.trim().toLowerCase());
    if (!matchesQuery) return false;
    const isSheet = d.file_ext === ".xlsx" || d.file_ext === ".csv";
    if (typeFilter === "sheets") return isSheet;
    if (typeFilter === "docs") return !isSheet;
    return true;
  });

  const filteredChunks = chunks.filter((c) =>
    !chunkFilter.trim()
      ? true
      : c.content.toLowerCase().includes(chunkFilter.trim().toLowerCase()) ||
        (c.section_heading ?? "").toLowerCase().includes(chunkFilter.trim().toLowerCase())
  );

  return (
    <div className="space-y-6 stagger-in">
      {/* Recessed Neumorphic Dropzone Well */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (canUpload) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        className={`neu-inset rounded-2xl p-5 border transition-colors duration-150 ${
          dragging ? "border-brand bg-brand-soft/40" : "border-transparent"
        }`}
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <div className="neu-pill w-11 h-11 rounded-xl flex items-center justify-center shrink-0">
              <UploadCloud className="w-5 h-5 text-brand" />
            </div>
            <div>
              <h2 className="font-display text-sm font-bold text-ink">Upload Documents</h2>
              <p className="text-xs text-ink-muted mt-0.5">
                {`${docs.length} files (${sheetCount} spreadsheets, ${totalChunks} sections) · Supports PDF, Word, Excel, CSV, Email (.eml), Markdown & Images`}
              </p>
            </div>
          </div>

          {canUpload ? (
            <label className="neu-btn-primary inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-brand hover:bg-brand-hover text-on-brand text-xs font-semibold cursor-pointer shrink-0">
              <Upload className="w-4 h-4" />
              {uploading ? "Uploading..." : "Upload File"}
              <input
                type="file"
                accept=".pdf,.docx,.txt,.md,.csv,.xlsx,.eml,.png,.jpg,.jpeg,.webp"
                disabled={uploading}
                onChange={handleFileChange}
                className="sr-only"
              />
            </label>
          ) : (
            <div className="neu-pill inline-flex items-center gap-2 px-3 py-2 rounded-xl text-ink-muted text-xs shrink-0">
              <Shield className="w-4 h-4" />
              View-only access
            </div>
          )}
        </div>
      </div>

      {uploadedNotice && (
        <div className="p-3 rounded-xl border status-ok text-xs font-medium flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{uploadedNotice}</span>
        </div>
      )}

      {error && (
        <div role="alert" className="p-3 rounded-xl border status-err text-xs font-medium">
          {error}
        </div>
      )}

      {/* Sculpted Split List & Source Preview */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-5 surface-card rounded-2xl p-4 space-y-3.5 lg:max-h-[calc(100dvh-15rem)] lg:overflow-y-auto">
          <div className="space-y-3">
            <div className="relative">
              <Search className="w-4 h-4 text-ink-faint absolute left-3.5 top-3" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search files..."
                aria-label="Filter documents"
                className="neu-inset w-full pl-10 pr-3.5 py-2.5 text-xs sm:text-sm rounded-xl text-ink focus:outline-none focus:ring-2 focus:ring-brand/40"
              />
            </div>

            <div className="neu-inset inline-flex items-center gap-1 p-1 rounded-xl text-[11px] font-medium">
              {(
                [
                  { id: "all", label: `All (${docs.length})` },
                  { id: "sheets", label: `Spreadsheets (${sheetCount})` },
                  { id: "docs", label: `Docs (${docs.length - sheetCount})` },
                ] as const
              ).map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setTypeFilter(tab.id)}
                  className={`px-2.5 py-1 rounded-lg transition-all ${
                    typeFilter === tab.id
                      ? "neu-pill text-brand font-semibold"
                      : "text-ink-muted hover:text-ink"
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>

          {loading ? (
            <div className="space-y-2 py-2">
              <div className="h-12 neu-inset rounded-xl animate-pulse" />
              <div className="h-12 neu-inset rounded-xl animate-pulse" />
            </div>
          ) : filtered.length === 0 ? (
            <div className="text-center py-12 text-xs text-ink-faint">No matching files.</div>
          ) : (
            <div className="space-y-1.5">
              {filtered.map((doc) => {
                const canDelete =
                  userRole === "admin" || (userRole === "analyst" && doc.uploaded_by === userId);
                const isSheet = doc.file_ext === ".xlsx" || doc.file_ext === ".csv";
                const isSelected = selectedDoc?.id === doc.id;
                return (
                  <div
                    key={doc.id}
                    className={`p-2.5 rounded-xl flex items-center justify-between gap-2 transition-all duration-150 ${
                      isSelected ? "neu-inset" : "hover:bg-subtle/60"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => void inspectChunks(doc)}
                      className="text-left flex-1 min-w-0"
                    >
                      <div className="flex items-center gap-2">
                        {isSheet ? (
                          <FileSpreadsheet className="w-4 h-4 text-[var(--chart-positive)] shrink-0" />
                        ) : (
                          <FileText className="w-4 h-4 text-brand shrink-0" />
                        )}
                        <span
                          className={`text-xs sm:text-[13px] font-medium truncate ${
                            isSelected ? "text-brand font-semibold" : "text-ink"
                          }`}
                        >
                          {doc.filename}
                        </span>
                      </div>
                      <div className="mt-1 pl-6 text-[11px] text-ink-faint font-mono tabular-nums flex flex-wrap items-center gap-x-2.5 gap-y-1">
                        <span className="uppercase">{doc.file_ext.replace(".", "")}</span>
                        <span>{(doc.file_size_bytes / 1024).toFixed(1)} KB</span>
                        <span>{doc.chunk_count} sections</span>
                        {typeof doc.metadata_json?.chunk_tokens_total === "number" &&
                          doc.metadata_json.chunk_tokens_total > 0 && (
                            <span>~{doc.metadata_json.chunk_tokens_total} tok</span>
                          )}
                        {Array.isArray(doc.metadata_json?.scanned_pages_detected) &&
                          doc.metadata_json.scanned_pages_detected.length > 0 &&
                          doc.metadata_json?.vision_status !== "completed" && (
                            <span className="px-1.5 py-0.5 rounded-full status-warn border text-[9.5px] font-semibold">
                              Scanned pp. {(doc.metadata_json.scanned_pages_detected as number[]).join(",")}
                            </span>
                          )}
                        {doc.metadata_json?.vision_status === "completed" && (
                          <span className="px-1.5 py-0.5 rounded-full status-ok border text-[9.5px] font-semibold">
                            Vision ({String(doc.metadata_json?.ingest_tokens_total ?? 0)} tok)
                          </span>
                        )}
                      </div>
                    </button>

                    {canDelete && (
                      <button
                        type="button"
                        aria-label={`Delete ${doc.filename}`}
                        onClick={() => void handleDelete(doc)}
                        className="p-1.5 rounded-lg text-ink-faint hover:text-[var(--err-ink)] hover:bg-[var(--err-bg)] transition-colors duration-150"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Right: Sculpted Source Preview */}
        <div className="lg:col-span-7 surface-card rounded-2xl p-5 lg:h-[calc(100dvh-15rem)] overflow-y-auto">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-edge">
            <div className="flex items-center gap-2 text-sm font-bold text-ink">
              <Layers className="w-4 h-4 text-brand" />
              <span className="font-display">Source Preview</span>
            </div>
            {selectedDoc && chunks.length > 0 && (
              <input
                type="text"
                value={chunkFilter}
                onChange={(e) => setChunkFilter(e.target.value)}
                placeholder="Filter text..."
                aria-label="Filter document chunks"
                className="neu-inset px-3 py-1.5 text-xs rounded-xl text-ink focus:outline-none focus:ring-2 focus:ring-brand/40"
              />
            )}
          </div>

          {!selectedDoc ? (
            <div className="py-16 px-4 text-center space-y-1.5 max-w-sm mx-auto">
              <div className="text-sm font-semibold text-ink">Select a file to preview</div>
              <p className="text-xs text-ink-muted">
                Click any document or spreadsheet on the left to inspect its extracted pages and
                rows.
              </p>
            </div>
          ) : loadingChunks ? (
            <div className="space-y-2.5 py-4">
              <div className="h-20 neu-inset rounded-xl animate-pulse" />
              <div className="h-20 neu-inset rounded-xl animate-pulse" />
            </div>
          ) : (
            <div className="mt-3.5 space-y-3">
              <div className="text-xs text-ink-muted flex flex-wrap items-center gap-2">
                <span>
                  {selectedDoc.filename} · {filteredChunks.length} of {chunks.length} section(s)
                </span>
                {typeof selectedDoc.metadata_json?.ingest_tokens_total === "number" &&
                  selectedDoc.metadata_json.ingest_tokens_total > 0 && (
                    <span className="px-2 py-0.5 rounded-full status-ok border font-mono text-[10px]">
                      Ingest Vision: {selectedDoc.metadata_json.ingest_tokens_total} tok
                    </span>
                  )}
                {Array.isArray(selectedDoc.metadata_json?.visual_pages_detected) &&
                  selectedDoc.metadata_json.visual_pages_detected.length > 0 &&
                  selectedDoc.metadata_json?.vision_status !== "completed" && (
                    <span className="px-2 py-0.5 rounded-full status-warn border font-mono text-[10px]">
                      Visual pp. {(selectedDoc.metadata_json.visual_pages_detected as number[]).join(", ")} (Vision {String(selectedDoc.metadata_json?.vision_status ?? "disabled")})
                    </span>
                  )}
              </div>
              {filteredChunks.map((c) => (
                <div
                  key={c.id}
                  className="neu-inset p-3.5 rounded-xl text-xs space-y-1.5"
                >
                  <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] text-ink-faint">
                    <span>#{c.chunk_index}</span>
                    {c.page_number && <span>· page {c.page_number}</span>}
                    {c.sheet_name && <span>· {c.sheet_name}</span>}
                    {c.row_range && <span>· {c.row_range}</span>}
                  </div>
                  <p className="text-ink whitespace-pre-wrap leading-relaxed">{c.content}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
