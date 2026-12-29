import { useState } from 'react';
import { ArrowLeftRight, Loader2 } from 'lucide-react';
import { runCompare } from '../api';
import { ChatResponse, CompareResponse, LegalDomainInfo } from '../types';
import { MarkdownText } from './MarkdownText';

function ResultColumn({ title, subtitle, data, accent }: {
  title: string;
  subtitle: string;
  data: ChatResponse;
  accent: 'slate' | 'blue';
}) {
  const headerClass =
    accent === 'blue'
      ? 'border-blue-200 bg-blue-50 text-blue-900'
      : 'border-slate-200 bg-slate-100 text-slate-800';

  return (
    <div className="flex flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className={`border-b px-4 py-3 ${headerClass}`}>
        <div className="flex items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-bold">{title}</h3>
            <p className="text-xs opacity-80">{subtitle}</p>
          </div>
          <span className="rounded-full bg-white/80 px-2.5 py-0.5 text-xs font-semibold">
            {data.latency_ms} ms
          </span>
        </div>
      </div>

      <div className="space-y-4 p-4">
        {data.sub_queries.length > 1 && (
          <div className="rounded-lg bg-indigo-50 p-2.5 text-xs text-indigo-900">
            <strong>Phân rã tình huống ({data.sub_queries.length} ý):</strong>
            <ul className="mt-1 list-inside list-disc space-y-0.5">
              {data.sub_queries.map((sq, i) => (
                <li key={i}>{sq}</li>
              ))}
            </ul>
          </div>
        )}

        <MarkdownText text={data.answer} />

        <div className="overflow-x-auto rounded-xl border border-slate-200">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left text-slate-600">
              <tr>
                <th className="px-2.5 py-2 font-semibold">#</th>
                <th className="px-2.5 py-2 font-semibold">Nguồn / Điều</th>
                <th className="px-2.5 py-2 font-semibold text-right">BM25</th>
                <th className="px-2.5 py-2 font-semibold text-right">Vector</th>
                <th className="px-2.5 py-2 font-semibold text-right">RRF</th>
                <th className="px-2.5 py-2 font-semibold text-right">Rerank</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {data.retrieved_chunks.map((chunk, idx) => (
                <tr key={chunk.chunk_id} className="align-top hover:bg-slate-50">
                  <td className="px-2.5 py-2 font-medium text-slate-500">{idx + 1}</td>
                  <td className="px-2.5 py-2">
                    <div className="font-semibold text-slate-800">
                      {chunk.so_hieu} {chunk.dieu ? `· ${chunk.dieu}` : ''}
                    </div>
                    <div className="line-clamp-2 text-slate-500">{chunk.content}</div>
                  </td>
                  <td className="px-2.5 py-2 text-right font-mono">{chunk.bm25_score.toFixed(2)}</td>
                  <td className="px-2.5 py-2 text-right font-mono">{chunk.vector_score.toFixed(3)}</td>
                  <td className="px-2.5 py-2 text-right font-mono">{chunk.rrf_score.toFixed(4)}</td>
                  <td className="px-2.5 py-2 text-right font-mono font-semibold text-blue-700">
                    {chunk.rerank_score.toFixed(3)}
                  </td>
                </tr>
              ))}
              {data.retrieved_chunks.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-3 py-4 text-center text-slate-400">
                    Không có đoạn đạt ngưỡng tin cậy.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

const COMPARE_PRESETS = [
  {
    label: 'Giao thông 3 hành vi',
    domain: 'tai_nguyen_giao_thong',
    text: 'Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và đo nồng độ cồn ra 0,3 mg/lít khí thở thì bị phạt sao, có bị giữ xe không?',
  },
  {
    label: 'Lọc luật mới vs cũ',
    domain: 'tai_nguyen_giao_thong',
    text: 'Mức phạt mới hiện hành đối với xe máy vượt đèn đỏ là bao nhiêu, có trừ điểm giấy phép lái xe không?',
  },
  {
    label: 'Lao động (báo trước 3 ngày)',
    domain: 'thuong_mai_kinh_te',
    text: 'Công ty X đơn phương chấm dứt hợp đồng lao động không xác định thời hạn với chị B với lý do “không phù hợp văn hóa công ty” mà không có căn cứ đánh giá mức độ hoàn thành công việc theo quy chế, đồng thời chỉ báo trước cho chị B đúng 3 ngày.',
  },
  {
    label: 'Ngoài phạm vi (chống ảo giác)',
    domain: '',
    text: 'Điều 999 về thuế du hành vũ trụ và quy định tốc độ cao tốc Autobahn tại Đức là bao nhiêu?',
  },
];

export function CompareView({ domains }: { domains: LegalDomainInfo[] }) {
  const [query, setQuery] = useState(
    'Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và đo nồng độ cồn ra 0,3 mg/lít khí thở thì bị phạt sao, có bị giữ xe không?'
  );
  const [selectedDomain, setSelectedDomain] = useState('');
  const [onlyEffective, setOnlyEffective] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<CompareResponse | null>(null);

  async function handleCompare() {
    if (!query.trim() || loading) return;
    setLoading(true);
    setError('');
    try {
      const data = await runCompare({
        query: query.trim(),
        linh_vuc: selectedDomain,
        only_effective: onlyEffective,
        top_k: 5,
      });
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi khi chạy so sánh.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-sm font-semibold text-slate-900">
          Chế độ Đối chiếu: Naive RAG vs. Hybrid RAG (Inspect điểm số)
        </h2>
        <p className="mt-1 text-xs text-slate-500">
          Dùng trực tiếp khi demo trước hội đồng để so sánh số điều luật truy xuất được, bảng điểm
          BM25 / Vector / RRF / Rerank và khả năng từ chối câu hỏi ngoài phạm vi.
        </p>

        <textarea
          rows={3}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
              e.preventDefault();
              void handleCompare();
            }
          }}
          className="mt-3 w-full rounded-xl border border-slate-300 p-3 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
        />

        <div className="mt-2.5 flex flex-wrap gap-2">
          {COMPARE_PRESETS.map((preset) => (
            <button
              key={preset.label}
              type="button"
              onClick={() => {
                setQuery(preset.text);
                setSelectedDomain(preset.domain);
              }}
              className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
            >
              {preset.label}
            </button>
          ))}
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-4">
            <label className="inline-flex items-center gap-2 text-xs text-slate-600">
              <span className="font-medium text-slate-700">Nhóm luật:</span>
              <select
                value={selectedDomain}
                onChange={(e) => setSelectedDomain(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs text-slate-800"
              >
                <option value="">Tất cả 6 nhóm luật</option>
                {domains.map((d) => (
                  <option key={d.domain_id} value={d.domain_id}>
                    {d.name} ({d.document_count} VB)
                  </option>
                ))}
              </select>
            </label>
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-600">
              <input
                type="checkbox"
                checked={onlyEffective}
                onChange={(e) => setOnlyEffective(e.target.checked)}
                className="rounded border-slate-300 text-blue-600"
              />
              Chỉ lọc văn bản còn hiệu lực
            </label>
          </div>
          <button
            type="button"
            onClick={() => void handleCompare()}
            disabled={loading || !query.trim()}
            className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {loading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <ArrowLeftRight className="h-4 w-4" />
            )}
            Chạy so sánh song song
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {result && (
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
          <ResultColumn
            title="Baseline: Naive RAG"
            subtitle="Fixed-size chunking + Vector Search thuần"
            data={result.naive}
            accent="slate"
          />
          <ResultColumn
            title="Đề xuất: Hybrid RAG + Reranker"
            subtitle="Structure-aware Chunking + BM25 + Vector + RRF + Decomposition"
            data={result.hybrid}
            accent="blue"
          />
        </div>
      )}
    </div>
  );
}
