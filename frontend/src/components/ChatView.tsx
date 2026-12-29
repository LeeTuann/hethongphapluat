import { useState } from 'react';
import {
  AlertTriangle,
  ExternalLink,
  GitBranch,
  Loader2,
  Send,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { sendChat } from '../api';
import { ChatResponse, Citation, LegalDomainInfo } from '../types';
import { MarkdownText } from './MarkdownText';

const SAMPLE_PROMPTS = [
  {
    label: 'Giao thông (trực tiếp)',
    domain: 'tai_nguyen_giao_thong',
    text: 'Theo Điều 7, hành vi vượt đèn đỏ khi đi xe mô tô bị phạt bao nhiêu tiền?',
  },
  {
    label: 'Giao thông (3 hành vi)',
    domain: 'tai_nguyen_giao_thong',
    text: 'Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và đo nồng độ cồn ra 0,3 mg/lít khí thở thì bị phạt sao, có bị giữ xe không?',
  },
  {
    label: 'Giao thông (5 hành vi)',
    domain: 'tai_nguyen_giao_thong',
    text: 'Tôi đi xe máy không đội mũ bảo hiểm, vượt đèn đỏ, đi ngược chiều, quên mang bằng lái và uống rượu lái xe nồng độ cồn 0,3 mg/lít khí thở, sau đó có bị giữ xe không?',
  },
  {
    label: 'Đất đai (sang tên sổ đỏ)',
    domain: 'tai_nguyen_giao_thong',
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
    domain: 'thuong_mai_kinh_te',
    text: 'Công ty X đơn phương chấm dứt hợp đồng lao động không xác định thời hạn với chị B với lý do “không phù hợp văn hóa công ty” mà không có căn cứ đánh giá mức độ hoàn thành công việc theo quy chế, đồng thời chỉ báo trước cho chị B đúng 3 ngày.',
  },
  {
    label: 'Quốc tế (quá hạn visa)',
    domain: 'quoc_te',
    text: 'Người nước ngoài cư trú quá thời hạn thị thực (visa) tạm trú tại Việt Nam có bị xử phạt và trục xuất không?',
  },
  {
    label: 'Ngoài phạm vi (chống ảo giác)',
    domain: '',
    text: 'Điều 999 về thuế du hành vũ trụ và quy định tốc độ cao tốc Autobahn tại Đức là bao nhiêu?',
  },
];

interface ChatViewProps {
  domains: LegalDomainInfo[];
  hasDocuments: boolean;
  onGoToDocuments: () => void;
}

export function ChatView({ domains, hasDocuments, onGoToDocuments }: ChatViewProps) {
  const [query, setQuery] = useState('');
  const [selectedDomain, setSelectedDomain] = useState('');
  const [onlyEffective, setOnlyEffective] = useState(true);
  const [enableCrag, setEnableCrag] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [response, setResponse] = useState<ChatResponse | null>(null);
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);

  const domainNameById = new Map(domains.map((d) => [d.domain_id, d.name]));

  async function handleSubmit(textOverride?: string, domainOverride?: string) {
    const q = (textOverride ?? query).trim();
    const lv = domainOverride !== undefined ? domainOverride : selectedDomain;
    if (!q || loading) return;
    setLoading(true);
    setError('');
    try {
      const data = await sendChat({
        query: q,
        mode: 'hybrid',
        linh_vuc: lv,
        only_effective: onlyEffective,
        enable_crag: enableCrag,
        top_k: 5,
      });
      setResponse(data);
      setSelectedCitation(data.citations[0] ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Có lỗi xảy ra khi truy vấn.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Cột trái: Form hỏi đáp & kết quả */}
      <div className="space-y-4 lg:col-span-7">
        {!hasDocuments && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
            <span>Kho văn bản hiện đang trống. Hãy nạp dữ liệu mẫu để bắt đầu tra cứu.</span>
            <button
              type="button"
              onClick={onGoToDocuments}
              className="rounded-lg bg-amber-600 px-3 py-1.5 font-medium text-white hover:bg-amber-700"
            >
              Mở Quản trị tài liệu
            </button>
          </div>
        )}

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <label className="mb-2 block text-sm font-semibold text-slate-800">
            Nhập câu hỏi pháp luật hoặc mô tả tình huống thực tế
          </label>
          <textarea
            rows={4}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                e.preventDefault();
                void handleSubmit();
              }
            }}
            placeholder="Ví dụ: Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và đo nồng độ cồn ra 0,3 mg/lít khí thở thì bị xử lý thế nào? (Ctrl + Enter để gửi)"
            className="w-full rounded-xl border border-slate-300 p-3 text-sm leading-relaxed focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
          />

          <div className="mt-3 flex flex-wrap items-center gap-4 text-xs text-slate-600">
            <label className="inline-flex items-center gap-2">
              <span className="font-medium text-slate-700">Nhóm luật:</span>
              <select
                value={selectedDomain}
                onChange={(e) => setSelectedDomain(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs text-slate-800 focus:border-blue-500 focus:outline-none"
              >
                <option value="">Tất cả 6 nhóm luật</option>
                {domains.map((d) => (
                  <option key={d.domain_id} value={d.domain_id}>
                    {d.name} ({d.document_count} VB)
                  </option>
                ))}
              </select>
            </label>
            <label className="inline-flex cursor-pointer items-center gap-2">
              <input
                type="checkbox"
                checked={onlyEffective}
                onChange={(e) => setOnlyEffective(e.target.checked)}
                className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
              />
              <span>Chỉ lọc văn bản còn hiệu lực</span>
            </label>
            <label className="inline-flex cursor-pointer items-center gap-2">
              <input
                type="checkbox"
                checked={enableCrag}
                onChange={(e) => setEnableCrag(e.target.checked)}
                className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
              />
              <span>Bật tra cứu bổ sung trực tuyến (CRAG)</span>
            </label>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-2">
              {SAMPLE_PROMPTS.map((item) => (
                <button
                  key={item.label}
                  type="button"
                  onClick={() => {
                    setQuery(item.text);
                    setSelectedDomain(item.domain);
                    void handleSubmit(item.text, item.domain);
                  }}
                  className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
                >
                  {item.label}
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => void handleSubmit()}
              disabled={loading || !query.trim()}
              className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              Tra cứu Hybrid RAG
            </button>
          </div>
        </div>

        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            {error}
          </div>
        )}

        {response && (
          <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
              <div className="flex flex-wrap items-center gap-2">
                {response.refused ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-1 text-xs font-semibold text-amber-800">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    Từ chối trả lời (thiếu căn cứ)
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-1 text-xs font-semibold text-emerald-800">
                    <ShieldCheck className="h-3.5 w-3.5" />
                    {response.used_crag ? 'Tra cứu trực tuyến (CRAG)' : 'Có căn cứ pháp lý'}
                  </span>
                )}
                {response.is_scenario && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-indigo-100 px-2.5 py-1 text-xs font-semibold text-indigo-800">
                    <GitBranch className="h-3.5 w-3.5" />
                    Đã phân rã tình huống ({response.sub_queries.length} ý)
                  </span>
                )}
              </div>
              <span className="text-xs text-slate-500">
                {response.latency_ms} ms · LLM: {response.llm_provider}
              </span>
            </div>

            {response.is_scenario && response.sub_queries.length > 1 && (
              <div className="rounded-xl border border-indigo-100 bg-indigo-50/60 p-3">
                <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-indigo-900">
                  <Sparkles className="h-3.5 w-3.5" />
                  Các truy vấn con đã chuẩn hóa thuật ngữ pháp lý
                </div>
                <ul className="list-inside list-disc space-y-1 text-xs text-indigo-900/90">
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
                if (found) setSelectedCitation(found);
              }}
            />

            {response.citations.length > 0 && (
              <div>
                <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Nguồn trích dẫn (bấm để xem nguyên văn bên phải)
                </div>
                <div className="flex flex-wrap gap-2">
                  {response.citations.map((c) => {
                    const active = selectedCitation?.chunk_id === c.chunk_id;
                    return (
                      <button
                        key={c.chunk_id}
                        type="button"
                        onClick={() => setSelectedCitation(c)}
                        className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                          active
                            ? 'border-blue-500 bg-blue-50 text-blue-800 ring-1 ring-blue-300'
                            : 'border-slate-200 bg-slate-50 text-slate-700 hover:border-blue-300'
                        }`}
                      >
                        [Nguồn {c.index}] {c.dieu ? `${c.dieu} · ` : ''}
                        {c.so_hieu}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            <div className="rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500">
              {response.disclaimer}
            </div>
          </div>
        )}
      </div>

      {/* Cột phải: Khung xem nguyên văn điều luật trích dẫn */}
      <div className="lg:col-span-5">
        <div className="sticky top-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900">
            Nguyên văn điều khoản trích dẫn
          </h3>
          {!selectedCitation ? (
            <p className="mt-3 text-sm text-slate-500">
              Gửi câu hỏi tra cứu và bấm vào các chip <span className="font-medium">[Nguồn X]</span> để
              kiểm tra nguyên văn điều luật và trạng thái hiệu lực tại đây.
            </p>
          ) : (
            <div className="mt-3 space-y-3">
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                <div className="font-semibold text-slate-900">{selectedCitation.ten_van_ban}</div>
                <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-slate-600">
                  <span>
                    Số hiệu: <strong>{selectedCitation.so_hieu}</strong>
                  </span>
                  {selectedCitation.dieu && (
                    <span>
                      Vị trí: <strong>{selectedCitation.dieu}</strong>
                      {selectedCitation.khoan ? ` (${selectedCitation.khoan})` : ''}
                    </span>
                  )}
                  <span>
                    Điểm: <strong>{selectedCitation.score.toFixed(3)}</strong>
                  </span>
                </div>
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-blue-100 px-2 py-0.5 font-medium text-blue-800">
                    {domainNameById.get(selectedCitation.linh_vuc) ?? selectedCitation.linh_vuc}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 font-medium ${
                      selectedCitation.trang_thai === 'con_hieu_luc'
                        ? 'bg-emerald-100 text-emerald-800'
                        : 'bg-rose-100 text-rose-800'
                    }`}
                  >
                    {selectedCitation.trang_thai === 'con_hieu_luc'
                      ? 'Còn hiệu lực'
                      : selectedCitation.trang_thai === 'het_hieu_luc'
                        ? 'Hết hiệu lực'
                        : 'Đã sửa đổi'}
                  </span>
                  {selectedCitation.source_url && (
                    <a
                      href={selectedCitation.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 font-medium text-blue-600 hover:underline"
                    >
                      Mở nguồn gốc <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              </div>

              <div className="max-h-[420px] overflow-y-auto whitespace-pre-wrap rounded-xl border border-blue-100 bg-blue-50/40 p-4 text-sm leading-relaxed text-slate-800">
                {selectedCitation.excerpt}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
