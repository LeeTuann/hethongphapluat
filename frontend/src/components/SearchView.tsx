import { useEffect, useState } from 'react';
import { Loader2, ExternalLink } from 'lucide-react';
import kinhLupIcon from '../assets/kinh-lup.svg';
import { sendChat } from '../api';
import { getDomainLabel, LEGAL_DOMAINS, STATUS_BADGE_MAP } from '../constants/legalCatalog';
import { Citation, DocumentInfo, RetrievedChunkScore, TrangThaiHieuLuc } from '../types';
import { PageHeader } from './PageHeader';

interface SearchViewProps {
  documents: DocumentInfo[];
  initialQuery?: string;
  initialDomain?: string;
  initialOnlyEffective?: boolean;
  onOpenInChat: (query: string, citations?: Citation[], answer?: string) => void;
}

const SAMPLE_CLAUSES = [
  {
    id: 'sample-36',
    so_hieu: '18/VBHN-VPQH',
    ten_van_ban: 'Bộ luật Lao động (Văn bản hợp nhất 2026) · Chương III',
    dieu: 'Điều 36. Quyền đơn phương chấm dứt hợp đồng lao động của người sử dụng lao động',
    khoan: 'Khoản 1, Khoản 2',
    linh_vuc: 'kinh_te_lao_dong',
    loai_van_ban: 'Bộ luật',
    trang_thai: 'con_hieu_luc' as TrangThaiHieuLuc,
    excerpt:
      'Khi đơn phương chấm dứt hợp đồng lao động, người sử dụng lao động phải báo trước ít nhất 45 ngày đối với hợp đồng lao động không xác định thời hạn, ít nhất 30 ngày đối với hợp đồng có thời hạn từ 12 đến 36 tháng và ít nhất 03 ngày làm việc đối với hợp đồng dưới 12 tháng.',
    source_url: 'https://vbpl.vn',
  },
  {
    id: 'sample-35',
    so_hieu: '18/VBHN-VPQH',
    ten_van_ban: 'Bộ luật Lao động (Văn bản hợp nhất 2026) · Chương III',
    dieu: 'Điều 35. Quyền đơn phương chấm dứt hợp đồng lao động của người lao động',
    khoan: 'Khoản 1, Khoản 2',
    linh_vuc: 'kinh_te_lao_dong',
    loai_van_ban: 'Bộ luật',
    trang_thai: 'con_hieu_luc' as TrangThaiHieuLuc,
    excerpt:
      'Người lao động có quyền đơn phương chấm dứt hợp đồng lao động nhưng phải báo trước cho người sử dụng lao động theo quy định tại khoản 1. Khoản 2 quy định các trường hợp người lao động được nghỉ việc mà không cần báo trước.',
    source_url: 'https://vbpl.vn',
  },
  {
    id: 'sample-41',
    so_hieu: '18/VBHN-VPQH',
    ten_van_ban: 'Bộ luật Lao động (Văn bản hợp nhất 2026) · Chương III',
    dieu: 'Điều 41. Nghĩa vụ của người sử dụng lao động khi đơn phương chấm dứt trái pháp luật',
    khoan: 'Khoản 1, Khoản 2, Khoản 3',
    linh_vuc: 'kinh_te_lao_dong',
    loai_van_ban: 'Bộ luật',
    trang_thai: 'con_hieu_luc' as TrangThaiHieuLuc,
    excerpt:
      'Phải nhận người lao động trở lại làm việc theo hợp đồng đã giao kết; trả tiền lương, đóng bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp trong những ngày không được làm việc và trả thêm ít nhất 02 tháng tiền lương theo hợp đồng lao động.',
    source_url: 'https://vbpl.vn',
  },
];

export function SearchView({
  documents,
  initialQuery = '',
  initialDomain = 'all',
  initialOnlyEffective = true,
  onOpenInChat,
}: SearchViewProps) {
  const [query, setQuery] = useState(
    initialQuery || 'đơn phương chấm dứt hợp đồng lao động báo trước'
  );
  const [selectedDomain, setSelectedDomain] = useState(initialDomain);
  const [effectFilter, setEffectFilter] = useState<'con_hieu_luc' | 'bao_gom_sua_doi' | 'all'>(
    initialOnlyEffective ? 'con_hieu_luc' : 'all'
  );
  const [docType, setDocType] = useState('all');
  const [sortBy, setSortBy] = useState<'relevance' | 'so_hieu'>('relevance');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [results, setResults] = useState<RetrievedChunkScore[]>([]);
  const [hasSearched, setHasSearched] = useState(false);
  const [selectedClause, setSelectedClause] = useState<{
    title: string;
    so_hieu: string;
    content: string;
    source_url: string;
  } | null>(null);

  useEffect(() => {
    if (initialQuery) {
      setQuery(initialQuery);
      void executeSearch(initialQuery);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialQuery]);

  useEffect(() => {
    setSelectedDomain(initialDomain);
  }, [initialDomain]);

  async function executeSearch(searchText: string) {
    const q = searchText.trim();
    if (!q) return;
    setLoading(true);
    setError('');
    try {
      const res = await sendChat({
        query: q,
        mode: 'hybrid',
        only_effective: effectFilter === 'con_hieu_luc',
        enable_crag: false,
        top_k: 8,
      });
      setResults(res.retrieved_chunks || []);
      setHasSearched(true);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Không thể kết nối Backend để tra cứu điều khoản.'
      );
      setHasSearched(true);
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    void executeSearch(query);
  }

  function resetFilters() {
    setSelectedDomain('all');
    setEffectFilter('con_hieu_luc');
    setDocType('all');
  }

  // Filter live retrieved results by metadata if documents exist
  const docMap = new Map(documents.map((d) => [d.doc_id, d]));
  const filteredResults = results.filter((item) => {
    const doc = docMap.get(item.doc_id);
    if (selectedDomain !== 'all' && doc && doc.linh_vuc !== selectedDomain) return false;
    if (docType !== 'all' && doc && doc.loai_van_ban !== docType) return false;
    if (effectFilter === 'con_hieu_luc' && item.trang_thai === 'het_hieu_luc') return false;
    if (effectFilter === 'bao_gom_sua_doi' && item.trang_thai === 'het_hieu_luc') return false;
    return true;
  });

  const sortedResults = [...filteredResults].sort((a, b) =>
    sortBy === 'so_hieu'
      ? a.so_hieu.localeCompare(b.so_hieu)
      : b.rerank_score - a.rerank_score
  );

  const displaySample = !hasSearched && results.length === 0;
  const filteredSamples = SAMPLE_CLAUSES.filter((item) => {
    if (selectedDomain !== 'all' && item.linh_vuc !== selectedDomain) return false;
    if (docType !== 'all' && item.loai_van_ban !== docType) return false;
    return true;
  });

  const totalDocs = documents.length > 0 ? documents.length : 21;
  const docTypes = Array.from(
    new Set(
      documents.length > 0
        ? documents.map((d) => d.loai_van_ban).filter(Boolean)
        : ['Luật', 'Bộ luật', 'Nghị định', 'Thông tư']
    )
  );

  return (
    <div className="flex flex-col">
      <PageHeader
        eyebrow="MỤC 01 · CƠ SỞ DỮ LIỆU"
        title="Tra cứu văn bản pháp luật"
        description="Tìm theo số hiệu, tên điều khoản hoặc mô tả nội dung quy định trên 6 lĩnh vực pháp luật Việt Nam."
      />

      <div className="mx-auto w-full max-w-[1440px] px-6 py-6 lg:px-16">
        {/* Search bar */}
        <form
          onSubmit={handleSubmit}
          className="flex flex-wrap items-center gap-2.5 rounded-[4px] border border-[#cbcabf] bg-white py-1.5 pl-4 pr-1.5 sm:flex-nowrap"
        >
          <img src={kinhLupIcon} alt="" className="h-4 w-4 shrink-0" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Nhập số hiệu, tên điều khoản hoặc nội dung quy định cần tìm..."
            className="min-w-0 flex-1 bg-transparent py-1.5 text-[14px] text-[#19191c] placeholder-[#69727c] focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading}
            className="inline-flex shrink-0 items-center gap-2 rounded-[4px] bg-[#1c2c4e] px-[19px] py-[9px] text-[13px] font-semibold text-white transition hover:bg-[#253a66] disabled:opacity-60"
          >
            {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            Tìm kiếm
          </button>
        </form>

        {error && (
          <div className="mt-3 rounded-[8px] border border-[#e4c8c6] bg-[#fdf3f2] px-4 py-2.5 text-[12px] text-[#922e2b]">
            {error}
          </div>
        )}

        {/* Filter sidebar + results */}
        <div className="mt-5 grid gap-6 lg:grid-cols-[252px_1fr]">
          {/* Left filter card */}
          <aside className="h-fit rounded-[12px] border border-[#e4e1d8] bg-white p-4">
            <div>
              <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#69727c]">
                LĨNH VỰC PHÁP LUẬT
              </p>
              <div className="mt-2.5 space-y-1">
                <button
                  type="button"
                  onClick={() => setSelectedDomain('all')}
                  className={`flex w-full items-center justify-between rounded-[4px] px-2 py-1 text-left text-[12px] transition ${
                    selectedDomain === 'all'
                      ? 'bg-[#edf0f5] font-semibold text-[#1c2c4e]'
                      : 'text-[#535d69] hover:bg-[#f7f8f3]'
                  }`}
                >
                  <span>Tất cả lĩnh vực</span>
                  <span className="text-[11px] text-[#69727c]">{totalDocs}</span>
                </button>
                {LEGAL_DOMAINS.map((dom) => {
                  const count =
                    documents.length > 0
                      ? documents.filter((d) => d.linh_vuc === dom.key).length
                      : dom.sampleCount;
                  const active = selectedDomain === dom.key;
                  return (
                    <button
                      key={dom.key}
                      type="button"
                      onClick={() => setSelectedDomain(dom.key)}
                      className={`flex w-full items-center justify-between rounded-[4px] px-2 py-1 text-left text-[12px] transition ${
                        active
                          ? 'bg-[#edf0f5] font-semibold text-[#1c2c4e]'
                          : 'text-[#535d69] hover:bg-[#f7f8f3]'
                      }`}
                    >
                      <span>{dom.name}</span>
                      <span className="text-[11px] text-[#69727c]">{count}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="mt-5">
              <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#69727c]">
                TÌNH TRẠNG HIỆU LỰC
              </p>
              <div className="mt-2 space-y-2 text-[12px]">
                {[
                  { value: 'con_hieu_luc', label: 'Chỉ văn bản còn hiệu lực' },
                  { value: 'bao_gom_sua_doi', label: 'Bao gồm văn bản đã sửa đổi' },
                  { value: 'all', label: 'Tất cả (kể cả hết hiệu lực)' },
                ].map((opt) => {
                  const active = effectFilter === opt.value;
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      onClick={() =>
                        setEffectFilter(
                          opt.value as 'con_hieu_luc' | 'bao_gom_sua_doi' | 'all'
                        )
                      }
                      className={`flex w-full items-center gap-2 text-left ${
                        active ? 'font-semibold text-[#1c2c4e]' : 'text-[#535d69]'
                      }`}
                    >
                      <span>{active ? '◉' : '○'}</span>
                      <span>{opt.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="mt-5">
              <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#69727c]">
                LOẠI VĂN BẢN
              </p>
              <select
                value={docType}
                onChange={(e) => setDocType(e.target.value)}
                className="mt-2 w-full rounded-[4px] border border-[#cbcabf] bg-white px-2.5 py-2 text-[12px] text-[#19191c] focus:border-[#1c2c4e] focus:outline-none"
              >
                <option value="all">Tất cả loại văn bản</option>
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
              className="mt-5 text-[12px] text-[#69727c] underline hover:text-[#1c2c4e]"
            >
              Xóa toàn bộ bộ lọc
            </button>
          </aside>

          {/* Right results card */}
          <div className="rounded-[12px] border border-[#e4e1d8] bg-white px-6 py-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#dcded4] pb-3">
              <p className="text-[13px] text-[#535d69]">
                Tìm thấy{' '}
                <strong className="text-[#19191c]">
                  {displaySample ? filteredSamples.length : sortedResults.length} điều khoản
                </strong>
                {selectedDomain !== 'all'
                  ? ` thuộc lĩnh vực ${getDomainLabel(selectedDomain)}`
                  : ''}
                {effectFilter === 'con_hieu_luc' ? ' (ẩn văn bản hết hiệu lực)' : ''}
                {displaySample ? ' · dữ liệu minh họa' : ''}
              </p>
              <label className="flex items-center gap-1.5 text-[11px] text-[#535d69]">
                <span>Sắp xếp:</span>
                <select
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as 'relevance' | 'so_hieu')}
                  className="bg-transparent font-bold text-[#19191c] focus:outline-none"
                >
                  <option value="relevance">Độ liên quan</option>
                  <option value="so_hieu">Số hiệu văn bản</option>
                </select>
              </label>
            </div>

            <div className="divide-y divide-[#dcded4]">
              {displaySample &&
                filteredSamples.map((item) => {
                  const badge = STATUS_BADGE_MAP[item.trang_thai];
                  return (
                    <article key={item.id} className="space-y-2 py-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-[11px]">
                          <span className="font-bold text-[#1c2c4e]">{item.so_hieu}</span>{' '}
                          <span className="text-[#69727c]">· {item.ten_van_ban}</span>
                        </p>
                        <span
                          className={`inline-flex items-center gap-1 rounded-[5px] px-2 py-0.5 text-[11px] font-semibold ${badge.bg} ${badge.text}`}
                        >
                          {badge.dot} {badge.label}
                        </span>
                      </div>
                      <h3 className="font-serif-legal text-[18px] font-bold leading-6 text-[#19191c]">
                        {item.dieu}
                      </h3>
                      <p className="max-w-[820px] text-[13px] leading-[21px] text-[#535d69]">
                        {item.excerpt}
                      </p>
                      <div className="flex flex-wrap items-center gap-5 pt-1 text-[12px]">
                        <button
                          type="button"
                          onClick={() =>
                            setSelectedClause({
                              title: item.dieu,
                              so_hieu: item.so_hieu,
                              content: item.excerpt,
                              source_url: item.source_url,
                            })
                          }
                          className="font-semibold text-[#a9761f] hover:underline"
                        >
                          Xem nguyên văn →
                        </button>
                        <a
                          href={item.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 text-[#69727c] hover:text-[#1c2c4e]"
                        >
                          Công báo Chính phủ <ExternalLink className="h-3 w-3" />
                        </a>
                        <span className="text-[#69727c]">Vị trí: {item.khoan}</span>
                      </div>
                    </article>
                  );
                })}

              {!displaySample && sortedResults.length === 0 && (
                <div className="py-12 text-center">
                  <p className="font-serif-legal text-[16px] font-bold text-[#1c2c4e]">
                    Không tìm thấy điều khoản phù hợp
                  </p>
                  <p className="mt-1 text-[12px] text-[#69727c]">
                    Hãy thử từ khóa khác, nới lỏng bộ lọc hiệu lực hoặc kiểm tra dữ liệu trong Kho văn bản.
                  </p>
                </div>
              )}

              {!displaySample &&
                sortedResults.map((chunk) => {
                  const statusKey = (chunk.trang_thai as TrangThaiHieuLuc) || 'con_hieu_luc';
                  const badge =
                    STATUS_BADGE_MAP[statusKey] || STATUS_BADGE_MAP.con_hieu_luc;
                  return (
                    <article key={chunk.chunk_id} className="space-y-2 py-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-[11px]">
                          <span className="font-bold text-[#1c2c4e]">{chunk.so_hieu}</span>{' '}
                          <span className="text-[#69727c]">· {chunk.ten_van_ban}</span>
                        </p>
                        <span
                          className={`inline-flex items-center gap-1 rounded-[5px] px-2 py-0.5 text-[11px] font-semibold ${badge.bg} ${badge.text}`}
                        >
                          {badge.dot} {badge.label}
                        </span>
                      </div>
                      <h3 className="font-serif-legal text-[18px] font-bold leading-6 text-[#19191c]">
                        {chunk.dieu || 'Điều khoản liên quan'}
                      </h3>
                      <p className="line-clamp-3 max-w-[820px] text-[13px] leading-[21px] text-[#535d69]">
                        {chunk.content}
                      </p>
                      <div className="flex flex-wrap items-center gap-5 pt-1 text-[12px]">
                        <button
                          type="button"
                          onClick={() =>
                            setSelectedClause({
                              title: chunk.dieu || chunk.ten_van_ban,
                              so_hieu: chunk.so_hieu,
                              content: chunk.content,
                              source_url: chunk.source_url,
                            })
                          }
                          className="font-semibold text-[#a9761f] hover:underline"
                        >
                          Xem nguyên văn →
                        </button>
                        <button
                          type="button"
                          onClick={() => onOpenInChat(query)}
                          className="font-semibold text-[#1c2c4e] hover:underline"
                        >
                          Hỏi đáp AI về điều này
                        </button>
                        <a
                          href={chunk.source_url || 'https://vbpl.vn'}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 text-[#69727c] hover:text-[#1c2c4e]"
                        >
                          Công báo Chính phủ <ExternalLink className="h-3 w-3" />
                        </a>
                        {chunk.khoan && (
                          <span className="text-[#69727c]">Vị trí: {chunk.khoan}</span>
                        )}
                      </div>
                    </article>
                  );
                })}
            </div>
          </div>
        </div>
      </div>

      {/* Modal nguyên văn */}
      {selectedClause && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-[12px] border border-[#e4e1d8] bg-white shadow-xl">
            <div className="h-[3px] w-full bg-[#1c2c4e]" />
            <div className="flex items-start justify-between gap-4 border-b border-[#dcded4] px-6 py-4">
              <div>
                <p className="text-[11px] font-bold text-[#80571e]">{selectedClause.so_hieu}</p>
                <h3 className="mt-1 font-serif-legal text-[18px] font-bold text-[#19191c]">
                  {selectedClause.title}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setSelectedClause(null)}
                className="rounded-[4px] border border-[#cbcabf] px-2.5 py-1 text-[12px] text-[#535d69] hover:bg-[#f7f8f3]"
              >
                Đóng
              </button>
            </div>
            <div className="px-6 py-5">
              <pre className="whitespace-pre-wrap font-serif-legal text-[13px] leading-[24px] text-[#19191c]">
                {selectedClause.content}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
