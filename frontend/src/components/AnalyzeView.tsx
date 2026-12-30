import { useEffect, useRef, useState } from 'react';
import { Check, Loader2 } from 'lucide-react';
import { sendChat } from '../api';
import { ChatResponse, Citation, LegalDomainInfo } from '../types';
import { MarkdownText } from './MarkdownText';

interface AnalyzeViewProps {
  domains: LegalDomainInfo[];
  hasDocuments: boolean;
  onGoToDocuments: () => void;
}

const SAMPLE_SCENARIOS = [
  {
    label: '01. Xe máy vượt đèn đỏ, quên bằng lái, nồng độ cồn',
    domain: 'giao_thong',
    text: 'Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và đo nồng độ cồn ra 0,3 mg/lít khí thở thì bị phạt sao, có bị giữ xe không?',
  },
  {
    label: '02. Đơn phương chấm dứt HĐLĐ báo trước 3 ngày',
    domain: 'kinh_te_lao_dong',
    text: 'Công ty X đơn phương chấm dứt hợp đồng lao động không xác định thời hạn với chị B với lý do “không phù hợp văn hóa công ty” mà không có căn cứ đánh giá mức độ hoàn thành công việc theo quy chế, đồng thời chỉ báo trước cho chị B đúng 3 ngày.',
  },
  {
    label: '03. Tách thửa và chuyển nhượng quyền sử dụng đất',
    domain: 'dat_dai_moi_truong',
    text: 'Gia đình tôi muốn vừa tách sổ đỏ thành 2 thửa vừa sang tên sổ đỏ cho con trai khi đất không có tranh chấp thì cần những điều kiện nào?',
  },
];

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

export function AnalyzeView({ domains, hasDocuments, onGoToDocuments }: AnalyzeViewProps) {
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
      if (err instanceof Error && err.name === 'AbortError') {
        return;
      }
      setError(err instanceof Error ? err.message : 'Có lỗi xảy ra khi phân tích tình huống.');
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      setLoading(false);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <div className="text-[10.5px] font-bold uppercase tracking-[0.12em] text-brass">
          Mục 02 · Phân tích tình huống
        </div>
        <h1 className="mt-1 font-serif text-2xl font-bold leading-tight tracking-tight text-ink sm:text-[32px]">
          Phiếu đối chiếu căn cứ pháp lý
        </h1>
        <p className="mt-1 text-sm text-ink-2">
          Mô tả sự việc thực tế để tách các vấn đề pháp lý phát sinh và tra cứu quy định tương ứng
          đang có hiệu lực.
        </p>
      </div>

      {!hasDocuments && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-l-[3px] border-brass bg-surface-warm px-4 py-3 text-sm text-ink-2">
          <span>Kho văn bản hiện đang trống. Vui lòng nạp dữ liệu trước khi lập phiếu.</span>
          <button
            type="button"
            onClick={onGoToDocuments}
            className="rounded bg-navy-btn px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-navy-btn-hover"
          >
            Mở Kho văn bản
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[400px_1fr] lg:gap-7">
        {/* Input form */}
        <section className="flex flex-col gap-3.5 rounded-[5px] border border-line bg-surface p-4 sm:p-5">
          <h2 className="border-b border-line pb-2.5 font-serif text-[18px] font-bold text-navy">
            Nội dung sự việc
          </h2>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-ink">Lĩnh vực ưu tiên</label>
            <select
              value={domain}
              onChange={(e) => setDomain(e.target.value)}
              className="w-full rounded border border-line-strong bg-surface px-3 py-2 text-[13px] text-ink focus:border-navy focus:outline-none"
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
            <label className="mb-1.5 block text-xs font-semibold text-ink">Mô tả tình huống</label>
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
              className="w-full rounded border border-line-strong bg-surface-input p-3 text-[13.5px] leading-relaxed text-ink focus:border-navy focus:bg-surface focus:outline-none"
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
                className={`flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-[2px] ${
                  onlyEffective ? 'bg-navy-btn text-white' : 'border border-line-strong bg-surface'
                }`}
              >
                {onlyEffective && <Check className="h-2.5 w-2.5" strokeWidth={3} />}
              </span>
              <span>Chỉ đối chiếu văn bản còn hiệu lực</span>
            </button>
            <button
              type="button"
              onClick={() => setEnableCrag((prev) => !prev)}
              className="flex items-center gap-2 text-left"
            >
              <span
                className={`flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-[2px] ${
                  enableCrag ? 'bg-navy-btn text-white' : 'border border-line-strong bg-surface'
                }`}
              >
                {enableCrag && <Check className="h-2.5 w-2.5" strokeWidth={3} />}
              </span>
              <span>Mở rộng tra cứu cổng thông tin khi kho thiếu căn cứ</span>
            </button>
          </div>

          <div className="mt-1 flex gap-2">
            <button
              type="button"
              onClick={() => void handleAnalyze()}
              disabled={loading || !scenario.trim()}
              className="inline-flex flex-1 items-center justify-center gap-2 rounded bg-navy-btn px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-navy-btn-hover disabled:opacity-55"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              Lập phiếu phân tích
            </button>
            {loading && (
              <button
                type="button"
                onClick={handleCancel}
                className="shrink-0 rounded border border-line-strong bg-surface px-3.5 py-2.5 text-sm font-semibold text-ink-2 transition hover:border-burgundy hover:text-burgundy"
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
                    key={item.label}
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

        {/* Output Memo */}
        <section className="flex flex-col gap-4 rounded-[3px] border border-line border-t-[3px] border-t-navy bg-surface px-4 py-4 sm:px-7 sm:py-5">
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
              <p className="mt-2 max-w-lg font-serif text-[19px] leading-snug text-ink">
                Nhập sự việc ở cột bên trái hoặc chọn một tình huống tham khảo rồi nhấn “Lập phiếu
                phân tích”.
              </p>
              <p className="mt-2 text-sm text-ink-muted">
                Phiếu sẽ tự động tách từng vấn đề pháp lý, tổng hợp căn cứ và lập bảng danh mục văn
                bản viện dẫn.
              </p>
            </div>
          )}

          {loading && (
            <div className="flex flex-1 items-center justify-center gap-2 py-16 text-sm text-ink-muted">
              <Loader2 className="h-4 w-4 animate-spin" /> Đang tách vấn đề và đối chiếu kho văn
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
                    <span className="h-1.5 w-1.5 rounded-full bg-burgundy" />
                    Chưa đủ căn cứ trong kho
                  </span>
                ) : result.used_crag ? (
                  <span className="inline-flex items-center gap-1.5 text-brass">
                    <span className="h-1.5 w-1.5 rounded-full bg-brass" />
                    Nguồn tra cứu mở rộng
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1.5 text-moss">
                    <span className="h-1.5 w-1.5 rounded-full bg-moss" />
                    Đã đối chiếu {result.citations.length} căn cứ
                  </span>
                )}
              </div>

              {result.sub_queries.length > 1 && (
                <div>
                  <h3 className="mb-2 font-serif text-[15.5px] font-bold text-navy">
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
                <h3 className="mb-2 font-serif text-[15.5px] font-bold text-navy">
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
                <div>
                  <h3 className="mb-2 font-serif text-[15.5px] font-bold text-navy">
                    {result.sub_queries.length > 1 ? 'III.' : 'II.'} Danh mục văn bản viện dẫn
                  </h3>
                  {/* Mobile stacked cards */}
                  <div className="divide-y divide-line border-y border-t-[1.5px] border-b-line-strong border-t-navy sm:hidden">
                    {result.citations.map((c) => {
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
                            <StatusLabel status={c.trang_thai} />
                          </div>
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-ink-2">
                              {c.dieu || 'Điều khoản'}
                              {c.khoan ? ` (${c.khoan})` : ''}
                            </span>
                            <button
                              type="button"
                              onClick={() => setSelectedCitation(active ? null : c)}
                              className="shrink-0 font-semibold text-navy hover:text-brass"
                            >
                              {active ? 'Ẩn nguyên văn' : 'Xem nguyên văn'}
                            </button>
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  {/* Desktop/tablet table */}
                  <div className="hidden overflow-x-auto sm:block">
                    <table className="w-full border-collapse border-b border-t-[1.5px] border-b-line-strong border-t-navy text-[12.5px]">
                      <thead>
                        <tr className="border-b border-line-strong text-left text-[11px] font-bold uppercase tracking-[0.06em] text-ink-muted">
                          <th className="py-2 pr-3">STT</th>
                          <th className="py-2 pr-3">Số hiệu</th>
                          <th className="py-2 pr-3">Vị trí điều khoản</th>
                          <th className="py-2 pr-3">Hiệu lực</th>
                          <th className="py-2 text-right">Đối chiếu</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-line">
                        {result.citations.map((c) => (
                          <tr key={c.chunk_id} className="hover:bg-paper/60">
                            <td className="py-2 pr-3 font-mono text-ink-2">[{c.index}]</td>
                            <td className="py-2 pr-3 tabular-nums font-bold text-navy">
                              {c.so_hieu}
                            </td>
                            <td className="py-2 pr-3 text-ink-2">
                              {c.dieu || 'Điều khoản'}
                              {c.khoan ? ` (${c.khoan})` : ''}
                            </td>
                            <td className="py-2 pr-3">
                              <StatusLabel status={c.trang_thai} />
                            </td>
                            <td className="py-2 text-right">
                              <button
                                type="button"
                                onClick={() =>
                                  setSelectedCitation(
                                    selectedCitation?.chunk_id === c.chunk_id ? null : c
                                  )
                                }
                                className="font-semibold text-navy hover:text-brass"
                              >
                                {selectedCitation?.chunk_id === c.chunk_id
                                  ? 'Ẩn nguyên văn'
                                  : 'Xem nguyên văn'}
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  {selectedCitation && (
                    <div className="mt-3 rounded-[3px] border border-line border-l-[3px] border-l-navy bg-paper/70 p-4">
                      <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                        <strong className="text-navy">
                          [{selectedCitation.index}] {selectedCitation.so_hieu} ·{' '}
                          {selectedCitation.dieu}
                          {selectedCitation.khoan ? ` - ${selectedCitation.khoan}` : ''}
                        </strong>
                        <StatusLabel status={selectedCitation.trang_thai} />
                      </div>
                      <div className="max-h-64 overflow-y-auto whitespace-pre-wrap font-serif text-[14px] leading-[1.68] text-ink">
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

      <div className="border-l-[3px] border-brass bg-surface-warm px-4 py-2.5 text-xs text-ink-2">
        Lưu ý: Hệ thống chỉ đối chiếu dựa trên các văn bản đã nạp trong kho nội bộ. Người tra cứu
        nên đọc nguyên văn điều khoản và các tình tiết cụ thể trước khi áp dụng.
      </div>
    </div>
  );
}
