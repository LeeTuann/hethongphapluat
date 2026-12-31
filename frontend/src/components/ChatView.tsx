import { useEffect, useState } from 'react';
import { ExternalLink, Loader2 } from 'lucide-react';
import checkboxCheckedIcon from '../assets/checkbox-checked.svg';
import checkboxUncheckedIcon from '../assets/checkbox-unchecked.svg';
import { sendChat } from '../api';
import { STATUS_BADGE_MAP } from '../constants/legalCatalog';
import { ChatResponse, Citation, TrangThaiHieuLuc } from '../types';
import { PageHeader } from './PageHeader';

interface ChatViewProps {
  hasDocuments: boolean;
  seed?: {
    query: string;
    citations?: Citation[];
    answer?: string;
  } | null;
  onGoToDocuments: () => void;
}

const SAMPLE_CITATIONS: Citation[] = [
  {
    index: 1,
    chunk_id: 'sample-1',
    so_hieu: '18/VBHN-VPQH',
    ten_van_ban: 'Bộ luật Lao động (Văn bản hợp nhất 2026)',
    dieu: 'Điều 36. Quyền đơn phương chấm dứt hợp đồng lao động',
    khoan: 'Khoản 2',
    trang_thai: 'con_hieu_luc',
    source_url: 'https://vbpl.vn',
    excerpt: 'a) Ít nhất 45 ngày đối với hợp đồng lao động không xác định thời hạn;',
    score: 0.94,
  },
  {
    index: 2,
    chunk_id: 'sample-2',
    so_hieu: '18/VBHN-VPQH',
    ten_van_ban: 'Bộ luật Lao động (Văn bản hợp nhất 2026)',
    dieu: 'Điều 36. Quyền đơn phương chấm dứt hợp đồng lao động',
    khoan: 'Khoản 1',
    trang_thai: 'con_hieu_luc',
    source_url: 'https://vbpl.vn',
    excerpt:
      '1. Người sử dụng lao động có quyền đơn phương chấm dứt hợp đồng lao động trong các trường hợp luật định và phải có tiêu chí đánh giá mức độ hoàn thành công việc rõ ràng.',
    score: 0.89,
  },
];

export function ChatView({ hasDocuments, seed, onGoToDocuments }: ChatViewProps) {
  const [questionInput, setQuestionInput] = useState('');
  const [activeQuestion, setActiveQuestion] = useState(
    'Công ty X đơn phương chấm dứt hợp đồng lao động không xác định thời hạn với chị B vì lý do “không phù hợp văn hóa công ty” và chỉ báo trước 3 ngày thì đúng hay sai?'
  );
  const [onlyEffective, setOnlyEffective] = useState(true);
  const [enableCrag, setEnableCrag] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [response, setResponse] = useState<ChatResponse | null>(null);
  const [selectedCitIdx, setSelectedCitIdx] = useState(0);

  useEffect(() => {
    if (seed?.query) {
      setActiveQuestion(seed.query);
      if (!seed.answer) {
        void submitQuery(seed.query);
      } else {
        setResponse({
          answer: seed.answer,
          mode: 'hybrid',
          refused: false,
          used_crag: false,
          is_scenario: false,
          sub_queries: [],
          citations: seed.citations || [],
          retrieved_chunks: [],
          latency_ms: 0,
          llm_provider: 'hybrid',
          disclaimer: '',
        });
        setSelectedCitIdx(0);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [seed]);

  async function submitQuery(text: string) {
    const q = text.trim();
    if (!q) return;
    setActiveQuestion(q);
    setQuestionInput('');
    setLoading(true);
    setError('');
    try {
      const res = await sendChat({
        query: q,
        mode: 'hybrid',
        only_effective: onlyEffective,
        enable_crag: enableCrag,
        top_k: 5,
      });
      setResponse(res);
      setSelectedCitIdx(0);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Không thể gửi câu hỏi tới Backend.'
      );
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e?: React.FormEvent) {
    e?.preventDefault();
    void submitQuery(questionInput);
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault();
      void submitQuery(questionInput);
    }
  }

  const citations = response ? response.citations : SAMPLE_CITATIONS;
  const activeCitation = citations[selectedCitIdx] || citations[0];
  const badge =
    STATUS_BADGE_MAP[(activeCitation?.trang_thai as TrangThaiHieuLuc) || 'con_hieu_luc'] ||
    STATUS_BADGE_MAP.con_hieu_luc;

  return (
    <div className="flex flex-col">
      <PageHeader
        eyebrow="MỤC 03 · HỎI ĐÁP PHÁP LUẬT"
        title="Giải đáp kèm nguyên văn điều khoản"
        description="Bấm vào ký hiệu trích dẫn [1], [2] trong phần trả lời để mở đúng đoạn nguyên văn ở khung bên phải."
        action={
          !hasDocuments && (
            <button
              type="button"
              onClick={onGoToDocuments}
              className="rounded-[4px] border border-[#d9a441] px-3 py-1.5 text-[12px] font-semibold text-[#d9a441] transition hover:bg-[#d9a441] hover:text-[#1b2a4a]"
            >
              Nạp văn bản mẫu →
            </button>
          )
        }
      />

      <div className="mx-auto w-full max-w-[1440px] px-6 py-6 lg:px-16">
        <div className="grid gap-6 lg:grid-cols-[1fr_536px]">
          {/* Left Q&A card */}
          <div className="flex min-h-[620px] flex-col justify-between overflow-hidden rounded-[12px] border border-[#e4e1d8] bg-white">
            <div className="space-y-4 px-7 py-5">
              {/* Question block */}
              <div className="border-l-[3px] border-[#cbcac0] pl-4">
                <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] font-bold uppercase tracking-[0.09em] text-[#656e78]">
                  <span>CÂU HỎI TRA CỨU</span>
                  <span>{response ? `${response.latency_ms} MS` : 'KINH TẾ VÀ LAO ĐỘNG'}</span>
                </div>
                <p className="mt-1 font-serif-legal text-[15px] font-bold leading-6 text-[#19191c]">
                  {activeQuestion}
                </p>
              </div>

              <div className="h-px w-full bg-[#dddfd6]" />

              {/* Status row */}
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-[10px] font-bold uppercase tracking-[0.09em] text-[#656e78]">
                  GIẢI ĐÁP THEO CĂN CỨ PHÁP LUẬT
                </p>
                <span className="text-[11px] font-bold text-[#21684f]">
                  {loading
                    ? '● ĐANG TRA CỨU...'
                    : response?.refused
                      ? '● KHÔNG ĐỦ CĂN CỨ TRONG KHO'
                      : `● ĐÃ ĐỐI CHIẾU ${String(citations.length).padStart(2, '0')} NGUỒN`}
                </span>
              </div>

              {error && (
                <div className="rounded-[6px] border border-[#e4c8c6] bg-[#fdf3f2] px-3 py-2 text-[12px] text-[#922e2b]">
                  {error}
                </div>
              )}

              {/* Answer body */}
              {response ? (
                <div className="space-y-3 text-[13px] leading-[22px] text-[#4d5764]">
                  <div className="whitespace-pre-wrap text-[#19191c]">{response.answer}</div>
                  {citations.length > 0 && (
                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <span className="text-[11px] text-[#656e78]">Nguồn trích dẫn:</span>
                      {citations.map((c, idx) => (
                        <button
                          key={c.chunk_id}
                          type="button"
                          onClick={() => setSelectedCitIdx(idx)}
                          className={`rounded-[4px] border px-2 py-0.5 text-[11px] font-semibold transition ${
                            selectedCitIdx === idx
                              ? 'border-[#1c2c4e] bg-[#1c2c4e] text-white'
                              : 'border-[#cbcabf] bg-[#f7f8f3] text-[#1c2c4e] hover:border-[#1c2c4e]'
                          }`}
                        >
                          [{c.index}] {c.so_hieu} · {c.dieu || 'Điều khoản'}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <div className="space-y-3 text-[13px] leading-[22px] text-[#4d5764]">
                  <p>
                    Căn cứ Bộ luật Lao động hợp nhất hiện hành, việc Công ty X chấm dứt hợp
                    đồng có <strong className="text-[#19191c]">dấu hiệu trái pháp luật</strong>{' '}
                    ở cả hai điểm sau:
                  </p>
                  <p>
                    <strong className="text-[#19191c]">1. Lý do chấm dứt:</strong> “Không phù
                    hợp văn hóa công ty” không phải là căn cứ đơn phương chấm dứt hợp đồng.
                    Trường hợp viện dẫn lý do không hoàn thành công việc, doanh nghiệp phải
                    chứng minh theo tiêu chí đánh giá trong quy chế đã ban hành.{' '}
                    <button
                      type="button"
                      onClick={() => setSelectedCitIdx(1)}
                      className="font-bold text-[#1c2c4e] underline"
                    >
                      [2]
                    </button>
                  </p>
                  <p>
                    <strong className="text-[#19191c]">2. Thời hạn báo trước:</strong> Chỉ báo
                    trước 03 ngày là chưa bảo đảm thời hạn luật định theo khoản 2 Điều 36:{' '}
                    <button
                      type="button"
                      onClick={() => setSelectedCitIdx(0)}
                      className="font-bold text-[#1c2c4e] underline"
                    >
                      [1]
                    </button>
                  </p>

                  {/* Sample notice period table */}
                  <div className="overflow-x-auto border-y-2 border-[#1c2c4e]">
                    <table className="w-full text-left text-[12px]">
                      <thead>
                        <tr className="border-b border-[#dddfd6] text-[10px] font-bold uppercase text-[#1c2c4e]">
                          <th className="px-2.5 py-2">LOẠI HỢP ĐỒNG LAO ĐỘNG</th>
                          <th className="px-2.5 py-2 text-right">
                            THỜI HẠN BÁO TRƯỚC TỐI THIỂU
                          </th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#dddfd6]">
                        <tr className="bg-[#f4f3f8]">
                          <td className="px-2.5 py-2 font-semibold text-[#1c2c4e]">
                            Không xác định thời hạn (trường hợp chị B)
                          </td>
                          <td className="px-2.5 py-2 text-right font-bold text-[#1c2c4e]">
                            Ít nhất 45 ngày
                          </td>
                        </tr>
                        <tr>
                          <td className="px-2.5 py-2 text-[#4d5764]">
                            Xác định thời hạn từ 12 đến 36 tháng
                          </td>
                          <td className="px-2.5 py-2 text-right font-bold text-[#1c2c4e]">
                            Ít nhất 30 ngày
                          </td>
                        </tr>
                        <tr>
                          <td className="px-2.5 py-2 text-[#4d5764]">
                            Xác định thời hạn dưới 12 tháng
                          </td>
                          <td className="px-2.5 py-2 text-right font-bold text-[#1c2c4e]">
                            Ít nhất 03 ngày làm việc
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>

                  <p className="text-[11px] text-[#656e78]">
                    Câu hỏi liên quan:{' '}
                    <button
                      type="button"
                      onClick={() =>
                        void submitQuery(
                          'Nghĩa vụ bồi thường khi đơn phương chấm dứt hợp đồng trái pháp luật'
                        )
                      }
                      className="text-[#1c2c4e] underline"
                    >
                      Nghĩa vụ bồi thường khi đơn phương chấm dứt hợp đồng trái pháp luật
                    </button>
                  </p>
                </div>
              )}
            </div>

            {/* Bottom composer */}
            <form
              onSubmit={handleSubmit}
              className="border-t border-[#dddfd6] bg-[#f7f8f3] px-6 py-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 pb-2 text-[12px] text-[#4d5764]">
                <div className="flex flex-wrap items-center gap-4">
                  <button
                    type="button"
                    onClick={() => setOnlyEffective((v) => !v)}
                    className="flex items-center gap-1.5"
                  >
                    <img
                      src={onlyEffective ? checkboxCheckedIcon : checkboxUncheckedIcon}
                      alt=""
                      className="h-3.5 w-3.5"
                    />
                    <span>Chỉ văn bản còn hiệu lực</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setEnableCrag((v) => !v)}
                    className="flex items-center gap-1.5"
                  >
                    <img
                      src={enableCrag ? checkboxCheckedIcon : checkboxUncheckedIcon}
                      alt=""
                      className="h-3.5 w-3.5"
                    />
                    <span>Mở rộng tra cứu cổng thông tin</span>
                  </button>
                </div>
                <span className="text-[11px] text-[#656e78]">Ctrl + Enter để gửi</span>
              </div>

              <div className="flex items-center gap-2.5">
                <input
                  type="text"
                  value={questionInput}
                  onChange={(e) => setQuestionInput(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="Đặt câu hỏi tiếp theo hoặc mô tả tình huống mới..."
                  className="min-w-0 flex-1 rounded-[4px] border border-[#cbcac0] bg-white px-3 py-2 text-[12px] text-[#19191c] placeholder-[#656e78] focus:border-[#1c2c4e] focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={loading || !questionInput.trim()}
                  className="inline-flex shrink-0 items-center gap-1.5 rounded-[4px] bg-[#1c2c4e] px-4 py-2 text-[13px] font-semibold text-white transition hover:bg-[#253a66] disabled:opacity-60"
                >
                  {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  Gửi câu hỏi
                </button>
              </div>
            </form>
          </div>

          {/* Right original text panel */}
          <div className="flex min-h-[620px] flex-col justify-between overflow-hidden rounded-[12px] border border-[#e4e1d8] bg-white">
            <div>
              <div className="h-[3px] w-full bg-[#1c2c4e]" />
              {/* Citation tabs */}
              <div className="flex overflow-x-auto border-b border-[#dddfd6] bg-[#f7f8f3]">
                {citations.length > 0 ? (
                  citations.map((cit, idx) => {
                    const active = selectedCitIdx === idx;
                    return (
                      <button
                        key={cit.chunk_id}
                        type="button"
                        onClick={() => setSelectedCitIdx(idx)}
                        className={`flex flex-col justify-between whitespace-nowrap px-4 pt-2.5 text-[12px] transition ${
                          active
                            ? 'bg-white font-semibold text-[#1c2c4e]'
                            : 'text-[#656e78] hover:text-[#1c2c4e]'
                        }`}
                      >
                        <span className="pb-2">
                          [{cit.index}] {cit.dieu?.split('.')[0] || 'Điều khoản'}
                          {cit.khoan ? ` · ${cit.khoan}` : ''}
                        </span>
                        <span
                          className={`h-[2px] w-full ${
                            active ? 'bg-[#1c2c4e]' : 'bg-transparent'
                          }`}
                        />
                      </button>
                    );
                  })
                ) : (
                  <div className="px-4 py-2.5 text-[12px] text-[#656e78]">
                    Chưa có trích dẫn đối chiếu
                  </div>
                )}
              </div>

              {activeCitation && (
                <div className="space-y-3 px-6 py-5">
                  <div className="space-y-1 border-b border-[#dddfd6] pb-3">
                    <p className="text-[10px] font-bold uppercase tracking-[0.09em] text-[#80571e]">
                      {activeCitation.ten_van_ban}
                    </p>
                    <h3 className="font-serif-legal text-[16px] font-bold text-[#19191c]">
                      {activeCitation.dieu || activeCitation.ten_van_ban}
                    </h3>
                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-[11px]">
                      <span className="text-[#4d5764]">
                        Số hiệu:{' '}
                        <strong className="text-[#19191c]">{activeCitation.so_hieu}</strong>
                        {activeCitation.khoan ? ` · ${activeCitation.khoan}` : ''}
                      </span>
                      <span
                        className={`inline-flex items-center gap-1 rounded-[5px] px-2 py-0.5 font-semibold ${badge.bg} ${badge.text}`}
                      >
                        {badge.dot} {badge.label}
                      </span>
                    </div>
                  </div>

                  <div className="border-l-[3px] border-[#1c2c4e] bg-[#f4f3f8] px-3.5 py-2.5">
                    <p className="whitespace-pre-wrap font-serif-legal text-[14px] font-semibold leading-[24px] text-[#19191c]">
                      {activeCitation.excerpt}
                    </p>
                  </div>

                  {!response && (
                    <div className="space-y-2.5 font-serif-legal text-[13px] leading-[24px] text-[#4d5764]">
                      <p>
                        b) Ít nhất 30 ngày đối với hợp đồng lao động xác định thời hạn có thời
                        hạn từ 12 tháng đến 36 tháng;
                      </p>
                      <p>
                        c) Ít nhất 03 ngày làm việc đối với hợp đồng lao động xác định thời hạn
                        có thời hạn dưới 12 tháng và đối với trường hợp quy định tại điểm b khoản
                        1 Điều này;
                      </p>
                      <p>
                        d) Đối với một số ngành, nghề, công việc đặc thù thì thời hạn báo trước
                        được thực hiện theo quy định của Chính phủ.
                      </p>
                    </div>
                  )}
                </div>
              )}
            </div>

            <div className="border-t border-[#dddfd6] px-6 py-4">
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-[#656e78]">Trích nguyên văn từ kho dữ liệu nội bộ</span>
                <a
                  href={activeCitation?.source_url || 'https://vbpl.vn'}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 font-semibold text-[#1c2c4e] hover:underline"
                >
                  Công báo Chính phủ <ExternalLink className="h-3 w-3" />
                </a>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
