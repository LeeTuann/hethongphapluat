import { useEffect, useRef, useState } from 'react';
import { ArrowRight, Check, Loader2 } from 'lucide-react';
import { sendChat } from '../api';
import { getStatusBadge } from '../constants/legalCatalog';
import { ChatResponse, Citation, LegalDomainInfo } from '../types';
import { MarkdownText } from './MarkdownText';
import { PageHeader } from './PageHeader';

interface ScenarioViewProps {
  domains: LegalDomainInfo[];
  hasDocuments: boolean;
  onGoToDocuments: () => void;
  onViewCitationInChat: (
    query: string,
    domain: string,
    citations: Citation[],
    answer: string
  ) => void;
}

const SAMPLE_SCENARIOS = [
  {
    code: '01',
    label: '01. Xe máy vượt đèn đỏ, quên bằng lái, nồng độ cồn',
    domain: 'giao_thong',
    text: 'Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và có nồng độ cồn thì bị phạt sao, có bị giữ xe không?',
  },
  {
    code: '02',
    label: '02. Đơn phương chấm dứt HĐLĐ báo trước 3 ngày',
    domain: 'kinh_te_lao_dong',
    text: 'Công ty X đơn phương chấm dứt hợp đồng lao động không xác định thời hạn với chị B với lý do “không phù hợp văn hóa công ty” mà không có căn cứ đánh giá mức độ hoàn thành công việc theo quy chế, đồng thời chỉ báo trước cho chị B đúng 3 ngày.',
  },
  {
    code: '03',
    label: '03. Tách thửa và chuyển nhượng quyền sử dụng đất',
    domain: 'dat_dai_moi_truong',
    text: 'Gia đình tôi muốn vừa tách sổ đỏ thành 2 thửa vừa sang tên sổ đỏ cho con trai khi đất không có tranh chấp thì cần những điều kiện nào?',
  },
];

export function ScenarioView({
  domains,
  hasDocuments,
  onGoToDocuments,
  onViewCitationInChat,
}: ScenarioViewProps) {
  const [domain, setDomain] = useState('');
  const [scenario, setScenario] = useState(SAMPLE_SCENARIOS[0].text);
  const [onlyEffective, setOnlyEffective] = useState(true);
  const [enableCrag, setEnableCrag] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<ChatResponse | null>(null);
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  function handleCancel() {
    abortRef.current?.abort();
    abortRef.current = null;
  }

  async function handleAnalyze(textOverride?: string, domainOverride?: string) {
    const q = (textOverride ?? scenario).trim();
    const lv = domainOverride !== undefined ? domainOverride : domain;
    if (!q || loading) return;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    setError('');
    try {
      const data = await sendChat(
        {
          query: q,
          mode: 'hybrid',
          linh_vuc: lv,
          only_effective: onlyEffective,
          enable_crag: enableCrag,
          top_k: 6,
        },
        controller.signal
      );
      setResult(data);
      setSelectedCitation(null);
    } catch (err) {
      if (err instanceof Error && err.name === 'AbortError') return;
      setError(err instanceof Error ? err.message : 'Có lỗi xảy ra khi phân tích tình huống.');
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-1 flex-col">
      <PageHeader
        eyebrow="MỤC 02 · PHÂN TÍCH TÌNH HUỐNG"
        title="Phiếu đối chiếu căn cứ pháp lý"
        description="Mô tả sự việc thực tế để tách các vấn đề pháp lý phát sinh và tra cứu quy định tương ứng đang có hiệu lực."
      />

      <div className="mx-auto w-full max-w-[1440px] flex-1 px-3.5 py-5 sm:px-6 sm:py-6 lg:px-10 xl:px-12">
        {!hasDocuments && (
          <div className="mb-5 flex flex-wrap items-center justify-between gap-3 border-l-[3px] border-brass bg-surface-warm px-4 py-3 text-sm text-ink-2">
            <span>Kho văn bản hiện đang trống. Vui lòng nạp dữ liệu trước khi lập phiếu.</span>
            <button
              type="button"
              onClick={onGoToDocuments}
              className="rounded-[4px] bg-navy-btn px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-navy-btn-hover"
            >
              Mở Quản trị tài liệu
            </button>
          </div>
        )}

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-[410px_1fr] lg:gap-7">
          {/* Left input card */}
          <section className="flex h-fit flex-col gap-3.5 rounded-[12px] border border-line bg-surface p-4 sm:p-6">
            <h2 className="border-b border-line pb-2.5 font-serif-legal text-[17px] font-bold text-navy">
              Nội dung sự việc
            </h2>

            <div>
              <label className="mb-1.5 block text-xs font-semibold text-ink">
                Lĩnh vực ưu tiên
              </label>
              <select
                value={domain}
                onChange={(e) => setDomain(e.target.value)}
                className="w-full rounded-[4px] border border-line-strong bg-surface px-3 py-2 text-[13px] text-ink focus:border-navy focus:outline-none"
              >
                <option value="">Tất cả {domains.length || 6} lĩnh vực (tự xác định)</option>
                {domains.map((d) => (
                  <option key={d.domain_id} value={d.domain_id}>
                    {d.name} ({d.document_count} VB)
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-semibold text-ink">
                Mô tả tình huống
              </label>
              <textarea
                rows={6}
                value={scenario}
                onChange={(e) => setScenario(e.target.value)}
                onKeyDown={(e) => {
                  if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                    e.preventDefault();
                    void handleAnalyze();
                  }
                }}
                placeholder="Mô tả chi tiết hành vi, thời điểm, loại hợp đồng hoặc phương tiện liên quan..."
                className="w-full rounded-[4px] border border-line-strong bg-surface-input p-3 text-[13.5px] leading-relaxed text-ink focus:border-navy focus:bg-surface focus:outline-none"
              />
              <p className="mt-1 text-[11.5px] text-ink-muted">
                Vui lòng không nhập họ tên thật, số CCCD hoặc thông tin định danh cá nhân.
              </p>
            </div>

            <div className="space-y-2 pt-0.5 text-[12.8px] text-ink-2">
              <button
                type="button"
                onClick={() => setOnlyEffective((prev) => !prev)}
                className="flex items-center gap-2 text-left"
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
                <span>Chỉ đối chiếu văn bản còn hiệu lực</span>
              </button>
              <button
                type="button"
                onClick={() => setEnableCrag((prev) => !prev)}
                className="flex items-center gap-2 text-left"
              >
                <span
                  className={`flex size-3.5 shrink-0 items-center justify-center rounded-[2px] ${
                    enableCrag ? 'bg-navy-btn text-white' : 'border border-line-strong bg-surface'
                  }`}
                >
                  {enableCrag && <Check className="size-2.5" strokeWidth={3} />}
                </span>
                <span>Mở rộng tra cứu cổng thông tin khi kho thiếu căn cứ</span>
              </button>
            </div>

            <div className="mt-1 flex gap-2">
              <button
                type="button"
                onClick={() => void handleAnalyze()}
                disabled={loading || !scenario.trim()}
                className="inline-flex flex-1 items-center justify-center gap-2 rounded-[4px] bg-navy-btn px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-navy-btn-hover disabled:opacity-55"
              >
                {loading && <Loader2 className="size-4 animate-spin" />}
                Lập phiếu phân tích
              </button>
              {loading && (
                <button
                  type="button"
                  onClick={handleCancel}
                  className="shrink-0 rounded-[4px] border border-line-strong bg-surface px-3.5 py-2.5 text-sm font-semibold text-ink-2 transition hover:border-burgundy hover:text-burgundy"
                >
                  Hủy
                </button>
              )}
            </div>

            <div className="border-t border-line pt-3">
              <div className="mb-1.5 text-[10.5px] font-bold uppercase tracking-[0.09em] text-ink-muted">
                Tình huống tham khảo:
              </div>
              <div className="space-y-1.5">
                {SAMPLE_SCENARIOS.map((item) => {
                  const active = scenario === item.text;
                  return (
                    <button
                      key={item.code}
                      type="button"
                      onClick={() => {
                        setScenario(item.text);
                        setDomain(item.domain);
                        void handleAnalyze(item.text, item.domain);
                      }}
                      className={`block w-full text-left text-[12.5px] transition ${
                        active
                          ? 'font-bold text-navy underline underline-offset-4'
                          : 'text-navy hover:text-brass'
                      }`}
                    >
                      {item.label}
                    </button>
                  );
                })}
              </div>
            </div>
          </section>

          {/* Right memo card */}
          <section className="flex flex-col gap-4 rounded-[12px] border border-line border-t-[3px] border-t-navy bg-surface px-4 py-4 sm:px-7 sm:py-6">
            {error && (
              <div className="border-l-[3px] border-burgundy bg-paper px-4 py-3 text-sm text-burgundy">
                {error}
              </div>
            )}

            {!result && !loading && (
              <div className="flex flex-1 flex-col items-start justify-center py-12 text-ink-2">
                <div className="text-[11px] font-bold uppercase tracking-[0.1em] text-ink-muted">
                  Chờ lập phiếu đối chiếu
                </div>
                <p className="mt-2 max-w-lg font-serif-legal text-[19px] leading-snug text-ink">
                  Nhập sự việc ở cột bên trái hoặc chọn một tình huống tham khảo rồi nhấn “Lập phiếu
                  phân tích”.
                </p>
                <p className="mt-2 text-sm text-ink-muted">
                  Phiếu sẽ tự động tách từng vấn đề pháp lý, tổng hợp căn cứ và lập bảng danh mục
                  văn bản viện dẫn.
                </p>
              </div>
            )}

            {loading && (
              <div className="flex flex-1 items-center justify-center gap-2 py-16 text-sm text-ink-muted">
                <Loader2 className="size-4 animate-spin" /> Đang tách vấn đề và đối chiếu kho văn
                bản...
              </div>
            )}

            {result && !loading && (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-2.5 text-[11px] font-bold uppercase tracking-[0.09em] text-ink-muted">
                  <span>
                    Kết quả đối chiếu ·{' '}
                    {String(result.sub_queries.length || 1).padStart(2, '0')} vấn đề pháp lý
                  </span>
                  {result.refused ? (
                    <span className="inline-flex items-center gap-1.5 text-burgundy">
                      <span className="size-1.5 rounded-full bg-burgundy" />
                      Chưa đủ căn cứ trong kho
                    </span>
                  ) : result.used_crag ? (
                    <span className="inline-flex items-center gap-1.5 text-brass">
                      <span className="size-1.5 rounded-full bg-brass" />
                      Nguồn tra cứu mở rộng
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 text-moss">
                      <span className="size-1.5 rounded-full bg-moss" />
                      Đã đối chiếu {result.citations.length} căn cứ
                    </span>
                  )}
                </div>

                {result.sub_queries.length > 1 && (
                  <div>
                    <h3 className="mb-2 font-serif-legal text-[15px] font-bold text-navy">
                      I. Các vấn đề được tách ra từ tình huống
                    </h3>
                    <ul className="space-y-1 border-l-2 border-line-strong pl-3.5 text-[13px] text-ink-2">
                      {result.sub_queries.map((sq, idx) => (
                        <li key={idx}>{sq}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <div>
                  <h3 className="mb-2 font-serif-legal text-[15px] font-bold text-navy">
                    {result.sub_queries.length > 1 ? 'II.' : 'I.'} Quy định và nội dung đối chiếu
                  </h3>
                  <MarkdownText
                    text={result.answer}
                    onCitationClick={(idx) => {
                      const found = result.citations.find((c) => c.index === idx);
                      if (found) setSelectedCitation(found);
                    }}
                  />
                </div>

                {result.citations.length > 0 && (
                  <div className="space-y-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="font-serif-legal text-[15px] font-bold text-navy">
                        {result.sub_queries.length > 1 ? 'III.' : 'II.'} Danh mục văn bản viện dẫn
                      </h3>
                      <button
                        type="button"
                        onClick={() =>
                          onViewCitationInChat(scenario, domain, result.citations, result.answer)
                        }
                        className="inline-flex items-center gap-1 text-xs font-semibold text-brass hover:underline"
                      >
                        Mở tiếp trong Hỏi đáp <ArrowRight className="size-3.5" />
                      </button>
                    </div>

                    {/* Mobile stacked cards */}
                    <div className="divide-y divide-line border-y border-t-2 border-b-line-strong border-t-navy sm:hidden">
                      {result.citations.map((c) => {
                        const badge = getStatusBadge(c.trang_thai);
                        const active = selectedCitation?.chunk_id === c.chunk_id;
                        return (
                          <div key={c.chunk_id} className="space-y-1.5 py-3 text-[12.5px]">
                            <div className="flex items-center justify-between gap-2">
                              <span className="min-w-0 truncate tabular-nums font-bold text-navy">
                                <span className="mr-1.5 font-mono font-normal text-ink-2">
                                  [{c.index}]
                                </span>
                                {c.so_hieu}
                              </span>
                              <span
                                className={`inline-flex shrink-0 items-center gap-1 rounded-[5px] px-2 py-0.5 text-[11px] font-semibold ${badge.badgeCls}`}
                              >
                                <span className={`size-1.5 rounded-full ${badge.dotCls}`} />
                                {badge.label}
                              </span>
                            </div>
                            <div className="flex items-center justify-between gap-2">
                              <span className="text-ink-2">
                                {c.dieu || 'Điều khoản'}
                                {c.khoan ? ` (${c.khoan})` : ''}
                              </span>
                              <button
                                type="button"
                                onClick={() => setSelectedCitation(active ? null : c)}
                                className="shrink-0 font-semibold text-brass hover:underline"
                              >
                                {active ? 'Ẩn nguyên văn' : 'Xem nguyên văn'}
                              </button>
                            </div>
                          </div>
                        );
                      })}
                    </div>

                    {/* Desktop table */}
                    <div className="hidden overflow-x-auto sm:block">
                      <table className="w-full border-collapse border-b border-t-2 border-b-line-strong border-t-navy text-[12.5px]">
                        <thead>
                          <tr className="border-b border-line-strong text-left text-[10.5px] font-bold uppercase tracking-[0.06em] text-ink-muted">
                            <th className="py-2 pr-3">STT</th>
                            <th className="py-2 pr-3">Số hiệu</th>
                            <th className="py-2 pr-3">Vị trí điều khoản</th>
                            <th className="py-2 pr-3">Hiệu lực</th>
                            <th className="py-2 text-right">Đối chiếu</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-line">
                          {result.citations.map((c) => {
                            const badge = getStatusBadge(c.trang_thai);
                            const active = selectedCitation?.chunk_id === c.chunk_id;
                            return (
                              <tr key={c.chunk_id} className="hover:bg-paper/60">
                                <td className="py-2.5 pr-3 font-mono text-ink-2">[{c.index}]</td>
                                <td className="py-2.5 pr-3 tabular-nums font-bold text-navy">
                                  {c.so_hieu}
                                </td>
                                <td className="py-2.5 pr-3 text-ink-2">
                                  {c.dieu || 'Điều khoản'}
                                  {c.khoan ? ` (${c.khoan})` : ''}
                                </td>
                                <td className="py-2.5 pr-3">
                                  <span
                                    className={`inline-flex items-center gap-1.5 rounded-[5px] px-2 py-0.5 text-[11px] font-semibold ${badge.badgeCls}`}
                                  >
                                    <span className={`size-1.5 rounded-full ${badge.dotCls}`} />
                                    {badge.label}
                                  </span>
                                </td>
                                <td className="py-2.5 text-right">
                                  <button
                                    type="button"
                                    onClick={() => setSelectedCitation(active ? null : c)}
                                    className="font-semibold text-brass hover:underline"
                                  >
                                    {active ? 'Ẩn nguyên văn' : 'Xem nguyên văn'}
                                  </button>
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>

                    {selectedCitation && (
                      <div className="rounded-[6px] border border-line border-l-[3px] border-l-navy bg-surface-tint/60 p-4">
                        <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                          <strong className="text-navy">
                            [{selectedCitation.index}] {selectedCitation.so_hieu} ·{' '}
                            {selectedCitation.dieu}
                            {selectedCitation.khoan ? ` - ${selectedCitation.khoan}` : ''}
                          </strong>
                          <span
                            className={`inline-flex items-center gap-1.5 rounded-[5px] px-2 py-0.5 text-[11px] font-semibold ${getStatusBadge(selectedCitation.trang_thai).badgeCls}`}
                          >
                            {getStatusBadge(selectedCitation.trang_thai).label}
                          </span>
                        </div>
                        <div className="max-h-64 overflow-y-auto whitespace-pre-wrap font-serif-legal text-[14px] leading-[1.7] text-ink">
                          {selectedCitation.excerpt}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </>
            )}
          </section>
        </div>

        {/* Bottom disclaimer strip */}
        <div className="mt-5 flex items-stretch overflow-hidden rounded-[4px] bg-surface-warm">
          <div className="w-[3px] shrink-0 bg-brass" />
          <p className="px-4 py-2.5 text-[11.5px] leading-relaxed text-ink-2">
            Lưu ý: Hệ thống chỉ đối chiếu dựa trên các văn bản đã nạp trong kho nội bộ (và nguồn
            cổng thông tin trực tuyến khi bật chế độ mở rộng). Người tra cứu nên đọc nguyên văn điều
            khoản và các tình tiết cụ thể trước khi áp dụng.
          </p>
        </div>
      </div>
    </div>
  );
}
