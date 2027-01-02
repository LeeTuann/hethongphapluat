import { useState } from 'react';
import { ArrowRight, ExternalLink, Search, SlidersHorizontal } from 'lucide-react';
import { getStatusBadge } from '../constants/legalCatalog';
import { DocumentInfo, LegalDomainInfo } from '../types';
import { PageHeader } from './PageHeader';

interface LibraryViewProps {
  documents: DocumentInfo[];
  domains: LegalDomainInfo[];
  onGoToAdmin: () => void;
}

type EffectiveFilter = 'all' | 'con_hieu_luc' | 'het_hieu_luc';

export function LibraryView({ documents, domains, onGoToAdmin }: LibraryViewProps) {
  const [search, setSearch] = useState('');
  const [selectedDomain, setSelectedDomain] = useState('all');
  const [effectFilter, setEffectFilter] = useState<EffectiveFilter>('all');
  const [docType, setDocType] = useState('all');
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);

  const domainNameById = new Map(domains.map((d) => [d.domain_id, d.name]));
  const docTypes = Array.from(new Set(documents.map((d) => d.loai_van_ban))).sort();

  const filtered = documents.filter((doc) => {
    if (selectedDomain !== 'all' && doc.linh_vuc !== selectedDomain) return false;
    if (effectFilter === 'con_hieu_luc' && doc.trang_thai === 'het_hieu_luc') return false;
    if (effectFilter === 'het_hieu_luc' && doc.trang_thai !== 'het_hieu_luc') return false;
    if (docType !== 'all' && doc.loai_van_ban !== docType) return false;
    const q = search.trim().toLowerCase();
    if (q) {
      const hay = `${doc.so_hieu} ${doc.ten_van_ban} ${doc.loai_van_ban}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  function resetFilters() {
    setSearch('');
    setSelectedDomain('all');
    setEffectFilter('all');
    setDocType('all');
  }

  return (
    <div className="flex flex-1 flex-col">
      <PageHeader
        eyebrow="MỤC 06 · THƯ VIỆN PHÁP LUẬT"
        title="Kho văn bản pháp luật"
        description={`Toàn bộ ${documents.length} văn bản thuộc ${domains.length || 6} lĩnh vực đang lưu trữ trong hệ thống, kèm trạng thái hiệu lực và liên kết nguồn Công báo Chính phủ.`}
        action={
          <button
            type="button"
            onClick={onGoToAdmin}
            className="inline-flex items-center gap-2 rounded-[4px] border border-white/30 bg-white/10 px-4 py-2 text-xs font-semibold text-white transition hover:border-gold hover:bg-white/15 hover:text-gold"
          >
            Quản trị tài liệu <ArrowRight className="size-3.5" />
          </button>
        }
      />

      <div className="mx-auto w-full max-w-[1440px] flex-1 px-3.5 py-5 sm:px-6 sm:py-6 lg:px-10 xl:px-12">
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-[270px_1fr] lg:gap-7">
          {/* Mobile filter toggle */}
          <button
            type="button"
            onClick={() => setMobileFiltersOpen((prev) => !prev)}
            className="flex items-center justify-between rounded-[8px] border border-line-strong bg-surface px-3.5 py-2.5 text-xs font-semibold text-ink lg:hidden"
          >
            <span className="inline-flex items-center gap-2">
              <SlidersHorizontal className="size-3.5 text-navy" />
              Bộ lọc kho văn bản
            </span>
            <span className="text-navy">{mobileFiltersOpen ? 'Thu gọn' : 'Mở'}</span>
          </button>

          {/* Left sidebar filters */}
          <aside
            className={`${
              mobileFiltersOpen ? 'block' : 'hidden'
            } h-fit space-y-5 rounded-[12px] border border-line bg-surface p-5 lg:block`}
          >
            <div>
              <label className="text-[10.5px] font-bold uppercase tracking-[0.1em] text-ink-muted">
                Tìm nhanh số hiệu / tên
              </label>
              <div className="relative mt-2">
                <Search className="pointer-events-none absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-ink-muted" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Vd: 168/2024, Đất đai..."
                  className="w-full rounded-[4px] border border-line-strong bg-surface-input py-2 pl-8 pr-2.5 text-xs text-ink placeholder:text-ink-muted focus:border-navy focus:bg-surface focus:outline-none"
                />
              </div>
            </div>

            <div>
              <p className="text-[10.5px] font-bold uppercase tracking-[0.1em] text-ink-muted">
                Lĩnh vực pháp luật
              </p>
              <div className="mt-2 space-y-1 text-[12.5px]">
                <button
                  type="button"
                  onClick={() => setSelectedDomain('all')}
                  className={`flex w-full items-center justify-between rounded-[4px] px-2.5 py-1.5 text-left transition ${
                    selectedDomain === 'all'
                      ? 'bg-navy-soft font-semibold text-navy'
                      : 'text-ink-2 hover:bg-paper hover:text-navy'
                  }`}
                >
                  <span>Tất cả lĩnh vực</span>
                  <span className="tabular-nums text-[11px] text-ink-muted">
                    {documents.length}
                  </span>
                </button>
                {domains.map((dom) => {
                  const active = selectedDomain === dom.domain_id;
                  return (
                    <button
                      key={dom.domain_id}
                      type="button"
                      onClick={() => setSelectedDomain(dom.domain_id)}
                      className={`flex w-full items-center justify-between gap-2 rounded-[4px] px-2.5 py-1.5 text-left transition ${
                        active
                          ? 'bg-navy-soft font-semibold text-navy'
                          : 'text-ink-2 hover:bg-paper hover:text-navy'
                      }`}
                    >
                      <span className="truncate">{dom.name}</span>
                      <span className="tabular-nums text-[11px] text-ink-muted">
                        {dom.document_count}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <p className="text-[10.5px] font-bold uppercase tracking-[0.1em] text-ink-muted">
                Tình trạng hiệu lực
              </p>
              <div className="mt-2 space-y-2 text-[12.5px]">
                {(
                  [
                    { value: 'all', label: 'Tất cả (kể cả hết hiệu lực)' },
                    { value: 'con_hieu_luc', label: 'Đang còn hiệu lực / sửa đổi' },
                    { value: 'het_hieu_luc', label: 'Đã hết hiệu lực' },
                  ] as const
                ).map((opt) => (
                  <label key={opt.value} className="flex cursor-pointer items-center gap-2 text-ink-2">
                    <input
                      type="radio"
                      name="lib_eff"
                      checked={effectFilter === opt.value}
                      onChange={() => setEffectFilter(opt.value)}
                      className="accent-navy"
                    />
                    <span className={effectFilter === opt.value ? 'font-semibold text-ink' : ''}>
                      {opt.label}
                    </span>
                  </label>
                ))}
              </div>
            </div>

            <div>
              <p className="text-[10.5px] font-bold uppercase tracking-[0.1em] text-ink-muted">
                Loại văn bản
              </p>
              <select
                value={docType}
                onChange={(e) => setDocType(e.target.value)}
                className="mt-2 w-full rounded-[4px] border border-line-strong bg-surface px-2.5 py-2 text-xs text-ink focus:border-navy focus:outline-none"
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
              className="text-xs text-ink-muted underline underline-offset-4 hover:text-navy"
            >
              Xóa toàn bộ bộ lọc
            </button>
          </aside>

          {/* Right table / mobile cards */}
          <section className="rounded-[12px] border border-line bg-surface px-4 py-4 sm:px-6 sm:py-5">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3 text-xs text-ink-muted">
              <span>
                Đang hiển thị <strong className="tabular-nums text-ink">{filtered.length}</strong> /{' '}
                {documents.length} văn bản
                {selectedDomain !== 'all'
                  ? ` thuộc ${domainNameById.get(selectedDomain) ?? selectedDomain}`
                  : ''}
              </span>
              <button
                type="button"
                onClick={onGoToAdmin}
                className="font-semibold text-navy hover:text-brass"
              >
                Nạp thêm hoặc cập nhật hiệu lực →
              </button>
            </div>

            {filtered.length === 0 ? (
              <div className="py-12 text-center text-sm text-ink-muted">
                Không có văn bản nào khớp bộ lọc hiện tại.
              </div>
            ) : (
              <>
                {/* Mobile stacked cards */}
                <div className="divide-y divide-line sm:hidden">
                  {filtered.map((doc) => {
                    const badge = getStatusBadge(doc.trang_thai);
                    return (
                      <article key={doc.doc_id} className="space-y-1.5 py-3.5 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="tabular-nums font-bold text-navy">{doc.so_hieu}</span>
                          <span
                            className={`inline-flex shrink-0 items-center gap-1.5 rounded-[5px] px-2 py-0.5 text-[11px] font-semibold ${badge.badgeCls}`}
                          >
                            <span className={`size-1.5 rounded-full ${badge.dotCls}`} />
                            {badge.label}
                          </span>
                        </div>
                        <p className="text-[13px] font-semibold leading-snug text-ink">
                          {doc.ten_van_ban}
                        </p>
                        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-ink-muted">
                          <span>{domainNameById.get(doc.linh_vuc) ?? doc.linh_vuc}</span>
                          <span>· {doc.loai_van_ban}</span>
                          <span className="tabular-nums">
                            · {doc.structure_chunk_count.toLocaleString('vi-VN')} đoạn
                          </span>
                          {doc.source_url && (
                            <a
                              href={doc.source_url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-0.5 font-medium text-navy hover:text-brass"
                            >
                              Nguồn <ExternalLink className="size-3" />
                            </a>
                          )}
                        </div>
                      </article>
                    );
                  })}
                </div>

                {/* Desktop table */}
                <div className="hidden overflow-x-auto sm:block">
                  <table className="w-full text-left text-[12.5px]">
                    <thead>
                      <tr className="border-b border-line-strong text-[10.5px] font-bold uppercase tracking-[0.06em] text-ink-muted">
                        <th className="py-2.5 pr-4">Số hiệu</th>
                        <th className="py-2.5 pr-4">Tên văn bản</th>
                        <th className="py-2.5 pr-4">Lĩnh vực</th>
                        <th className="py-2.5 pr-4 text-right">Điều khoản</th>
                        <th className="py-2.5 text-right">Hiệu lực</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line">
                      {filtered.map((doc) => {
                        const badge = getStatusBadge(doc.trang_thai);
                        return (
                          <tr key={doc.doc_id} className="hover:bg-paper/60">
                            <td className="whitespace-nowrap py-3 pr-4 align-top tabular-nums font-bold text-navy">
                              {doc.so_hieu}
                            </td>
                            <td className="py-3 pr-4 align-top">
                              <p className="font-semibold leading-snug text-ink">
                                {doc.ten_van_ban}
                              </p>
                              <div className="mt-0.5 flex flex-wrap items-center gap-3 text-[11px] text-ink-muted">
                                <span>{doc.loai_van_ban}</span>
                                {doc.ngay_hieu_luc && <span>Hiệu lực: {doc.ngay_hieu_luc}</span>}
                                {doc.van_ban_thay_the && (
                                  <span className="text-burgundy">
                                    Thay thế bởi: {doc.van_ban_thay_the}
                                  </span>
                                )}
                                {doc.source_url && (
                                  <a
                                    href={doc.source_url}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="inline-flex items-center gap-1 font-medium text-navy hover:text-brass"
                                  >
                                    Công báo <ExternalLink className="size-3" />
                                  </a>
                                )}
                              </div>
                            </td>
                            <td className="whitespace-nowrap py-3 pr-4 align-top text-xs text-ink-2">
                              {domainNameById.get(doc.linh_vuc) ?? doc.linh_vuc}
                            </td>
                            <td className="whitespace-nowrap py-3 pr-4 text-right align-top tabular-nums text-xs text-ink-2">
                              {doc.structure_chunk_count.toLocaleString('vi-VN')}
                            </td>
                            <td className="whitespace-nowrap py-3 text-right align-top">
                              <span
                                className={`inline-flex items-center gap-1.5 rounded-[5px] px-2 py-0.5 text-[11px] font-semibold ${badge.badgeCls}`}
                              >
                                <span className={`size-1.5 rounded-full ${badge.dotCls}`} />
                                {badge.label}
                              </span>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
