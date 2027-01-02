export type TrangThaiHieuLuc = 'con_hieu_luc' | 'het_hieu_luc' | 'sua_doi';
export type SearchMode = 'hybrid' | 'naive';

export interface HealthInfo {
  status: string;
  vector_backend: string;
  embedding_provider: string;
  reranker_provider: string;
  llm_provider: string;
  crag_search_provider?: string;
  document_count: number;
  structure_chunk_count: number;
  fixed_chunk_count: number;
}

export interface LegalDomainInfo {
  domain_id: string;
  name: string;
  representative_laws: string;
  description: string;
  document_count: number;
  chunk_count: number;
}

export interface OfficialCatalogItem {
  catalog_id: string;
  domain_id: string;
  so_hieu: string;
  ten_van_ban: string;
  loai_van_ban: string;
  ngay_ban_hanh: string;
  ngay_hieu_luc: string;
  trang_thai: TrangThaiHieuLuc;
  url: string;
  in_local_corpus: boolean;
  already_loaded: boolean;
}

export interface DocumentImportUrlPayload {
  url: string;
  so_hieu?: string;
  ten_van_ban?: string;
  loai_van_ban?: string;
  linh_vuc?: string;
  ngay_ban_hanh?: string;
  ngay_hieu_luc?: string;
  trang_thai?: TrangThaiHieuLuc;
  van_ban_thay_the?: string;
  replace_existing?: boolean;
}

export interface DocumentInfo {
  doc_id: string;
  so_hieu: string;
  ten_van_ban: string;
  loai_van_ban: string;
  linh_vuc: string;
  ngay_ban_hanh: string;
  ngay_hieu_luc: string;
  trang_thai: TrangThaiHieuLuc;
  van_ban_thay_the: string;
  source_url: string;
  filename: string;
  structure_chunk_count: number;
  fixed_chunk_count: number;
  created_at: string;
}

export interface ChunkItem {
  chunk_id: string;
  doc_id: string;
  strategy: 'structure' | 'fixed';
  so_hieu: string;
  ten_van_ban: string;
  linh_vuc: string;
  chuong: string;
  dieu: string;
  khoan: string;
  trang_thai: TrangThaiHieuLuc;
  source_url: string;
  is_table: boolean;
  chunk_index: number;
  content: string;
}

export interface RetrievedChunkScore {
  chunk_id: string;
  doc_id: string;
  so_hieu: string;
  ten_van_ban: string;
  linh_vuc: string;
  dieu: string;
  khoan: string;
  trang_thai: string;
  source_url: string;
  is_table: boolean;
  content: string;
  bm25_score: number;
  vector_score: number;
  rrf_score: number;
  rerank_score: number;
}

export interface Citation {
  index: number;
  chunk_id: string;
  so_hieu: string;
  ten_van_ban: string;
  linh_vuc: string;
  dieu: string;
  khoan: string;
  trang_thai: string;
  source_url: string;
  excerpt: string;
  score: number;
}

export interface SearchResponse {
  query: string;
  total: number;
  citations: Citation[];
  latency_ms: number;
}

export interface ChatResponse {
  answer: string;
  mode: SearchMode;
  refused: boolean;
  used_crag: boolean;
  is_scenario: boolean;
  sub_queries: string[];
  citations: Citation[];
  retrieved_chunks: RetrievedChunkScore[];
  latency_ms: number;
  llm_provider: string;
  disclaimer: string;
}

export interface CompareResponse {
  query: string;
  naive: ChatResponse;
  hybrid: ChatResponse;
}

export interface EvalMetricSet {
  recall_at_5: number;
  mrr: number;
  ndcg_at_5: number;
  refusal_accuracy: number;
  avg_latency_ms: number;
  faithfulness?: number | null;
  answer_relevancy?: number | null;
  citation_accuracy?: number | null;
}

export interface EvalResultsResponse {
  dataset: string;
  num_questions: number;
  updated_at: string;
  results: Record<string, EvalMetricSet>;
}

export interface SyncRunInfo {
  sync_id: number;
  trigger: string;
  status: string;
  checked_at: string;
  added_count: number;
  skipped_count: number;
  failed_count: number;
  summary: string;
  details_json: string;
}

export interface SyncStatusResponse {
  enabled: boolean;
  interval_hours: number;
  max_new_docs: number;
  running: boolean;
  last_run: SyncRunInfo | null;
  recent_runs: SyncRunInfo[];
}