import { FormEvent, useState } from 'react';
import { ArrowRight, Check, Search } from 'lucide-react';
import { TabKey } from '../App';
import { DocumentInfo, LegalDomainInfo } from '../types';

interface HomeViewProps {
  documents: DocumentInfo[];
  domains: LegalDomainInfo[];
  structureChunkCount: number;
  onSearch: (query: string, onlyEffective: boolean) => void;
  onOpenDomain: (domainId: string) => void;
  onNavigate: (tab: TabKey) => void;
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

const POPULAR_QUERIES = [
  { label: 'Nghị định 168/2024', query: 'Theo Điều 7 Nghị định 168/2024, vượt đèn đỏ xe máy phạt bao nhiêu?' },
  { label: 'Hợp đồng lao động', query: 'Đơn phương chấm dứt hợp đồng lao động cần báo trước bao lâu?' },
  { label: 'Tách thửa đất', query: 'Điều kiện tách thửa đất và sang tên sổ đỏ gồm những gì?' },
  { label: 'Thời hiệu khởi kiện', query: 'Thời hiệu khởi kiện quyết định hành chính là bao nhiêu năm?' },
];

export function HomeView({
  documents,
  domains,
  structureChunkCount,
  onSearch,
  onOpenDomain,
  onNavigate,
}: HomeViewProps) {
  const [query, setQuery] = useState('');
  const [onlyEffective, setOnlyEffective] = useState(true);

  const domainNameById = new Map(domains.map((d) => [d.domain_id, d.name]));
  const recentDocs = [...documents]
    .sort((a, b) => (b.ngay_hieu_luc || b.created_at).localeCompare(a.ngay_hieu_luc || a.created_at))
    .slice(0, 3);

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    onSearch(query.trim(), onlyEffective);
  }

  return (
    <div className="flex flex-1 flex-col">
      {/* Hero section */}
      <section className="bg-hero text-white">
        <div className="mx-auto grid max-w-[1360px] grid-cols-1 items-center gap-8 px-3.5 py-7 sm:px-6 sm:py-10 lg:grid-cols-12 lg:gap-12 lg:px-10 lg:py-12 xl:px-12">
          <div className="lg:col-span-7">
            <div className="mb-3.5 text-[11px] font-semibold uppercase tracking-[0.13em] text-[#D9C59A]">
              Cơ sở dữ liệu pháp luật Việt Nam · Cập nhật 2025-2026
            </div>
            <h1 className="font-serif text-[26px] font-bold leading-[1.18] tracking-tight text-white sm:text-4xl lg:text-[46px]">
              Tra cứu quy định pháp luật
              <br />
              từ nguồn có thể đối chiếu
            </h1>
            <p className="mt-3.5 max-w-xl text-[14.5px] leading-relaxed text-[#CBD3E1] sm:mt-4 sm:text-[15px]">
              Tìm kiếm theo số hiệu, điều khoản hoặc diễn đạt đời thường. Mỗi nhận định đều dẫn
              chiếu trực tiếp đến Điều, Khoản gốc và tình trạng hiệu lực hiện hành.
            </p>

            <form
              onSubmit={handleSubmit}
              className="mt-5 flex flex-col gap-2 rounded bg-surface p-2 text-ink sm:mt-6 sm:flex-row sm:items-center sm:p-1.5 sm:pl-4"
            >
              <div className="flex min-w-0 flex-1 items-center gap-2 px-2 sm:px-0">
                <Search className="h-4 w-4 shrink-0 text-ink-muted" strokeWidth={1.8} />
                <input
                  type="text"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Nhập số hiệu (168/2024/NĐ-CP), từ khóa hoặc tình huống..."
                  className="min-w-0 flex-1 bg-transparent py-2 text-sm text-ink placeholder:text-ink-muted focus:outline-none"
                />
              </div>
              <div className="flex items-center justify-between gap-2 border-t border-line px-1 pt-2 sm:border-t-0 sm:px-0 sm:pt-0">
                <button
                  type="button"
                  onClick={() => setOnlyEffective((prev) => !prev)}
                  className="inline-flex items-center gap-2 text-xs text-ink-2 sm:border-r sm:border-line sm:pr-3"
                >
                  <span
                    className={`flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-[2px] ${
                      onlyEffective ? 'bg-navy-btn text-white' : 'border border-line-strong bg-surface'
                    }`}
                  >
                    {onlyEffective && <Check className="h-2.5 w-2.5" strokeWidth={3} />}
                  </span>
                  <span className="whitespace-nowrap">Chỉ còn hiệu lực</span>
                </button>
                <button
                  type="submit"
                  className="inline-flex shrink-0 items-center justify-center rounded bg-navy-btn px-4 py-2 text-sm font-semibold text-white transition hover:bg-navy-btn-hover sm:px-5 sm:py-2.5"
                >
                  Tra cứu
                </button>
              </div>
            </form>

            <div className="mt-3.5 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-[#B4C0D4]">
              <span>Tra cứu nhiều:</span>
              {POPULAR_QUERIES.map((item) => (
                <button
                  key={item.label}
                  type="button"
                  onClick={() => onSearch(item.query, onlyEffective)}
                  className="border-b border-white/30 pb-0.5 text-[#F3F4F6] transition hover:border-white hover:text-white"
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          <aside className="rounded-[3px] border-t-[3px] border-brass bg-surface px-5 py-4 text-ink lg:col-span-5">
            <div className="flex items-baseline justify-between border-b border-line pb-2.5">
              <h2 className="font-serif text-[17px] font-bold text-navy">Văn bản mới trong kho</h2>
              <button
                type="button"
                onClick={() => onNavigate('documents')}
                className="text-xs font-semibold text-brass hover:underline"
              >
                Xem tất cả {documents.length} văn bản
              </button>
            </div>

            {recentDocs.length === 0 ? (
              <div className="py-6 text-sm text-ink-muted">
                Kho văn bản đang trống. Mở mục{' '}
                <button
                  type="button"
                  onClick={() => onNavigate('documents')}
                  className="font-semibold text-navy underline"
                >
                  Kho văn bản
                </button>{' '}
                để nạp dữ liệu chính thống.
              </div>
            ) : (
              <div className="divide-y divide-line">
                {recentDocs.map((doc) => (
                  <button
                    key={doc.doc_id}
                    type="button"
                    onClick={() => onOpenDomain(doc.linh_vuc)}
                    className="block w-full py-3 text-left transition hover:bg-paper/60"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="tabular-nums text-xs font-bold text-navy">{doc.so_hieu}</span>
                      <StatusLabel status={doc.trang_thai} />
                    </div>
                    <div className="mt-1 line-clamp-2 text-[13px] font-semibold leading-snug text-ink">
                      {doc.ten_van_ban}
                    </div>
                    <div className="mt-1 text-[11.5px] text-ink-muted">
                      Lĩnh vực: {domainNameById.get(doc.linh_vuc) ?? doc.linh_vuc}
                      {doc.ngay_hieu_luc ? ` · Hiệu lực: ${doc.ngay_hieu_luc}` : ''}
                    </div>
                  </button>
                ))}
              </div>
            )}
          </aside>
        </div>
      </section>

      {/* Main lower editorial sections */}
      <main className="mx-auto flex w-full max-w-[1360px] flex-1 flex-col justify-between gap-7 px-3.5 py-6 sm:gap-9 sm:px-6 sm:py-8 lg:px-10 xl:px-12">
        <section>
          <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2 border-b border-line-strong pb-2">
            <h2 className="font-serif text-[21px] font-bold text-ink">
              Danh mục {domains.length || 6} lĩnh vực pháp luật
            </h2>
            <span className="tabular-nums text-[11.5px] font-semibold uppercase tracking-[0.06em] text-ink-muted">
              {documents.length} văn bản
              {structureChunkCount > 0
                ? ` · ${structureChunkCount.toLocaleString('vi-VN')} điều khoản`
                : ''}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-2.5 sm:gap-3.5 md:grid-cols-3 xl:grid-cols-6">
            {domains.map((dom, idx) => (
              <button
                key={dom.domain_id}
                type="button"
                onClick={() => onOpenDomain(dom.domain_id)}
                className="flex flex-col rounded border border-line bg-surface p-3 text-left transition hover:border-navy sm:p-3.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-serif text-[13px] font-bold text-brass">
                    {String(idx + 1).padStart(2, '0')}
                  </span>
                  <span className="tabular-nums text-[11.5px] text-ink-muted">
                    {dom.document_count} văn bản
                  </span>
                </div>
                <div className="mt-1.5 text-[13.5px] font-bold leading-snug text-navy">
                  {dom.name}
                </div>
                <div className="mt-1 line-clamp-2 text-[11.5px] leading-snug text-ink-2">
                  {dom.representative_laws}
                </div>
              </button>
            ))}
          </div>
        </section>

        <section className="grid grid-cols-1 gap-7 md:grid-cols-3">
          <div className="flex flex-col justify-between gap-3 border-t-2 border-navy pt-3.5">
            <div>
              <h3 className="font-serif text-[18px] font-bold text-ink">
                Tra cứu văn bản và điều khoản
              </h3>
              <p className="mt-1.5 text-[13.2px] leading-relaxed text-ink-2">
                Tìm chính xác theo số hiệu hoặc nội dung cần quan tâm; lọc nhanh theo lĩnh vực, loại
                văn bản và tình trạng hiệu lực.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('search')}
              className="inline-flex items-center gap-1.5 self-start text-[12.5px] font-semibold text-navy hover:text-brass"
            >
              Mở mục Tra cứu <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="flex flex-col justify-between gap-3 border-t-2 border-navy pt-3.5">
            <div>
              <h3 className="font-serif text-[18px] font-bold text-ink">
                Phân tích tình huống nhiều hành vi
              </h3>
              <p className="mt-1.5 text-[13.2px] leading-relaxed text-ink-2">
                Mô tả vụ việc thực tế để bóc tách từng vấn đề pháp lý, đối chiếu khung xử lý và lập
                danh mục văn bản viện dẫn.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('analyze')}
              className="inline-flex items-center gap-1.5 self-start text-[12.5px] font-semibold text-navy hover:text-brass"
            >
              Lập phiếu phân tích <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="flex flex-col justify-between gap-3 border-t-2 border-navy pt-3.5">
            <div>
              <h3 className="font-serif text-[18px] font-bold text-ink">
                Hỏi đáp kèm nguyên văn gốc
              </h3>
              <p className="mt-1.5 text-[13.2px] leading-relaxed text-ink-2">
                Đọc lời giải thích ngắn gọn bên cạnh trang nguyên văn điều luật, có đánh dấu đoạn
                then chốt và liên kết Công báo Chính phủ.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('chat')}
              className="inline-flex items-center gap-1.5 self-start text-[12.5px] font-semibold text-navy hover:text-brass"
            >
              Đặt câu hỏi tra cứu <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </section>
      </main>
    </div>
  );
}
