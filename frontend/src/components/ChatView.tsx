import { useEffect, useRef, useState } from 'react';
import { Check, ExternalLink, Loader2 } from 'lucide-react';
import { sendChat } from '../api';
import { ChatResponse, Citation, LegalDomainInfo } from '../types';
import { MarkdownText } from './MarkdownText';
import { PageHeader } from './PageHeader';

const SAMPLE_PROMPTS = [
  {
    label: 'Giao thông (trực tiếp)',
    domain: 'giao_thong',
    text: 'Theo Điều 7, hành vi vượt đèn đỏ khi đi xe mô tô bị phạt bao nhiêu tiền?',
  },
  {
    label: 'Giao thông (3 hành vi)',
    domain: 'giao_thong',
    text: 'Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và đo nồng độ cồn ra 0,3 mg/lít khí thở thì bị phạt sao, có bị giữ xe không?',
  },
  {
    label: 'Giao thông (5 hành vi)',
    domain: 'giao_thong',
    text: 'Tôi đi xe máy không đội mũ bảo hiểm, vượt đèn đỏ, đi ngược chiều, quên mang bằng lái và uống rượu lái xe nồng độ cồn 0,3 mg/lít khí thở, sau đó có bị giữ xe không?',
  },
  {
    label: 'Đất đai (sang tên sổ đỏ)',
    domain: 'dat_dai_moi_truong',
    text: 'Gia đình tôi muốn vừa tách sổ đỏ thành 2 thửa vừa sang tên sổ đỏ cho con trai khi đất không có tranh chấp thì cần những điều kiện nào?',
  },
  {
    label: 'Dân sự (ly hôn và tài sản)',
    domain: 'dan_su',
    text: 'Thủ tục ly hôn đơn phương và chia tài sản chung vợ chồng theo Luật Hôn nhân và Gia đình quy định thế nào?',
  },
  {
    label: 'Dân sự (mất cọc vay tiền)',
    domain: 'dan_su',
    text: 'Đã đặt cọc mua nhà nhưng chủ nhà đổi ý không bán nữa thì có phải đền gấp đôi không? Cho vay lãi suất 36%/năm có vi phạm không?',
  },
  {
    label: 'Hình sự (lừa đảo)',
    domain: 'hinh_su',
    text: 'Một người dùng thủ đoạn gian dối chiếm đoạt 15 triệu đồng, sau đó còn đánh người gây thương tích 15% thì phạm những tội nào?',
  },
  {
    label: 'Hành chính (thời hiệu xử phạt)',
    domain: 'hanh_chinh',
    text: 'Vụ vi phạm hành chính đã quá 1 năm chưa bị xử phạt, nay cơ quan lại ra quyết định xử phạt thì người dân có thể kiện quyết định hành chính trong bao lâu?',
  },
  {
    label: 'Lao động (báo trước 3 ngày)',
    domain: 'kinh_te_lao_dong',
    text: 'Công ty X đơn phương chấm dứt hợp đồng lao động không xác định thời hạn với chị B với lý do “không phù hợp văn hóa công ty” mà không có căn cứ đánh giá mức độ hoàn thành công việc theo quy chế, đồng thời chỉ báo trước cho chị B đúng 3 ngày.',
  },
  {
    label: 'Hành chính (quá hạn visa)',
    domain: 'hanh_chinh',
    text: 'Người nước ngoài cư trú quá thời hạn thị thực (visa) tạm trú tại Việt Nam có bị xử phạt và trục xuất không?',
  },
  {
    label: 'Ngoài phạm vi kho dữ liệu',
    domain: '',
    text: 'Điều 999 về thuế du hành vũ trụ và quy định tốc độ cao tốc Autobahn tại Đức là bao nhiêu?',
  },
];

interface ChatIntent {
  query?: string;
  domain?: string;
  citations?: Citation[];
  answer?: string;
  autoRun?: boolean;
  seq: number;
}

interface ChatViewProps {
  domains: LegalDomainInfo[];
  hasDocuments: boolean;
  intent?: ChatIntent;
  onGoToDocuments: () => void;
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

export function ChatView({ domains, hasDocuments, intent, onGoToDocuments }: ChatViewProps) {
  const [query, setQuery] = useState('');
  const [submittedQuery, setSubmittedQuery] = useState('');
  const [selectedDomain, setSelectedDomain] = useState('');
  const [onlyEffective, setOnlyEffective] = useState(true);
  const [enableCrag, setEnableCrag] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [response, setResponse] = useState<ChatResponse | null>(null);
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);
  const handledSeqRef = useRef<number>(0);
  const abortRef = useRef<AbortController | null>(null);
  const sourcePanelRef = useRef<HTMLElement | null>(null);

  const domainNameById = new Map(domains.map((d) => [d.domain_id, d.name]));

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  function handleCancel() {
    abortRef.current?.abort();
    abortRef.current = null;
  }

  async function handleSubmit(textOverride?: string, domainOverride?: string) {
    const q = (textOverride ?? query).trim();
    const lv = domainOverride !== undefined ? domainOverride : selectedDomain;
    if (!q || loading) return;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    setError('');
    setSubmittedQuery(q);
    try {
      const data = await sendChat(
        {
          query: q,
          mode: 'hybrid',
          linh_vuc: lv,
          only_effective: onlyEffective,
          enable_crag: enableCrag,
          top_k: 5,
        },
        controller.signal
      );
      setResponse(data);
      setSelectedCitation(data.citations[0] ?? null);
    } catch (err) {
      if (err instanceof Error && err.name === 'AbortError') {
        return;
      }
      setError(err instanceof Error ? err.message : 'Có lỗi xảy ra khi truy vấn.');
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      setLoading(false);
    }
  }

  useEffect(() => {
    if (intent && intent.seq > 0 && intent.seq !== handledSeqRef.current) {
      handledSeqRef.current = intent.seq;
      if (intent.domain !== undefined) setSelectedDomain(intent.domain);
      if (intent.query) {
        setQuery(intent.query);
        if (intent.answer) {
          setSubmittedQuery(intent.query);
          setResponse({
            answer: intent.answer,
            mode: 'hybrid',
            refused: false,
            used_crag: false,
            is_scenario: true,
            sub_queries: [],
            citations: intent.citations ?? [],
            retrieved_chunks: [],
            latency_ms: 0,
            llm_provider: 'hybrid',
            disclaimer:
              'Lưu ý: Thông tin chỉ mang tính chất hỗ trợ tra cứu và đối chiếu căn cứ pháp lý sơ bộ, không thay thế tư vấn pháp lý chính thức của luật sư hoặc cơ quan có thẩm quyền.',
          });
          setSelectedCitation(intent.citations?.[0] ?? null);
        } else if (intent.autoRun) {
          void handleSubmit(intent.query, intent.domain ?? '');
        }
      }
    }
  }, [intent]);

  return (
    <div className="flex flex-1 flex-col">
      <PageHeader
        eyebrow="MỤC 03 · HỎI ĐÁP PHÁP LUẬT"
        title="Giải đáp kèm nguyên văn điều khoản"
        description="Bấm vào ký hiệu trích dẫn [1], [2] trong phần trả lời để mở đúng đoạn nguyên văn đối chiếu trực tiếp."
      />

      <div className="mx-auto w-full max-w-[1440px] flex-1 space-y-5 px-3.5 py-5 sm:px-6 sm:py-6 lg:px-10 xl:px-12">

      {!hasDocuments && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-l-[3px] border-brass bg-surface-warm px-4 py-3 text-sm text-ink-2">
          <span>Kho văn bản hiện đang trống. Hãy nạp dữ liệu trước khi bắt đầu tra cứu.</span>
          <button
            type="button"
            onClick={onGoToDocuments}
            className="rounded bg-navy-btn px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-navy-btn-hover"
          >
            Mở Kho văn bản
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Cột trái: Tài liệu Hỏi và Đáp */}
        <section className="flex flex-col overflow-hidden rounded-[5px] border border-line bg-surface lg:col-span-7">
          <div className="flex-1 space-y-5 p-4 sm:p-6">
            {error && (
              <div className="border-l-[3px] border-burgundy bg-paper px-4 py-3 text-sm text-burgundy">
                {error}
              </div>
            )}

            {!response && !loading && (
              <div className="space-y-4">
                <div>
                  <div className="text-[10.5px] font-bold uppercase tracking-[0.1em] text-ink-muted">
                    Câu hỏi gợi ý
                  </div>
                  <p className="mt-1 font-serif text-[18px] font-bold text-ink">
                    Đặt câu hỏi bằng tiếng Việt hoặc chọn nhanh một tình huống dưới đây
                  </p>
                </div>

                <div className="grid grid-cols-1 gap-x-6 gap-y-2 border-t border-line pt-3 sm:grid-cols-2">
                  {SAMPLE_PROMPTS.map((item) => (
                    <button
                      key={item.label}
                      type="button"
                      onClick={() => {
                        setQuery(item.text);
                        setSelectedDomain(item.domain);
                        void handleSubmit(item.text, item.domain);
                      }}
                      className="border-b border-line py-2 text-left text-[13px] font-medium text-navy transition hover:border-navy hover:text-brass"
                    >
                      {item.label}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {loading && (
              <div className="space-y-4">
                {submittedQuery && (
                  <div className="border-l-[3px] border-line-strong py-0.5 pl-4">
                    <div className="text-[10.5px] font-bold uppercase tracking-[0.1em] text-ink-muted">
                      Câu hỏi tra cứu
                    </div>
                    <div className="mt-1 font-serif text-[17px] font-bold leading-snug text-ink">
                      {submittedQuery}
                    </div>
                  </div>
                )}
                <div className="flex items-center gap-2 border-t border-line pt-5 text-sm text-ink-muted">
                  <Loader2 className="h-4 w-4 animate-spin" /> Đang đối chiếu điều khoản trong kho
                  văn bản...
                </div>
              </div>
            )}

            {response && !loading && (
              <>
                <div className="border-l-[3px] border-line-strong py-0.5 pl-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[10.5px] font-bold uppercase tracking-[0.1em] text-ink-muted">
                    <span>Câu hỏi tra cứu</span>
                    <span className="font-medium">
                      {selectedDomain
                        ? (domainNameById.get(selectedDomain) ?? selectedDomain)
                        : 'Tất cả 6 lĩnh vực'}
                    </span>
                  </div>
                  <div className="mt-1 font-serif text-[18px] font-bold leading-snug text-ink">
                    {submittedQuery || query}
                  </div>
                </div>

                <div className="space-y-3 border-t border-line pt-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[10.5px] font-bold uppercase tracking-[0.1em] text-ink-muted">
                    <span>Giải đáp theo căn cứ pháp luật</span>
                    {response.refused ? (
                      <span className="inline-flex items-center gap-1.5 text-burgundy">
                        <span className="h-1.5 w-1.5 rounded-full bg-burgundy" />
                        Chưa đủ căn cứ trong kho
                      </span>
                    ) : response.used_crag ? (
                      <span className="inline-flex items-center gap-1.5 text-brass">
                        <span className="h-1.5 w-1.5 rounded-full bg-brass" />
                        Nguồn tra cứu mở rộng
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1.5 text-moss">
                        <span className="h-1.5 w-1.5 rounded-full bg-moss" />
                        Đã đối chiếu {String(response.citations.length).padStart(2, '0')} nguồn
                      </span>
                    )}
                  </div>

                  {response.is_scenario && response.sub_queries.length > 1 && (
                    <div className="border-l-2 border-line-strong bg-paper/70 px-3.5 py-2.5 text-xs text-ink-2">
                      <div className="mb-1 font-semibold text-ink">
                        Các ý pháp lý đã tách để đối chiếu:
                      </div>
                      <ul className="list-inside list-disc space-y-0.5">
                        {response.sub_queries.map((sq, idx) => (
                          <li key={idx}>{sq}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <MarkdownText
                    text={response.answer}
                    onCitationClick={(idx) => {
                      const found = response.citations.find((c) => c.index === idx);
                      if (found) {
                        setSelectedCitation(found);
                        if (window.innerWidth < 1024) {
                          sourcePanelRef.current?.scrollIntoView({
                            behavior: 'smooth',
                            block: 'nearest',
                          });
                        }
                      }
                    }}
                  />

                  <div className="border-t border-line pt-2.5 text-xs text-ink-muted">
                    {response.disclaimer}
                  </div>
                </div>
              </>
            )}
          </div>

          {/* Composer bar */}
          <div className="space-y-2.5 border-t border-line bg-surface-alt px-4 py-3 sm:px-5 sm:py-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-2">
              <div className="flex w-full flex-wrap items-center gap-x-4 gap-y-2 sm:w-auto">
                <select
                  value={selectedDomain}
                  onChange={(e) => setSelectedDomain(e.target.value)}
                  className="w-full rounded border border-line-strong bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-navy focus:outline-none sm:w-auto sm:px-2 sm:py-1"
                >
                  <option value="">Tất cả {domains.length || 6} lĩnh vực</option>
                  {domains.map((d) => (
                    <option key={d.domain_id} value={d.domain_id}>
                      {d.name} ({d.document_count} VB)
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() => setOnlyEffective((prev) => !prev)}
                  className="inline-flex items-center gap-1.5"
                >
                  <span
                    className={`flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-[2px] ${
                      onlyEffective ? 'bg-navy-btn text-white' : 'border border-line-strong bg-surface'
                    }`}
                  >
                    {onlyEffective && <Check className="h-2.5 w-2.5" strokeWidth={3} />}
                  </span>
                  <span>Chỉ văn bản còn hiệu lực</span>
                </button>
                <button
                  type="button"
                  onClick={() => setEnableCrag((prev) => !prev)}
                  className="inline-flex items-center gap-1.5"
                >
                  <span
                    className={`flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-[2px] ${
                      enableCrag ? 'bg-navy-btn text-white' : 'border border-line-strong bg-surface'
                    }`}
                  >
                    {enableCrag && <Check className="h-2.5 w-2.5" strokeWidth={3} />}
                  </span>
                  <span>Mở rộng tra cứu cổng thông tin</span>
                </button>
              </div>
              <span className="hidden text-[11px] text-ink-muted sm:inline">Ctrl + Enter để gửi</span>
            </div>

            <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:gap-2.5">
              <textarea
                rows={2}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => {
                  if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                    e.preventDefault();
                    void handleSubmit();
                  }
                }}
                placeholder="Đặt câu hỏi tiếp theo hoặc mô tả tình huống mới..."
                className="w-full rounded border border-line-strong bg-surface px-3 py-2 text-[13.5px] leading-snug text-ink placeholder:text-ink-muted focus:border-navy focus:outline-none sm:min-w-0 sm:flex-1"
              />
              <div className="flex gap-2 sm:contents">
                <button
                  type="button"
                  onClick={() => void handleSubmit()}
                  disabled={loading || !query.trim()}
                  className="inline-flex h-[42px] flex-1 shrink-0 items-center justify-center gap-2 rounded bg-navy-btn px-5 text-sm font-semibold text-white transition hover:bg-navy-btn-hover disabled:opacity-50 sm:flex-none"
                >
                  {loading && <Loader2 className="h-4 w-4 animate-spin" />}
                  Gửi câu hỏi
                </button>
                {loading && (
                  <button
                    type="button"
                    onClick={handleCancel}
                    className="inline-flex h-[42px] shrink-0 items-center justify-center rounded border border-line-strong bg-surface px-3.5 text-sm font-semibold text-ink-2 transition hover:border-burgundy hover:text-burgundy"
                  >
                    Hủy
                  </button>
                )}
              </div>
            </div>
          </div>
        </section>

        {/* Cột phải: Trang nguyên văn điều khoản */}
        <aside
          ref={sourcePanelRef}
          className="flex flex-col overflow-hidden rounded-[3px] border border-line border-t-[3px] border-t-navy bg-surface lg:sticky lg:top-20 lg:col-span-5 lg:max-h-[calc(100vh-110px)]"
        >
          {response && response.citations.length > 0 && (
            <div className="flex overflow-x-auto border-b border-line bg-surface-alt">
              {response.citations.map((c) => {
                const active = selectedCitation?.chunk_id === c.chunk_id;
                return (
                  <button
                    key={c.chunk_id}
                    type="button"
                    onClick={() => setSelectedCitation(c)}
                    className={`-mb-px whitespace-nowrap border-b-2 px-4 py-2.5 text-xs font-semibold transition ${
                      active
                        ? 'border-navy bg-surface text-navy'
                        : 'border-transparent text-ink-muted hover:text-navy'
                    }`}
                  >
                    [{c.index}] {c.dieu || c.so_hieu}
                    {c.khoan ? ` · ${c.khoan}` : ''}
                  </button>
                );
              })}
            </div>
          )}

          <div className="flex flex-1 flex-col overflow-hidden p-5 sm:p-6">
            {!selectedCitation ? (
              <div className="py-8">
                <div className="text-[10.5px] font-bold uppercase tracking-[0.1em] text-brass">
                  Trang nguyên văn điều khoản
                </div>
                <p className="mt-2 font-serif text-[16.5px] leading-relaxed text-ink-2">
                  Gửi câu hỏi ở khung bên trái, sau đó bấm vào các chỉ số trích dẫn [1], [2] để đối
                  chiếu trực tiếp nguyên văn điều luật và tình trạng hiệu lực tại đây.
                </p>
              </div>
            ) : (
              <>
                <div className="border-b border-line pb-3">
                  <div className="text-[10.5px] font-bold uppercase tracking-[0.09em] text-brass">
                    {selectedCitation.ten_van_ban}
                  </div>
                  <h3 className="mt-1 font-serif text-[18px] font-bold leading-snug text-ink">
                    {selectedCitation.dieu || 'Điều khoản trích dẫn'}
                    {selectedCitation.khoan ? ` - ${selectedCitation.khoan}` : ''}
                  </h3>
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-ink-2">
                    <span>
                      Số hiệu: <strong className="tabular-nums text-navy">{selectedCitation.so_hieu}</strong> ·{' '}
                      {domainNameById.get(selectedCitation.linh_vuc) ?? selectedCitation.linh_vuc}
                    </span>
                    <StatusLabel status={selectedCitation.trang_thai} />
                  </div>
                </div>

                <div className="mt-4 flex-1 overflow-y-auto pr-1">
                  <div className="border-l-[3px] border-navy bg-surface-tint px-4 py-3 font-serif text-[14.5px] leading-[1.72] text-ink whitespace-pre-wrap">
                    {selectedCitation.excerpt}
                  </div>
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-line pt-3 text-xs text-ink-muted">
                  <span>Trích nguyên văn từ kho dữ liệu nội bộ</span>
                  {selectedCitation.source_url && (
                    <a
                      href={selectedCitation.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 font-semibold text-navy hover:text-brass"
                    >
                      Công báo Chính phủ <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              </>
            )}
          </div>
        </aside>
      </div>
      </div>
    </div>
  );
}
