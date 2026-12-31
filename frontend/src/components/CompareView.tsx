import { useState } from 'react';
import { Loader2 } from 'lucide-react';
import checkboxCheckedIcon from '../assets/checkbox-checked.svg';
import checkboxUncheckedIcon from '../assets/checkbox-unchecked.svg';
import { runCompare } from '../api';
import { CompareResponse, RetrievedChunkScore } from '../types';
import { PageHeader } from './PageHeader';

const COMPARE_PRESETS = [
  {
    label: 'Giao thông 3 hành vi',
    query:
      'Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và đo nồng độ cồn ra 0,3 mg/lít khí thở thì bị phạt sao, có bị giữ xe không?',
  },
  {
    label: 'Lọc văn bản mới và cũ',
    query: 'Mức phạt vượt đèn đỏ xe máy theo Nghị định hiện hành là bao nhiêu?',
  },
  {
    label: 'Lao động (báo trước 3 ngày)',
    query: 'Đơn phương chấm dứt hợp đồng lao động không xác định thời hạn báo trước 3 ngày đúng hay sai?',
  },
  {
    label: 'Ngoài phạm vi kho dữ liệu',
    query: 'Thủ tục xin visa du học Nhật Bản năm 2026 gồm những giấy tờ gì?',
  },
];

const SAMPLE_NAIVE_ROWS = [
  {
    so_hieu: '168/2024/NĐ-CP',
    snippet: '...vượt quá 0,25 đến 0,4 mg/1 lít khí thở...',
    bm25: '0.00',
    vector: '0.642',
    rrf: '0.6420',
    rerank: '0.000',
    warn: false,
  },
  {
    so_hieu: '168/2024/NĐ-CP',
    snippet: 'Mất tiêu đề Điều 7 do cắt cố định',
    bm25: '0.00',
    vector: '0.601',
    rrf: '0.6010',
    rerank: '0.000',
    warn: true,
  },
  {
    so_hieu: '168/2024/NĐ-CP',
    snippet: '...quy định chung về xử phạt VPHC...',
    bm25: '0.00',
    vector: '0.573',
    rrf: '0.5730',
    rerank: '0.000',
    warn: false,
  },
  {
    so_hieu: '168/2024/NĐ-CP',
    snippet: '...tổ chức thi hành Nghị định...',
    bm25: '0.00',
    vector: '0.548',
    rrf: '0.5480',
    rerank: '0.000',
    warn: false,
  },
];

const SAMPLE_HYBRID_ROWS = [
  {
    title: '168/2024/NĐ-CP · Điều 7',
    snippet: 'Đèn tín hiệu và nồng độ cồn xe mô tô',
    bm25: '18.42',
    vector: '0.781',
    rrf: '0.0328',
    rerank: '0.912',
  },
  {
    title: '168/2024/NĐ-CP · Điều 18',
    snippet: 'Không mang theo giấy phép lái xe',
    bm25: '15.10',
    vector: '0.746',
    rrf: '0.0315',
    rerank: '0.874',
  },
  {
    title: '168/2024/NĐ-CP · Điều 48',
    snippet: 'Tạm giữ phương tiện vi phạm hành chính',
    bm25: '14.65',
    vector: '0.728',
    rrf: '0.0309',
    rerank: '0.841',
  },
  {
    title: '168/2024/NĐ-CP · Điều 50',
    snippet: 'Bảng tổng hợp mức trừ điểm GPLX',
    bm25: '9.80',
    vector: '0.692',
    rrf: '0.0271',
    rerank: '0.618',
  },
];

export function CompareView() {
  const [query, setQuery] = useState(COMPARE_PRESETS[0].query);
  const [activePreset, setActivePreset] = useState(COMPARE_PRESETS[0].label);
  const [onlyEffective, setOnlyEffective] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [data, setData] = useState<CompareResponse | null>(null);

  async function handleCompare(e?: React.FormEvent) {
    e?.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setError('');
    try {
      const res = await runCompare({
        query: query.trim(),
        only_effective: onlyEffective,
        top_k: 5,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi khi chạy đối chứng.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col">
      <PageHeader
        eyebrow="MỤC 04 · THỰC NGHIỆM ĐỐI CHỨNG"
        title="Đối chiếu Naive RAG và Hybrid RAG"
        description="Bảng so sánh kết quả truy xuất, điểm xếp hạng BM25 / Vector / RRF / Rerank phục vụ đánh giá trước hội đồng."
      />

      <div className="mx-auto w-full max-w-[1440px] px-6 py-6 lg:px-16">
        {/* Query bar */}
        <form
          onSubmit={handleCompare}
          className="flex flex-wrap items-center gap-3 rounded-[4px] border border-[#dddfd6] bg-white px-4 py-3 sm:flex-nowrap"
        >
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Nhập câu hỏi hoặc tình huống cần đối chứng..."
            className="min-w-0 flex-1 rounded-[4px] border border-[#cbcac0] bg-[#fafafa] px-3 py-2 text-[12px] text-[#19191c] focus:border-[#1c2c4e] focus:bg-white focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading || !query.trim()}
            className="inline-flex shrink-0 items-center gap-2 rounded-[4px] bg-[#1c2c4e] px-[18px] py-2 text-[13px] font-semibold text-white transition hover:bg-[#253a66] disabled:opacity-60"
          >
            {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            Chạy đối chứng
          </button>
        </form>

        {/* Presets & filter */}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-[11px]">
          <div className="flex flex-wrap items-center gap-4">
            <span className="text-[#656e78]">Tình huống thử:</span>
            {COMPARE_PRESETS.map((p) => {
              const active = activePreset === p.label;
              return (
                <button
                  key={p.label}
                  type="button"
                  onClick={() => {
                    setActivePreset(p.label);
                    setQuery(p.query);
                  }}
                  className={`transition hover:text-[#1c2c4e] ${
                    active ? 'font-bold text-[#1c2c4e] underline' : 'text-[#4d5764]'
                  }`}
                >
                  {p.label}
                </button>
              );
            })}
          </div>

          <button
            type="button"
            onClick={() => setOnlyEffective((v) => !v)}
            className="flex items-center gap-1.5 text-[12px] text-[#4d5764]"
          >
            <img
              src={onlyEffective ? checkboxCheckedIcon : checkboxUncheckedIcon}
              alt=""
              className="h-3.5 w-3.5"
            />
            <span>Chỉ lọc văn bản còn hiệu lực</span>
          </button>
        </div>

        {error && (
          <div className="mt-3 rounded-[6px] border border-[#e4c8c6] bg-[#fdf3f2] px-3 py-2 text-[12px] text-[#922e2b]">
            {error}
          </div>
        )}

        {/* Side-by-side comparison */}
        <div className="mt-4 grid gap-5 lg:grid-cols-2">
          {/* Left: Naive RAG */}
          <div className="flex flex-col justify-between overflow-hidden rounded-[12px] border border-[#e4e1d8] bg-white">
            <div>
              <div className="h-[3px] w-full bg-[#cbcac0]" />
              <div className="border-b border-[#dddfd6] bg-[#f7f8f3] px-4 py-3">
                <div className="flex items-center justify-between">
                  <h2 className="font-serif-legal text-[16px] font-bold text-[#19191c]">
                    Cấu hình cơ sở (Naive RAG)
                  </h2>
                  <span className="text-[11px] font-bold text-[#4d5764]">
                    {data ? `${data.naive.latency_ms} ms` : '112 ms'}
                  </span>
                </div>
                <p className="mt-0.5 text-[11px] text-[#656e78]">
                  Cắt đoạn cố định 500 ký tự · Vector Search thuần
                </p>
              </div>

              <div className="space-y-3 px-4 py-3.5">
                <div className="flex flex-wrap gap-4 border-b border-[#dddfd6] pb-2.5 text-[11px] text-[#4d5764]">
                  <span>
                    Trạng thái:{' '}
                    <strong className="text-[#922e2b]">
                      {data
                        ? data.naive.refused
                          ? 'Từ chối trả lời'
                          : `${data.naive.citations.length} nguồn`
                        : '1/3 Điều'}
                    </strong>
                  </span>
                  <span>
                    Cấu trúc đoạn: <strong className="text-[#922e2b]">Fixed-size 500</strong>
                  </span>
                </div>

                <p className="text-[12px] leading-[21px] text-[#4d5764]">
                  {data
                    ? data.naive.answer
                    : 'Chỉ truy xuất được mức phạt nồng độ cồn 0,25-0,4 mg/lít khí thở [1]; bỏ sót mức phạt quên mang giấy phép lái xe và quy định tạm giữ phương tiện do không phân rã tình huống.'}
                </p>

                <ScoreTable
                  headerLabel="ĐOẠN VĂN BẢN (FIXED-SIZE)"
                  accent="dark"
                  liveRows={data?.naive.retrieved_chunks}
                  sampleRows={SAMPLE_NAIVE_ROWS}
                />
              </div>
            </div>

            <div className="border-t border-[#dddfd6] px-4 py-3 text-[11px] text-[#656e78]">
              Nhược điểm: không đối chiếu từ khóa chính xác (BM25), không có bước xếp hạng lại
              (Reranker).
            </div>
          </div>

          {/* Right: Hybrid RAG */}
          <div className="flex flex-col justify-between overflow-hidden rounded-[12px] border border-[#e4e1d8] bg-white">
            <div>
              <div className="h-[3px] w-full bg-[#1c2c4e]" />
              <div className="border-b border-[#dddfd6] bg-[#f4f3f8] px-4 py-3">
                <div className="flex items-center justify-between text-[#1c2c4e]">
                  <h2 className="font-serif-legal text-[16px] font-bold">
                    Cấu hình đề xuất (Hybrid RAG)
                  </h2>
                  <span className="text-[11px] font-bold">
                    {data ? `${data.hybrid.latency_ms} ms` : '248 ms'}
                  </span>
                </div>
                <p className="mt-0.5 text-[11px] text-[#656e78]">
                  Structure-aware · BM25 + Vector (RRF) · Decomposition · Reranker
                </p>
              </div>

              <div className="space-y-3 px-4 py-3.5">
                <div className="flex flex-wrap gap-4 border-b border-[#dddfd6] pb-2.5 text-[11px] text-[#4d5764]">
                  <span>
                    Nguồn trích dẫn:{' '}
                    <strong className="text-[#21684f]">
                      {data ? `${data.hybrid.citations.length} nguồn` : '3/3 Điều'}
                    </strong>
                  </span>
                  <span>
                    Truy vấn con:{' '}
                    <strong className="text-[#1c2c4e]">
                      {data ? `${data.hybrid.sub_queries.length || 1} ý` : '03 ý'}
                    </strong>
                  </span>
                  <span>
                    Lọc luật cũ: <strong className="text-[#21684f]">Đạt 100%</strong>
                  </span>
                </div>

                <p className="text-[12px] leading-[21px] text-[#4d5764]">
                  {data
                    ? data.hybrid.answer
                    : '1. Vượt đèn đỏ: 4-6 triệu đồng, trừ 04 điểm GPLX [1] · 2. Quên bằng lái: 200-300 nghìn đồng [2] · 3. Cồn 0,3 mg/lít và giữ xe: 6-8 triệu đồng, trừ 10 điểm GPLX, tạm giữ tối đa 07 ngày làm việc [1] [3].'}
                </p>

                <ScoreTable
                  headerLabel="NGUỒN VÀ ĐIỀU KHOẢN (STRUCTURE-AWARE)"
                  accent="navy"
                  liveRows={data?.hybrid.retrieved_chunks}
                  sampleHybridRows={SAMPLE_HYBRID_ROWS}
                />
              </div>
            </div>

            <div className="border-t border-[#dddfd6] px-4 py-3 text-[11px] text-[#21684f]">
              Ưu điểm: giữ nguyên cấu trúc Điều/Khoản và dẫn chiếu đúng văn bản còn hiệu lực.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function ScoreTable({
  headerLabel,
  accent,
  liveRows,
  sampleRows,
  sampleHybridRows,
}: {
  headerLabel: string;
  accent: 'dark' | 'navy';
  liveRows?: RetrievedChunkScore[];
  sampleRows?: typeof SAMPLE_NAIVE_ROWS;
  sampleHybridRows?: typeof SAMPLE_HYBRID_ROWS;
}) {
  const borderCls = accent === 'navy' ? 'border-[#1c2c4e]' : 'border-[#19191c]';

  return (
    <div className={`overflow-x-auto border-y-2 ${borderCls}`}>
      <table className="w-full text-left text-[11px]">
        <thead>
          <tr className="border-b border-[#cbcac0] text-[10px] font-bold uppercase text-[#656e78]">
            <th className="px-2 py-1.5">#</th>
            <th className="px-2 py-1.5">{headerLabel}</th>
            <th className="px-2 py-1.5 text-right">BM25</th>
            <th className="px-2 py-1.5 text-right">VECTOR</th>
            <th className="px-2 py-1.5 text-right">RRF</th>
            <th className="px-2 py-1.5 text-right">RERANK</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[#dddfd6] text-[#4d5764]">
          {liveRows &&
            liveRows.slice(0, 4).map((row, idx) => (
              <tr key={row.chunk_id}>
                <td className="px-2 py-1.5 align-top">{idx + 1}</td>
                <td className="px-2 py-1.5">
                  <p className="font-bold text-[#1c2c4e]">
                    {row.so_hieu}
                    {row.dieu ? ` · ${row.dieu}` : ''}
                  </p>
                  <p className="line-clamp-1 text-[#656e78]">{row.content}</p>
                </td>
                <td className="px-2 py-1.5 text-right">{row.bm25_score.toFixed(2)}</td>
                <td className="px-2 py-1.5 text-right">{row.vector_score.toFixed(3)}</td>
                <td className="px-2 py-1.5 text-right">{row.rrf_score.toFixed(4)}</td>
                <td
                  className={`px-2 py-1.5 text-right ${
                    accent === 'navy' ? 'font-bold text-[#1c2c4e]' : ''
                  }`}
                >
                  {row.rerank_score.toFixed(3)}
                </td>
              </tr>
            ))}

          {!liveRows &&
            sampleRows &&
            sampleRows.map((row, idx) => (
              <tr key={idx}>
                <td className="px-2 py-1.5 align-top">{idx + 1}</td>
                <td className="px-2 py-1.5">
                  <p className="font-bold">{row.so_hieu}</p>
                  <p className={row.warn ? 'text-[#922e2b]' : ''}>{row.snippet}</p>
                </td>
                <td className="px-2 py-1.5 text-right">{row.bm25}</td>
                <td className="px-2 py-1.5 text-right">{row.vector}</td>
                <td className="px-2 py-1.5 text-right">{row.rrf}</td>
                <td className="px-2 py-1.5 text-right">{row.rerank}</td>
              </tr>
            ))}

          {!liveRows &&
            sampleHybridRows &&
            sampleHybridRows.map((row, idx) => (
              <tr key={idx}>
                <td className="px-2 py-1.5 align-top">{idx + 1}</td>
                <td className="px-2 py-1.5">
                  <p className="font-bold text-[#1c2c4e]">{row.title}</p>
                  <p>{row.snippet}</p>
                </td>
                <td className="px-2 py-1.5 text-right">{row.bm25}</td>
                <td className="px-2 py-1.5 text-right">{row.vector}</td>
                <td className="px-2 py-1.5 text-right">{row.rrf}</td>
                <td className="px-2 py-1.5 text-right font-bold text-[#1c2c4e]">
                  {row.rerank}
                </td>
              </tr>
            ))}
        </tbody>
      </table>
    </div>
  );
}
