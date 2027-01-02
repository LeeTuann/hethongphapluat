import { FormEvent, useEffect, useRef, useState } from 'react';
import { ArrowRight, ExternalLink, Loader2, Search, SlidersHorizontal } from 'lucide-react';
import kinhLupIcon from '../assets/kinh-lup.svg';
import { searchClauses } from '../api';
import { Citation, DocumentInfo, LegalDomainInfo } from '../types';
import { PageHeader } from './PageHeader';

interface SearchIntent {
  query?: string;
  domain?: string;
  onlyEffective?: boolean;
  autoRun?: boolean;
  seq: number;
}

interface SearchViewProps {
  documents: DocumentInfo[];
  domains: LegalDomainInfo[];
  intent: SearchIntent;
  onAskQuestion: (query: string, domain: string) => void;
}

function StatusLabel({ status }: { status: string }) {
  if (status === 'con_hieu_luc') {
    return (
      <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-xs font-semibold text-moss">
        <span className="h-1.5 w-1.5 rounded-full bg-moss" />
        Còn hiệu lực
      </span>
    );
  }
  if (status === 'sua_doi') {
    return (
      <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-xs font-semibold text-brass">
        <span className="h-1.5 w-1.5 rounded-full bg-brass" />
        Đã sửa đổi
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-xs font-semibold text-burgundy">
      <span className="h-1.5 w-1.5 rounded-full bg-burgundy" />
      Hết hiệu lực
    </span>
  );
}

type EffectiveMode = 'only_effective' | 'all';

export function SearchView({ documents, domains, intent, onAskQuestion }: SearchViewProps) {
  const [query, setQuery] = useState('');
  const [selectedDomain, setSelectedDomain] = useState('');
  const [docType, setDocType] = useState('');
  const [effectiveMode, setEffectiveMode] = useState<EffectiveMode>('only_effective');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [hasSearched, setHasSearched] = useState(false);
  const [results, setResults] = useState<Citation[]>([]);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [lastSearchedQuery, setLastSearchedQuery] = useState('');
  const [latencyMs, setLatencyMs] = useState<number | null>(null);
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);
  const handledSeqRef = useRef<number>(0);
  const abortRef = useRef<AbortController | null>(null);

  const docTypes = Array.from(new Set(documents.map((d) => d.loai_van_ban))).sort();
  const domainNameById = new Map(domains.map((d) => [d.domain_id, d.name]));

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  function handleCancel() {
    abortRef.current?.abort();
    abortRef.current = null;
    setLoading(false);
  }

  async function runSearch(
    qOverride?: string,
    domainOverride?: string,
    effOverride?: EffectiveMode,
    docTypeOverride?: string
  ) {
    abortRef.current?.abort();
    const q = (qOverride ?? query).trim();
    const lv = domainOverride !== undefined ? domainOverride : selectedDomain;
    const eff = effOverride ?? effectiveMode;
    const dt = docTypeOverride !== undefined ? docTypeOverride : docType;
    if (!q) {
      abortRef.current = null;
      setLoading(false);
      setHasSearched(false);
      setResults([]);
      setLastSearchedQuery('');
      setLatencyMs(null);
      return;
    }
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    setError('');
    setExpandedId(null);
    try {
      const data = await searchClauses(
        {
          query: q,
          linh_vuc: lv,
          loai_van_ban: dt,
          only_effective: eff === 'only_effective',
          top_k: 8,
        },
        controller.signal
      );
      if (abortRef.current === controller) {
        setResults(data.citations);
        setLatencyMs(data.latency_ms);
        setHasSearched(true);
        setLastSearchedQuery(q);
      }
    } catch (err) {
      if (err instanceof Error && err.name === 'AbortError') {
        return;
      }
      if (abortRef.current === controller) {
        setError(err instanceof Error ? err.message : 'Có lỗi xảy ra khi tìm kiếm.');
      }
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
        setLoading(false);
      }
    }
  }

  useEffect(() => {
    if (intent.seq > 0 && intent.seq !== handledSeqRef.current) {
      handledSeqRef.current = intent.seq;
      const nextDomain = intent.domain ?? '';
      const nextQuery = intent.query ?? '';
      const nextEff: EffectiveMode =
        intent.onlyEffective === false ? 'all' : 'only_effective';
      setSelectedDomain(nextDomain);
      setQuery(nextQuery);
      setEffectiveMode(nextEff);
      if (intent.autoRun && nextQuery.trim()) {
        void runSearch(nextQuery, nextDomain, nextEff);
      } else {
        setHasSearched(false);
        setResults([]);
        setLastSearchedQuery('');
      }
    }
  }, [intent]);

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    void runSearch();
  }

  function resetFilters() {
    setSelectedDomain('');
    setDocType('');
    setEffectiveMode('only_effective');
    if (hasSearched && lastSearchedQuery) {
      void runSearch(lastSearchedQuery, '', 'only_effective', '');
    }
  }

  const filteredDocs = documents.filter((d) => {
    if (selectedDomain && d.linh_vuc !== selectedDomain) return false;
    if (docType && d.loai_van_ban !== docType) return false;
    if (effectiveMode === 'only_effective' && d.trang_thai === 'het_hieu_luc') return false;
    return true;
  });

  const filteredResults = results.filter((c) => {
    if (docType) {
      const parent = documents.find((d) => d.so_hieu === c.so_hieu);
      if (parent && parent.loai_van_ban !== docType) return false;
    }
    return true;
  });

  return (
    <div className="flex flex-1 flex-col">
      <PageHeader
        eyebrow="MỤC 01 · CƠ SỞ DỮ LIỆU"
        title="Tra cứu văn bản pháp luật"
        description={`Tìm theo số hiệu, tên điều khoản hoặc mô tả nội dung quy định trên ${domains.length || 6} lĩnh vực pháp luật Việt Nam.`}
      />

      <div className="mx-auto w-full max-w-[1440px] flex-1 space-y-5 px-3.5 py-5 sm:px-6 sm:py-6 lg:px-10 xl:px-12">
        <form
          onSubmit={handleSubmit}
          className="flex flex-col gap-2 rounded-[8px] border border-line-strong bg-surface p-2 sm:flex-row sm:items-center sm:p-1.5 sm:pl-4"
        >
          <div className="flex min-w-0 flex-1 items-center gap-2 px-2 sm:px-0">
            <img
              src={kinhLupIcon}
              alt=""
              className="size-4 shrink-0 opacity-75 dark:brightness-0 dark:invert"
            />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Nhập số hiệu, từ khóa hoặc câu hỏi điều khoản cần tìm..."
              className="min-w-0 flex-1 bg-transparent py-2 text-[14.5px] text-ink placeholder:text-ink-muted focus:outline-none"
            />
          </div>
          <div className="flex w-full shrink-0 items-center gap-2 sm:w-auto">
            {loading && (
              <button
                type="button"
                onClick={handleCancel}
                className="inline-flex shrink-0 items-center justify-center rounded-[4px] border border-burgundy/40 px-3.5 py-2.5 text-sm font-semibold text-burgundy transition hover:bg-burgundy/10"
              >
                Hủy
              </button>
            )}
            <button
              type="submit"
              disabled={loading}
              className="inline-flex flex-1 shrink-0 items-center justify-center gap-2 rounded-[4px] bg-navy-btn px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-navy-btn-hover disabled:opacity-60 sm:flex-none"
            >
              {loading && <Loader2 className="size-4 animate-spin" />}
              Tìm kiếm
            </button>
          </div>
        </form>

        <div className="grid grid-cols-1 gap-5 pt-1 lg:grid-cols-[260px_1fr] lg:gap-7">
          {/* Mobile collapsible filter trigger */}
          <button
            type="button"
            onClick={() => setMobileFiltersOpen((prev) => !prev)}
            className="flex items-center justify-between rounded-[8px] border border-line-strong bg-surface px-3.5 py-2.5 text-xs font-semibold text-ink lg:hidden"
          >
            <span className="inline-flex items-center gap-2">
              <SlidersHorizontal className="size-3.5 text-navy" />
              Bộ lọc
              {selectedDomain
                ? ` · ${domainNameById.get(selectedDomain) ?? selectedDomain}`
                : ' · Tất cả lĩnh vực'}
              {docType ? ` · ${docType}` : ''}
            </span>
            <span className="text-navy">{mobileFiltersOpen ? 'Thu gọn' : 'Mở'}</span>
          </button>

          {/* Sidebar filter */}
          <aside
            className={`${
              mobileFiltersOpen ? 'block' : 'hidden'
            } h-fit space-y-5 rounded-[12px] border border-line bg-surface p-5 lg:block`}
          >
          <div>
            <div className="mb-2.5 text-[11px] font-bold uppercase tracking-[0.09em] text-ink-muted">
              Lĩnh vực pháp luật
            </div>
            <div className="space-y-1 text-[13px]">
              <button
                type="button"
                onClick={() => {
                  setSelectedDomain('');
                  if (hasSearched && lastSearchedQuery) {
                    void runSearch(lastSearchedQuery, '', effectiveMode);
                  }
                }}
                className={`flex w-full items-center justify-between rounded-[3px] px-2.5 py-1.5 text-left transition ${
                  selectedDomain === ''
                    ? 'bg-navy-soft font-semibold text-navy'
                    : 'text-ink-2 hover:bg-surface hover:text-navy'
                }`}
              >
                <span>Tất cả lĩnh vực</span>
                <span className="tabular-nums text-[11.5px] text-ink-muted">{documents.length}</span>
              </button>
              {domains.map((dom) => {
                const active = selectedDomain === dom.domain_id;
                return (
                  <button
                    key={dom.domain_id}
                    type="button"
                    onClick={() => {
                      setSelectedDomain(dom.domain_id);
                      if (hasSearched && lastSearchedQuery) {
                        void runSearch(lastSearchedQuery, dom.domain_id, effectiveMode);
                      }
                    }}
                    className={`flex w-full items-center justify-between gap-2 rounded-[3px] px-2.5 py-1.5 text-left transition ${
                      active
                        ? 'bg-navy-soft font-semibold text-navy'
                        : 'text-ink-2 hover:bg-surface hover:text-navy'
                    }`}
                  >
                    <span className="truncate">{dom.name}</span>
                    <span className="tabular-nums text-[11.5px] text-ink-muted">
                      {dom.document_count}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <div>
            <div className="mb-2.5 text-[11px] font-bold uppercase tracking-[0.09em] text-ink-muted">
              Tình trạng hiệu lực
            </div>
            <div className="space-y-2 text-[13px]">
              <label className="flex cursor-pointer items-center gap-2 text-ink-2">
                <input
                  type="radio"
                  name="eff_mode"
                  checked={effectiveMode === 'only_effective'}
                  onChange={() => {
                    setEffectiveMode('only_effective');
                    if (hasSearched && lastSearchedQuery) {
                      void runSearch(lastSearchedQuery, selectedDomain, 'only_effective');
                    }
                  }}
                  className="accent-navy"
                />
                <span className={effectiveMode === 'only_effective' ? 'font-semibold text-ink' : ''}>
                  Chỉ văn bản còn hiệu lực
                </span>
              </label>
              <label className="flex cursor-pointer items-center gap-2 text-ink-2">
                <input
                  type="radio"
                  name="eff_mode"
                  checked={effectiveMode === 'all'}
                  onChange={() => {
                    setEffectiveMode('all');
                    if (hasSearched && lastSearchedQuery) {
                      void runSearch(lastSearchedQuery, selectedDomain, 'all');
                    }
                  }}
                  className="accent-navy"
                />
                <span className={effectiveMode === 'all' ? 'font-semibold text-ink' : ''}>
                  Tất cả (kể cả hết hiệu lực)
                </span>
              </label>
            </div>
          </div>

          <div>
            <div className="mb-2 text-[11px] font-bold uppercase tracking-[0.09em] text-ink-muted">
              Loại văn bản
            </div>
            <select
              value={docType}
              onChange={(e) => {
                const nextDocType = e.target.value;
                setDocType(nextDocType);
                if (hasSearched && lastSearchedQuery) {
                  void runSearch(lastSearchedQuery, selectedDomain, effectiveMode, nextDocType);
                }
              }}
              className="w-full rounded border border-line-strong bg-surface px-2.5 py-2 text-[13px] text-ink focus:border-navy focus:outline-none"
            >
              <option value="">Tất cả loại văn bản</option>
              {docTypes.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            onClick={resetFilters}
            className="text-xs text-ink-muted underline underline-offset-4 hover:text-navy"
          >
            Xóa toàn bộ bộ lọc
          </button>
        </aside>

        {/* Results column */}
        <section>
          {error && (
            <div className="mb-4 border-l-[3px] border-burgundy bg-surface px-4 py-3 text-sm text-burgundy">
              {error}
            </div>
          )}

          {hasSearched ? (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line-strong pb-2.5 text-[13.5px] text-ink-2">
                <span>
                  Tìm thấy <strong className="tabular-nums text-ink">{filteredResults.length} điều khoản</strong>
                  {selectedDomain
                    ? ` thuộc lĩnh vực ${domainNameById.get(selectedDomain) ?? selectedDomain}`
                    : ''}
                  {effectiveMode === 'only_effective' ? ' (ẩn văn bản hết hiệu lực)' : ''}
                  {latencyMs !== null && (
                    <span className="ml-2 font-mono text-xs text-ink-muted">· {latencyMs} ms</span>
                  )}
                </span>
                <button
                  type="button"
                  onClick={() => onAskQuestion(lastSearchedQuery, selectedDomain)}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-navy hover:text-brass"
                >
                  Chuyển sang Hỏi đáp chi tiết <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>

              {loading ? (
                <div className="flex items-center justify-center gap-2 py-14 text-sm text-ink-muted">
                  <Loader2 className="h-4 w-4 animate-spin" /> Đang đối chiếu điều khoản...
                </div>
              ) : filteredResults.length === 0 ? (
                <div className="py-12 text-sm text-ink-muted">
                  Không tìm thấy điều khoản đủ độ tin cậy phù hợp với bộ lọc hiện tại. Thử nới lỏng
                  từ khóa hoặc chuyển sang “Tất cả lĩnh vực”.
                </div>
              ) : (
                <div className="divide-y divide-line">
                  {filteredResults.map((item) => {
                    const isOpen = expandedId === item.chunk_id;
                    const firstLine = item.excerpt.split('\n')[0] ?? '';
                    const cleanBody =
                      firstLine.startsWith('[') && firstLine.endsWith(']')
                        ? item.excerpt.slice(firstLine.length).trim()
                        : item.excerpt;
                    const shortPreview =
                      cleanBody.length > 320 ? `${cleanBody.slice(0, 320).trimEnd()}...` : cleanBody;

                    return (
                      <article key={item.chunk_id} className="py-5">
                        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted">
                          <span>
                            <strong className="tabular-nums text-navy">{item.so_hieu}</strong> ·{' '}
                            {item.ten_van_ban}
                          </span>
                          <StatusLabel status={item.trang_thai} />
                        </div>

                        <h2 className="mt-1 font-serif text-[19px] font-bold leading-snug text-ink">
                          {item.dieu || 'Điều khoản liên quan'}
                          {item.khoan ? ` - ${item.khoan}` : ''}
                        </h2>

                        <p className="mt-1.5 max-w-4xl text-[13.5px] leading-relaxed text-ink-2">
                          {shortPreview}
                        </p>

                        {isOpen && (
                          <div className="mt-3 rounded-[3px] border-l-[3px] border-navy bg-surface p-4 font-serif text-[14.5px] leading-[1.7] text-ink whitespace-pre-wrap">
                            {item.excerpt}
                          </div>
                        )}

                        <div className="mt-2.5 flex flex-wrap items-center gap-5 text-[12.5px]">
                          <button
                            type="button"
                            onClick={() => setExpandedId(isOpen ? null : item.chunk_id)}
                            className="inline-flex items-center gap-1 font-semibold text-navy hover:text-brass"
                          >
                            {isOpen ? 'Thu gọn nguyên văn' : 'Xem nguyên văn'}{' '}
                            <ArrowRight className="h-3.5 w-3.5" />
                          </button>
                          {item.source_url && (
                            <a
                              href={item.source_url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 text-ink-muted hover:text-navy"
                            >
                              Công báo Chính phủ <ExternalLink className="h-3 w-3" />
                            </a>
                          )}
                          <span className="text-ink-muted">
                            Lĩnh vực: {domainNameById.get(item.linh_vuc) ?? item.linh_vuc}
                          </span>
                        </div>
                      </article>
                    );
                  })}
                </div>
              )}
            </>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line-strong pb-2.5 text-[13.5px] text-ink-2">
                <span>
                  Đang hiển thị <strong className="tabular-nums text-ink">{filteredDocs.length} văn bản</strong>{' '}
                  {selectedDomain
                    ? `trong lĩnh vực ${domainNameById.get(selectedDomain) ?? selectedDomain}`
                    : 'trong toàn bộ kho dữ liệu'}
                </span>
                <span className="text-xs text-ink-muted">
                  Nhập từ khóa phía trên để tra cứu sâu tới từng Điều, Khoản
                </span>
              </div>

              {filteredDocs.length === 0 ? (
                <div className="py-12 text-sm text-ink-muted">
                  Chưa có văn bản phù hợp với bộ lọc hiện tại.
                </div>
              ) : (
                <div className="divide-y divide-line">
                  {filteredDocs.map((doc) => (
                    <article key={doc.doc_id} className="py-4">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted">
                        <span>
                          <strong className="tabular-nums text-navy">{doc.so_hieu}</strong> ·{' '}
                          {doc.loai_van_ban} · {domainNameById.get(doc.linh_vuc) ?? doc.linh_vuc}
                        </span>
                        <StatusLabel status={doc.trang_thai} />
                      </div>
                      <h2 className="mt-1 font-serif text-[18px] font-bold leading-snug text-ink">
                        {doc.ten_van_ban}
                      </h2>
                      <div className="mt-1.5 flex flex-wrap items-center gap-5 text-[12.5px] text-ink-muted">
                        {doc.ngay_hieu_luc && <span>Hiệu lực: {doc.ngay_hieu_luc}</span>}
                        <span className="tabular-nums">
                          {doc.structure_chunk_count.toLocaleString('vi-VN')} điều khoản
                        </span>
                        {doc.source_url && (
                          <a
                            href={doc.source_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-navy hover:text-brass"
                          >
                            Công báo Chính phủ <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </>
          )}
        </section>
      </div>
      </div>
    </div>
  );
}
