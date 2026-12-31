import { FormEvent, useState } from 'react';
import { ArrowRight, Check } from 'lucide-react';
import kinhLupIcon from '../assets/kinh-lup.svg';
import { getStatusBadge } from '../constants/legalCatalog';
import { Citation, DocumentInfo, LegalDomainInfo } from '../types';

export type NavTab =
  | 'home'
  | 'search'
  | 'scenario'
  | 'chat'
  | 'compare'
  | 'eval'
  | 'library'
  | 'admin';

interface HomeViewProps {
  documents: DocumentInfo[];
  domains: LegalDomainInfo[];
  chunkCount: number;
  onNavigate: (
    tab: NavTab,
    options?: {
      query?: string;
      domain?: string;
      onlyEffective?: boolean;
      autoRun?: boolean;
      citations?: Citation[];
      answer?: string;
    }
  ) => void;
}

const POPULAR_QUERIES = [
  {
    label: 'Nghị định 168/2024',
    query: 'Theo Điều 7 Nghị định 168/2024, vượt đèn đỏ xe máy phạt bao nhiêu?',
  },
  {
    label: 'Hợp đồng lao động',
    query: 'Đơn phương chấm dứt hợp đồng lao động cần báo trước bao lâu?',
  },
  {
    label: 'Tách thửa đất',
    query: 'Điều kiện tách thửa đất và sang tên sổ đỏ gồm những gì?',
  },
  {
    label: 'Thời hiệu khởi kiện',
    query: 'Thời hiệu khởi kiện quyết định hành chính là bao nhiêu năm?',
  },
];

export function HomeView({ documents, domains, chunkCount, onNavigate }: HomeViewProps) {
  const [query, setQuery] = useState('');
  const [onlyEffective, setOnlyEffective] = useState(true);

  const domainNameById = new Map(domains.map((d) => [d.domain_id, d.name]));
  const recentDocs = [...documents]
    .sort((a, b) => (b.ngay_hieu_luc || b.created_at).localeCompare(a.ngay_hieu_luc || a.created_at))
    .slice(0, 3);

  function handleSearch(e: FormEvent) {
    e.preventDefault();
    onNavigate('search', { query: query.trim(), onlyEffective, autoRun: Boolean(query.trim()) });
  }

  return (
    <div className="flex flex-1 flex-col">
      {/* Figma Hero section */}
      <section className="bg-hero text-white">
        <div className="mx-auto grid max-w-[1440px] grid-cols-1 items-center gap-8 px-3.5 py-7 sm:px-6 sm:py-10 lg:grid-cols-[1fr_480px] lg:gap-12 lg:px-10 lg:py-12 xl:grid-cols-[1fr_520px] xl:px-12">
          {/* Left hero search */}
          <div className="flex flex-col justify-center gap-4">
            <p className="text-[10.5px] font-bold uppercase tracking-[0.12em] text-gold">
              Cơ sở dữ liệu pháp luật Việt Nam · Cập nhật 2025-2026
            </p>
            <h1 className="font-serif-legal text-[27px] font-bold leading-[1.2] text-white sm:text-[38px] lg:text-[42px] lg:leading-[1.18]">
              Tra cứu quy định pháp luật
              <br />
              từ nguồn có thể đối chiếu
            </h1>
            <p className="max-w-[660px] text-[14px] leading-[1.6] text-[#d5dae5]">
              Tìm kiếm theo số hiệu, điều khoản hoặc diễn đạt đời thường. Mỗi nhận định đều dẫn
              chiếu trực tiếp đến Điều, Khoản gốc và tình trạng hiệu lực hiện hành.
            </p>

            <form
              onSubmit={handleSearch}
              className="mt-1 flex flex-col gap-2 rounded-[8px] border border-white/15 bg-surface p-2 text-ink sm:flex-row sm:items-center sm:p-1.5 sm:pl-3.5"
            >
              <div className="flex min-w-0 flex-1 items-center gap-2 px-1.5 sm:px-0">
                <img
                  src={kinhLupIcon}
                  alt=""
                  className="size-4 shrink-0 opacity-75 dark:brightness-0 dark:invert"
                />
                <input
                  type="text"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Nhập số hiệu (168/2024/NĐ-CP), từ khóa hoặc tình huống..."
                  className="min-w-0 flex-1 bg-transparent py-2 text-[13.5px] text-ink placeholder:text-ink-muted focus:outline-none"
                />
              </div>
              <div className="flex items-center justify-between gap-2 border-t border-line px-1 pt-2 sm:border-t-0 sm:px-0 sm:pt-0">
                <button
                  type="button"
                  onClick={() => setOnlyEffective((v) => !v)}
                  className="inline-flex shrink-0 items-center gap-1.5 text-[11.5px] text-ink-2 hover:text-navy sm:border-r sm:border-line sm:pr-3"
                >
                  <span
                    className={`flex size-3.5 shrink-0 items-center justify-center rounded-[2px] ${
                      onlyEffective
                        ? 'bg-navy-btn text-white'
                        : 'border border-line-strong bg-surface'
                    }`}
                  >
                    {onlyEffective && <Check className="size-2.5" strokeWidth={3} />}
                  </span>
                  <span className="whitespace-nowrap">Chỉ còn hiệu lực</span>
                </button>
                <button
                  type="submit"
                  className="shrink-0 rounded-[4px] bg-navy-btn px-4 py-2 text-[13px] font-semibold text-white transition hover:bg-navy-btn-hover sm:px-[19px] sm:py-[9px]"
                >
                  Tra cứu
                </button>
              </div>
            </form>

            <div className="flex flex-wrap items-center gap-2 pt-0.5 text-[11px]">
              <span className="text-[#aab3c5]">Tra cứu nhiều:</span>
              {POPULAR_QUERIES.map((item) => (
                <button
                  key={item.label}
                  type="button"
                  onClick={() =>
                    onNavigate('search', { query: item.query, onlyEffective, autoRun: true })
                  }
                  className="rounded-[5px] border border-[#4a5877] bg-[#2a3a5c] px-2.5 py-1 text-[11px] text-white transition hover:border-gold hover:text-gold"
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          {/* Right recent documents card */}
          <aside className="rounded-[10px] border border-line border-t-[3px] border-t-brass bg-surface px-5 py-4 text-ink">
            <div className="flex items-baseline justify-between gap-2 border-b border-line pb-2.5">
              <h2 className="font-serif-legal text-[17px] font-bold text-navy">
                Văn bản mới trong kho
              </h2>
              <button
                type="button"
                onClick={() => onNavigate('library')}
                className="shrink-0 text-xs font-semibold text-brass hover:underline"
              >
                Xem tất cả ({documents.length})
              </button>
            </div>

            {recentDocs.length === 0 ? (
              <div className="py-6 text-sm text-ink-muted">
                Kho văn bản đang trống. Mở mục{' '}
                <button
                  type="button"
                  onClick={() => onNavigate('admin')}
                  className="font-semibold text-navy underline"
                >
                  Quản trị tài liệu
                </button>{' '}
                để nạp toàn bộ 6 lĩnh vực.
              </div>
            ) : (
              <div className="divide-y divide-line">
                {recentDocs.map((doc) => {
                  const badge = getStatusBadge(doc.trang_thai);
                  return (
                    <button
                      key={doc.doc_id}
                      type="button"
                      onClick={() =>
                        onNavigate('search', { domain: doc.linh_vuc, query: '', autoRun: false })
                      }
                      className="block w-full py-3 text-left transition hover:bg-paper/60"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="tabular-nums text-xs font-bold text-navy">
                          {doc.so_hieu}
                        </span>
                        <span
                          className={`inline-flex shrink-0 items-center gap-1.5 rounded-[5px] px-2 py-0.5 text-[11px] font-semibold ${badge.badgeCls}`}
                        >
                          <span className={`size-1.5 rounded-full ${badge.dotCls}`} />
                          {badge.label}
                        </span>
                      </div>
                      <p className="mt-1 line-clamp-2 text-[13px] font-semibold leading-snug text-ink">
                        {doc.ten_van_ban}
                      </p>
                      <p className="mt-1 text-[11.5px] text-ink-muted">
                        {domainNameById.get(doc.linh_vuc) ?? doc.linh_vuc}
                        {doc.ngay_hieu_luc ? ` · Hiệu lực: ${doc.ngay_hieu_luc}` : ''}
                      </p>
                    </button>
                  );
                })}
              </div>
            )}
          </aside>
        </div>
      </section>

      {/* Main lower editorial sections */}
      <div className="mx-auto flex w-full max-w-[1440px] flex-1 flex-col justify-between gap-7 px-3.5 py-6 sm:gap-9 sm:px-6 sm:py-8 lg:px-10 xl:px-12">
        {/* 6 domains grid */}
        <section>
          <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2 border-b border-line-strong pb-2">
            <h2 className="font-serif-legal text-[20px] font-bold text-ink sm:text-[22px]">
              Danh mục {domains.length || 6} lĩnh vực pháp luật
            </h2>
            <span className="tabular-nums text-[11.5px] font-semibold uppercase tracking-[0.06em] text-ink-muted">
              {documents.length} văn bản
              {chunkCount > 0 ? ` · ${chunkCount.toLocaleString('vi-VN')} điều khoản` : ''}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-2.5 sm:gap-3.5 md:grid-cols-3 xl:grid-cols-6">
            {domains.map((dom, idx) => (
              <button
                key={dom.domain_id}
                type="button"
                onClick={() =>
                  onNavigate('search', { domain: dom.domain_id, query: '', autoRun: false })
                }
                className="flex flex-col rounded-[8px] border border-line bg-surface p-3 text-left transition hover:border-navy sm:p-3.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-serif-legal text-[13px] font-bold text-brass">
                    {String(idx + 1).padStart(2, '0')}
                  </span>
                  <span className="tabular-nums text-[11px] text-ink-muted">
                    {dom.document_count} VB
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

        {/* 3 workflow entry columns */}
        <section className="grid grid-cols-1 gap-6 md:grid-cols-3 lg:gap-8">
          <div className="flex flex-col justify-between gap-3 border-t-2 border-navy pt-3.5">
            <div>
              <h3 className="font-serif-legal text-[18px] font-bold text-ink">
                Tra cứu văn bản và điều khoản
              </h3>
              <p className="mt-1.5 text-[13px] leading-relaxed text-ink-2">
                Tìm chính xác theo số hiệu hoặc nội dung cần quan tâm; lọc nhanh theo lĩnh vực, loại
                văn bản và tình trạng hiệu lực.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('search')}
              className="inline-flex items-center gap-1.5 self-start text-[12.5px] font-semibold text-navy hover:text-brass"
            >
              Mở mục Tra cứu <ArrowRight className="size-3.5" />
            </button>
          </div>

          <div className="flex flex-col justify-between gap-3 border-t-2 border-navy pt-3.5">
            <div>
              <h3 className="font-serif-legal text-[18px] font-bold text-ink">
                Phân tích tình huống pháp lý
              </h3>
              <p className="mt-1.5 text-[13px] leading-relaxed text-ink-2">
                Tách nhiều hành vi trong một sự việc thực tế thành từng vấn đề độc lập và đối chiếu
                điều khoản tương ứng kèm danh mục viện dẫn.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('scenario')}
              className="inline-flex items-center gap-1.5 self-start text-[12.5px] font-semibold text-navy hover:text-brass"
            >
              Lập phiếu phân tích <ArrowRight className="size-3.5" />
            </button>
          </div>

          <div className="flex flex-col justify-between gap-3 border-t-2 border-navy pt-3.5">
            <div>
              <h3 className="font-serif-legal text-[18px] font-bold text-ink">
                Hỏi đáp kèm nguyên văn điều khoản
              </h3>
              <p className="mt-1.5 text-[13px] leading-relaxed text-ink-2">
                Hỗ trợ trích dẫn bấm xem trực tiếp nguyên văn [1], [2], tra cứu mở rộng cổng thông
                tin khi kho nội bộ thiếu căn cứ và chống ảo giác.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('chat')}
              className="inline-flex items-center gap-1.5 self-start text-[12.5px] font-semibold text-navy hover:text-brass"
            >
              Mở Hỏi đáp <ArrowRight className="size-3.5" />
            </button>
          </div>
        </section>
      </div>
    </div>
  );
}
