import { useEffect, useRef, useState } from 'react';
import { Check, Loader2 } from 'lucide-react';
import { runCompare } from '../api';
import { ChatResponse, CompareResponse, LegalDomainInfo } from '../types';
import { MarkdownText } from './MarkdownText';
import { PageHeader } from './PageHeader';

function ResultColumn({
  title,
  subtitle,
  data,
  proposed,
}: {
  title: string;
  subtitle: string;
  data: ChatResponse;
  proposed?: boolean;
}) {
  return (
    <section
      className={`flex flex-col overflow-hidden rounded-[3px] border border-line border-t-[3px] bg-surface ${
        proposed ? 'border-t-navy' : 'border-t-line-strong'
      }`}
    >
      <div
        className={`flex items-baseline justify-between gap-2 border-b border-line px-4 py-3 sm:px-5 sm:py-3.5 ${
          proposed ? 'bg-surface-tint' : 'bg-surface-alt'
        }`}
      >
        <div>
          <h3 className={`font-serif text-[17px] font-bold ${proposed ? 'text-navy' : 'text-ink'}`}>
            {title}
          </h3>
          <p className="mt-0.5 text-xs text-ink-muted">{subtitle}</p>
        </div>
        <span
          className={`font-mono text-xs font-bold tabular-nums ${
            proposed ? 'text-navy' : 'text-ink-2'
          }`}
        >
          {data.latency_ms} ms
        </span>
      </div>

      <div className="flex flex-1 flex-col gap-3.5 p-4 sm:p-5">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-1 border-b border-line pb-2.5 text-xs text-ink-2">
          <span>
            Số đoạn giữ lại:{' '}
            <strong className={proposed ? 'text-moss' : 'text-ink'}>
              {data.retrieved_chunks.length}
            </strong>
          </span>
          <span>
            Truy vấn con: <strong>{String(data.sub_queries.length).padStart(2, '0')} ý</strong>
          </span>
          <span>
            Trạng thái:{' '}
            <strong className={data.refused ? 'text-burgundy' : 'text-moss'}>
              {data.refused ? 'Từ chối (ngoài phạm vi)' : 'Trả lời có căn cứ'}
            </strong>
          </span>
        </div>

        {data.sub_queries.length > 1 && (
          <div className="border-l-2 border-line-strong bg-paper/70 px-3 py-2 text-xs text-ink-2">
            <div className="mb-1 font-semibold text-ink">Các ý phân rã từ tình huống:</div>
            <ul className="list-inside list-disc space-y-0.5">
              {data.sub_queries.map((sq, i) => (
                <li key={i}>{sq}</li>
              ))}
            </ul>
          </div>
        )}

        <MarkdownText text={data.answer} className="text-[13px]" />

        <div className="mt-auto overflow-x-auto pt-1">
          <table
            className={`w-full min-w-[460px] border-collapse border-b-[1.5px] border-t-[1.5px] text-xs ${
              proposed ? 'border-navy' : 'border-ink'
            }`}
          >
            <thead>
              <tr className="border-b border-line-strong text-left text-[10.5px] font-bold uppercase tracking-[0.05em] text-ink-muted">
                <th className="py-2 pr-2">#</th>
                <th className="py-2 pr-2">Nguồn / Điều</th>
                <th className="py-2 pl-2 text-right font-mono">BM25</th>
                <th className="py-2 pl-2 text-right font-mono">Vector</th>
                <th className="py-2 pl-2 text-right font-mono">RRF</th>
                <th className="py-2 pl-2 text-right font-mono">Rerank</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.retrieved_chunks.map((chunk, idx) => (
                <tr key={chunk.chunk_id} className="align-top hover:bg-paper/60">
                  <td className="py-2 pr-2 font-mono text-ink-muted">{idx + 1}</td>
                  <td className="py-2 pr-2">
                    <div className="font-semibold text-ink">
                      {chunk.so_hieu}
                      {chunk.dieu ? ` · ${chunk.dieu}` : ''}
                    </div>
                    <div className="line-clamp-2 text-[11.5px] text-ink-muted">{chunk.content}</div>
                  </td>
                  <td className="py-2 pl-2 text-right font-mono tabular-nums text-ink-2">
                    {chunk.bm25_score.toFixed(2)}
                  </td>
                  <td className="py-2 pl-2 text-right font-mono tabular-nums text-ink-2">
                    {chunk.vector_score.toFixed(3)}
                  </td>
                  <td className="py-2 pl-2 text-right font-mono tabular-nums text-ink-2">
                    {chunk.rrf_score.toFixed(4)}
                  </td>
                  <td
                    className={`py-2 pl-2 text-right font-mono font-bold tabular-nums ${
                      proposed ? 'text-navy' : 'text-ink-2'
                    }`}
                  >
                    {chunk.rerank_score.toFixed(3)}
                  </td>
                </tr>
              ))}
              {data.retrieved_chunks.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-5 text-center text-ink-muted">
                    Không có đoạn đạt ngưỡng tin cậy.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}

const COMPARE_PRESETS = [
  {
    label: 'Giao thông 3 hành vi',
    domain: 'giao_thong',
    text: 'Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và đo nồng độ cồn ra 0,3 mg/lít khí thở thì bị phạt sao, có bị giữ xe không?',
  },
  {
    label: 'Lọc văn bản mới và cũ',
    domain: 'giao_thong',
    text: 'Mức phạt mới hiện hành đối với xe máy vượt đèn đỏ là bao nhiêu, có trừ điểm giấy phép lái xe không?',
  },
  {
    label: 'Lao động (báo trước 3 ngày)',
    domain: 'kinh_te_lao_dong',
    text: 'Công ty X đơn phương chấm dứt hợp đồng lao động không xác định thời hạn với chị B với lý do “không phù hợp văn hóa công ty” mà không có căn cứ đánh giá mức độ hoàn thành công việc theo quy chế, đồng thời chỉ báo trước cho chị B đúng 3 ngày.',
  },
  {
    label: 'Ngoài phạm vi kho dữ liệu',
    domain: '',
    text: 'Điều 999 về thuế du hành vũ trụ và quy định tốc độ cao tốc Autobahn tại Đức là bao nhiêu?',
  },
];

export function CompareView({ domains }: { domains: LegalDomainInfo[] }) {
  const [query, setQuery] = useState(COMPARE_PRESETS[0].text);
  const [selectedDomain, setSelectedDomain] = useState('');
  const [onlyEffective, setOnlyEffective] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<CompareResponse | null>(null);
  const abortRef = useRef<AbortController | null>(null);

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

  async function handleCompare() {
    if (!query.trim()) return;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    setError('');
    try {
      const data = await runCompare(
        {
          query: query.trim(),
          linh_vuc: selectedDomain,
          only_effective: onlyEffective,
          top_k: 5,
        },
        controller.signal
      );
      if (abortRef.current === controller) {
        setResult(data);
      }
    } catch (err) {
      if (err instanceof Error && err.name === 'AbortError') {
        return;
      }
      if (abortRef.current === controller) {
        setError(err instanceof Error ? err.message : 'Lỗi khi chạy so sánh.');
      }
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
        setLoading(false);
      }
    }
  }

  return (
    <div className="flex flex-1 flex-col">
      <PageHeader
        eyebrow="MỤC 04 · THỰC NGHIỆM ĐỐI CHỨNG"
        title="Đối chiếu Naive RAG và Hybrid RAG"
        description="Bảng so sánh kết quả truy xuất, điểm xếp hạng BM25 / Vector / RRF / Rerank phục vụ đánh giá trước hội đồng."
      />

      <div className="mx-auto w-full max-w-[1440px] flex-1 space-y-5 px-3.5 py-5 sm:px-6 sm:py-6 lg:px-10 xl:px-12">
      <section className="rounded-[12px] border border-line bg-surface p-4 sm:p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-stretch">
          <textarea
            rows={2}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                e.preventDefault();
                void handleCompare();
              }
            }}
            className="min-w-0 flex-1 rounded border border-line-strong bg-surface-input px-3 py-2 text-[13.5px] text-ink focus:border-navy focus:bg-surface focus:outline-none"
          />
          <div className="flex shrink-0 items-center gap-2 sm:flex-col sm:justify-center">
            <button
              type="button"
              onClick={() => void handleCompare()}
              disabled={loading || !query.trim()}
              className="inline-flex w-full shrink-0 items-center justify-center gap-2 rounded bg-navy-btn px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-navy-btn-hover disabled:opacity-50"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              Chạy đối chứng
            </button>
            {loading && (
              <button
                type="button"
                onClick={handleCancel}
                className="inline-flex shrink-0 items-center justify-center rounded border border-burgundy/40 px-4 py-2 text-xs font-semibold text-burgundy transition hover:bg-burgundy/10 sm:w-full"
              >
                Hủy
              </button>
            )}
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-xs text-ink-2">
          <div className="flex flex-wrap items-center gap-4">
            <span className="text-ink-muted">Tình huống thử:</span>
            {COMPARE_PRESETS.map((preset) => {
              const active = query === preset.text;
              return (
                <button
                  key={preset.label}
                  type="button"
                  onClick={() => {
                    setQuery(preset.text);
                    setSelectedDomain(preset.domain);
                  }}
                  className={
                    active
                      ? 'border-b-[1.5px] border-navy pb-0.5 font-bold text-navy'
                      : 'text-ink-2 hover:text-navy'
                  }
                >
                  {preset.label}
                </button>
              );
            })}
          </div>

          <div className="flex flex-wrap items-center gap-4">
            <select
              value={selectedDomain}
              onChange={(e) => setSelectedDomain(e.target.value)}
              className="w-full rounded border border-line-strong bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-navy focus:outline-none sm:w-auto sm:py-1"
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
                className={`flex h-3.5 w-3.5 items-center justify-center rounded-[2px] ${
                  onlyEffective ? 'bg-navy-btn text-white' : 'border border-line-strong bg-surface'
                }`}
              >
                {onlyEffective && <Check className="h-2.5 w-2.5" strokeWidth={3} />}
              </span>
              <span>Chỉ lọc văn bản còn hiệu lực</span>
            </button>
          </div>
        </div>
      </section>

      {error && (
        <div className="border-l-[3px] border-burgundy bg-surface px-4 py-3 text-sm text-burgundy">
          {error}
        </div>
      )}

      {result && (
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
          <ResultColumn
            title="Cấu hình cơ sở (Naive RAG)"
            subtitle="Cắt đoạn cố định 500 ký tự · Vector Search thuần"
            data={result.naive}
          />
          <ResultColumn
            title="Cấu hình đề xuất (Hybrid RAG)"
            subtitle="Structure-aware · BM25 + Vector (RRF) · Decomposition · Reranker"
            data={result.hybrid}
            proposed
          />
        </div>
      )}
      </div>
    </div>
  );
}
