import { useCallback, useEffect, useMemo, useState } from 'react';
import { BarChart3, Clock, Database, Loader2, RefreshCw, ShieldCheck, Target } from 'lucide-react';
import { fetchEvalResults } from '../api';
import { EvalMetricSet, EvalResultsResponse } from '../types';
import { PageHeader } from './PageHeader';

interface ConfigEntry {
  key: string;
  code: string;
  label: string;
  description: string;
  metrics: EvalMetricSet;
  isBaseline: boolean;
  isBest: boolean;
}

const KNOWN_CONFIGS: Record<string, { code: string; label: string; description: string }> = {
  C1_Naive_Fixed_Vector: {
    code: 'C1',
    label: 'Naive Fixed Vector',
    description: 'Cắt đoạn cố định · Vector thuần',
  },
  C2_Structure_Vector: {
    code: 'C2',
    label: 'Structure Vector',
    description: 'Cắt theo Điều/Khoản · Vector thuần',
  },
  C3_Structure_Hybrid_RRF: {
    code: 'C3',
    label: 'Structure Hybrid RRF',
    description: 'BM25 + Vector · Hợp nhất RRF',
  },
  C4_Full_Hybrid_Rerank_Decomp: {
    code: 'C4',
    label: 'Full Hybrid + Rerank + Decomp',
    description: 'Hybrid RRF · Reranker · Phân rã truy vấn',
  },
};

function describeConfig(key: string): { code: string; label: string; description: string } {
  const known = KNOWN_CONFIGS[key];
  if (known) return known;
  const parts = key.split('_');
  const first = parts[0] ?? key;
  const isCode = /^C\d+$/i.test(first);
  return {
    code: isCode ? first.toUpperCase() : 'CFG',
    label: (isCode ? parts.slice(1) : parts).join(' ') || key,
    description: key,
  };
}

function formatPercent(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

function formatScore(value: number): string {
  return value.toFixed(4);
}

function formatLatency(ms: number): string {
  return `${ms.toFixed(2)} ms`;
}

function formatUpdatedAt(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso || '—';
  return date.toLocaleString('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function formatDelta(current: number, baseline: number, mode: 'percent' | 'score'): string | null {
  const diff = current - baseline;
  if (Math.abs(diff) < 0.0001) return null;
  const sign = diff > 0 ? '+' : '';
  if (mode === 'percent') return `${sign}${(diff * 100).toFixed(1)}%`;
  return `${sign}${diff.toFixed(4)}`;
}

function getDatasetName(dataset: string): string {
  if (!dataset) return '—';
  const segments = dataset.split(/[/\\]/);
  return segments[segments.length - 1] || dataset;
}

function MetricBarCard({
  title,
  subtitle,
  entries,
  getValue,
  formatValue,
  accentClass,
  maxValue = 1,
}: {
  title: string;
  subtitle: string;
  entries: ConfigEntry[];
  getValue: (m: EvalMetricSet) => number;
  formatValue: (v: number) => string;
  accentClass: string;
  maxValue?: number;
}) {
  const safeMax = maxValue > 0 ? maxValue : 1;
  return (
    <section className="rounded-[4px] border border-line bg-surface p-4 sm:p-5">
      <div className="mb-4 flex items-baseline justify-between gap-2 border-b border-line pb-2.5">
        <div>
          <h3 className="font-serif text-base font-bold text-ink">{title}</h3>
          <p className="mt-0.5 text-[11.5px] text-ink-muted">{subtitle}</p>
        </div>
      </div>

      <div className="space-y-3">
        {entries.map((entry) => {
          const raw = getValue(entry.metrics);
          const pct = Math.max(0, Math.min(100, (raw / safeMax) * 100));
          return (
            <div key={entry.key}>
              <div className="mb-1 flex items-center justify-between gap-2 text-xs">
                <span className="flex min-w-0 items-center gap-1.5 truncate">
                  <span
                    className={`shrink-0 rounded-[2px] px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                      entry.isBest
                        ? 'bg-navy-btn text-white'
                        : 'bg-surface-warm text-ink-2'
                    }`}
                  >
                    {entry.code}
                  </span>
                  <span
                    className={`truncate ${
                      entry.isBest ? 'font-semibold text-navy' : 'text-ink-2'
                    }`}
                  >
                    {entry.label}
                  </span>
                </span>
                <span
                  className={`shrink-0 font-mono text-xs tabular-nums ${
                    entry.isBest ? 'font-bold text-ink' : 'font-medium text-ink-2'
                  }`}
                >
                  {formatValue(raw)}
                </span>
              </div>
              <div className="h-2.5 w-full overflow-hidden rounded-[2px] bg-surface-warm">
                <div
                  className={`h-full rounded-[2px] transition-all duration-300 ${
                    entry.isBest ? accentClass : 'bg-line-strong/80'
                  }`}
                  style={{ width: `${raw > 0 ? Math.max(pct, 2) : 0}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}

function KpiCard({
  label,
  value,
  sublabel,
  delta,
  icon: Icon,
  highlight,
}: {
  label: string;
  value: string;
  sublabel: string;
  delta?: string | null;
  icon: typeof Target;
  highlight?: 'navy' | 'moss' | 'brass';
}) {
  const accentBorder =
    highlight === 'moss'
      ? 'border-t-moss'
      : highlight === 'brass'
      ? 'border-t-brass'
      : 'border-t-navy';
  const iconColor =
    highlight === 'moss'
      ? 'text-moss'
      : highlight === 'brass'
      ? 'text-brass'
      : 'text-navy';

  return (
    <div className={`rounded-[4px] border border-line border-t-[3px] bg-surface p-4 ${accentBorder}`}>
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-bold uppercase tracking-[0.06em] text-ink-muted">
          {label}
        </span>
        <Icon className={`h-4 w-4 shrink-0 ${iconColor}`} strokeWidth={1.8} />
      </div>
      <div className="mt-2 flex items-baseline gap-2">
        <span className="font-serif text-2xl font-bold tabular-nums text-ink">{value}</span>
        {delta && (
          <span
            className={`font-mono text-[11px] font-bold tabular-nums ${
              delta.startsWith('-') ? 'text-burgundy' : 'text-moss'
            }`}
          >
            {delta}
          </span>
        )}
      </div>
      <div className="mt-1 truncate text-[11.5px] text-ink-muted">{sublabel}</div>
    </div>
  );
}

export function EvalDashboardView() {
  const [data, setData] = useState<EvalResultsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');

  const loadResults = useCallback(async (isRefresh = false, signal?: AbortSignal) => {
    if (isRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setError('');
    try {
      const res = await fetchEvalResults(signal);
      setData(res);
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      setError(
        err instanceof Error
          ? err.message
          : 'Không thể tải kết quả đánh giá từ /api/eval/results.'
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadResults(false, controller.signal);
    return () => controller.abort();
  }, [loadResults]);

  const { entries, baseline, best, hasGenerationMetrics, generationFields, maxLatency } =
    useMemo(() => {
      if (!data) {
        return {
          entries: [] as ConfigEntry[],
          baseline: null as ConfigEntry | null,
          best: null as ConfigEntry | null,
          hasGenerationMetrics: false,
          generationFields: {
            faithfulness: false,
            answer_relevancy: false,
            citation_accuracy: false,
          },
          maxLatency: 1,
        };
      }

      const rawList = Object.entries(data.results);
      let bestKey = rawList[0]?.[0] ?? '';
      let bestTuple: [number, number, number, number] = [-1, -1, -1, -1];

      for (const [key, m] of rawList) {
        const tuple: [number, number, number, number] = [
          m.ndcg_at_5,
          m.refusal_accuracy,
          m.mrr,
          m.recall_at_5,
        ];
        const better =
          tuple[0] > bestTuple[0] ||
          (tuple[0] === bestTuple[0] && tuple[1] > bestTuple[1]) ||
          (tuple[0] === bestTuple[0] &&
            tuple[1] === bestTuple[1] &&
            tuple[2] > bestTuple[2]) ||
          (tuple[0] === bestTuple[0] &&
            tuple[1] === bestTuple[1] &&
            tuple[2] === bestTuple[2] &&
            tuple[3] > bestTuple[3]);
        if (better) {
          bestTuple = tuple;
          bestKey = key;
        }
      }

      const built: ConfigEntry[] = rawList.map(([key, metrics], idx) => {
        const meta = describeConfig(key);
        return {
          key,
          code: meta.code,
          label: meta.label,
          description: meta.description,
          metrics,
          isBaseline: idx === 0,
          isBest: key === bestKey,
        };
      });

      const genFields = {
        faithfulness: built.some((e) => typeof e.metrics.faithfulness === 'number'),
        answer_relevancy: built.some((e) => typeof e.metrics.answer_relevancy === 'number'),
        citation_accuracy: built.some((e) => typeof e.metrics.citation_accuracy === 'number'),
      };

      const maxLat = Math.max(...built.map((e) => e.metrics.avg_latency_ms), 1);

      return {
        entries: built,
        baseline: built[0] ?? null,
        best: built.find((e) => e.isBest) ?? built[built.length - 1] ?? null,
        hasGenerationMetrics:
          genFields.faithfulness || genFields.answer_relevancy || genFields.citation_accuracy,
        generationFields: genFields,
        maxLatency: maxLat,
      };
    }, [data]);

  const columnMax = useMemo(() => {
    const getMax = (fn: (m: EvalMetricSet) => number) =>
      entries.length ? Math.max(...entries.map((e) => fn(e.metrics))) : 0;
    const getNullableMax = (fn: (m: EvalMetricSet) => number | null | undefined) => {
      const vals = entries
        .map((e) => fn(e.metrics))
        .filter((v): v is number => typeof v === 'number');
      return vals.length ? Math.max(...vals) : -1;
    };
    return {
      recall: getMax((m) => m.recall_at_5),
      mrr: getMax((m) => m.mrr),
      ndcg: getMax((m) => m.ndcg_at_5),
      refusal: getMax((m) => m.refusal_accuracy),
      faithfulness: getNullableMax((m) => m.faithfulness),
      relevancy: getNullableMax((m) => m.answer_relevancy),
      citation: getNullableMax((m) => m.citation_accuracy),
    };
  }, [entries]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="text-[10.5px] font-bold uppercase tracking-[0.12em] text-brass">
            Mục 05 · Báo cáo thực nghiệm
          </div>
          <h1 className="mt-1 font-serif text-2xl font-bold leading-tight tracking-tight text-ink sm:text-[32px]">
            Dashboard đánh giá hệ thống RAG
          </h1>
          <p className="mt-1 text-sm text-ink-2">
            Tổng hợp chỉ số Ablation Study (C1 → C4) từ{' '}
            <code className="rounded bg-surface-warm px-1.5 py-0.5 font-mono text-xs text-ink">
              eval/ablation_results.json
            </code>{' '}
            phục vụ đối chiếu trước hội đồng.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadResults(true)}
          disabled={loading || refreshing}
          className="inline-flex shrink-0 items-center gap-2 rounded border border-line-strong bg-surface px-3.5 py-2 text-xs font-semibold text-ink-2 transition hover:border-navy hover:text-navy disabled:opacity-50 sm:text-[13px]"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
          Làm mới số liệu
        </button>
      </div>
    <div className="flex flex-1 flex-col">
      <PageHeader
        eyebrow="MỤC 05 · BÁO CÁO THỰC NGHIỆM"
        title="Dashboard đánh giá hệ thống RAG"
        description="Tổng hợp chỉ số Ablation Study (C1 → C4) từ eval/ablation_results.json phục vụ đối chiếu trước hội đồng."
        action={
          <button
            type="button"
            onClick={() => void loadResults(true)}
            disabled={loading || refreshing}
            className="inline-flex shrink-0 items-center gap-2 rounded-[4px] border border-white/30 bg-white/10 px-3.5 py-2 text-xs font-semibold text-white transition hover:border-gold hover:bg-white/15 hover:text-gold disabled:opacity-50 sm:text-[13px]"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
            Làm mới số liệu
          </button>
        }
      />

      <div className="mx-auto w-full max-w-[1440px] flex-1 space-y-5 px-3.5 py-5 sm:px-6 sm:py-6 lg:px-10 xl:px-12">

      {loading && (
        <div className="flex items-center justify-center gap-2.5 rounded-[4px] border border-line bg-surface px-4 py-14 text-sm text-ink-2">
          <Loader2 className="h-4 w-4 animate-spin text-navy" />
          Đang tải kết quả đánh giá...
        </div>
      )}

      {!loading && error && (
        <div className="border-l-[3px] border-burgundy bg-surface px-4 py-3.5 text-sm text-burgundy shadow-sm">
          <div className="font-semibold">Không đọc được kết quả đánh giá</div>
          <div className="mt-1 text-ink-2">{error}</div>
          <div className="mt-2 text-xs text-ink-muted">
            Hãy đảm bảo Backend đã đăng ký route <code className="font-mono">/api/eval/results</code>{' '}
            và đã chạy <code className="font-mono">python eval/run_ablation.py</code> để sinh file kết
            quả.
          </div>
        </div>
      )}

      {!loading && !error && data && entries.length > 0 && best && baseline && (
        <>
          <section className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 rounded-[4px] border border-line bg-surface-alt px-4 py-3 text-xs text-ink-2">
            <div className="flex flex-wrap items-center gap-x-6 gap-y-1.5">
              <span className="inline-flex items-center gap-1.5">
                <Database className="h-3.5 w-3.5 text-navy" strokeWidth={1.8} />
                Tập dữ liệu:{' '}
                <strong className="font-mono text-ink">{getDatasetName(data.dataset)}</strong>
              </span>
              <span className="tabular-nums">
                Số câu hỏi: <strong className="text-ink">{data.num_questions}</strong>
              </span>
              <span className="tabular-nums">
                Số cấu hình: <strong className="text-ink">{entries.length}</strong>
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Clock className="h-3.5 w-3.5 text-ink-muted" strokeWidth={1.8} />
                Cập nhật:{' '}
                <strong className="tabular-nums text-ink">
                  {formatUpdatedAt(data.updated_at)}
                </strong>
              </span>
            </div>

            <span className="inline-flex items-center gap-1.5 font-semibold text-navy">
              <span className="rounded-[2px] bg-navy-btn px-1.5 py-0.5 font-mono text-[10px] text-white">
                {best.code}
              </span>
              Cấu hình tốt nhất: {best.label}
            </span>
          </section>

          <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <KpiCard
              label="Recall@5"
              value={formatPercent(best.metrics.recall_at_5)}
              delta={formatDelta(best.metrics.recall_at_5, baseline.metrics.recall_at_5, 'percent')}
              sublabel={`So với ${baseline.code}: ${formatPercent(baseline.metrics.recall_at_5)}`}
              icon={Target}
              highlight="navy"
            />
            <KpiCard
              label="MRR"
              value={formatScore(best.metrics.mrr)}
              delta={formatDelta(best.metrics.mrr, baseline.metrics.mrr, 'score')}
              sublabel={`So với ${baseline.code}: ${formatScore(baseline.metrics.mrr)}`}
              icon={BarChart3}
              highlight="navy"
            />
            <KpiCard
              label="NDCG@5"
              value={formatScore(best.metrics.ndcg_at_5)}
              delta={formatDelta(best.metrics.ndcg_at_5, baseline.metrics.ndcg_at_5, 'score')}
              sublabel={`So với ${baseline.code}: ${formatScore(baseline.metrics.ndcg_at_5)}`}
              icon={BarChart3}
              highlight="brass"
            />
            <KpiCard
              label="Refusal Accuracy"
              value={formatPercent(best.metrics.refusal_accuracy)}
              delta={formatDelta(
                best.metrics.refusal_accuracy,
                baseline.metrics.refusal_accuracy,
                'percent'
              )}
              sublabel="Độ chính xác từ chối ngoài phạm vi"
              icon={ShieldCheck}
              highlight="moss"
            />
            <KpiCard
              label="Độ trễ TB"
              value={formatLatency(best.metrics.avg_latency_ms)}
              sublabel={`Cấu hình cơ sở ${baseline.code}: ${formatLatency(
                baseline.metrics.avg_latency_ms
              )}`}
              icon={Clock}
              highlight="brass"
            />
          </section>

          <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <MetricBarCard
              title="Recall@5"
              subtitle="Tỷ lệ tìm thấy đúng văn bản/điều khoản liên quan trong Top 5"
              entries={entries}
              getValue={(m) => m.recall_at_5}
              formatValue={formatPercent}
              accentClass="bg-navy"
            />
            <MetricBarCard
              title="MRR (Mean Reciprocal Rank)"
              subtitle="Thứ hạng trung bình của kết quả đúng đầu tiên"
              entries={entries}
              getValue={(m) => m.mrr}
              formatValue={formatScore}
              accentClass="bg-navy"
            />
            <MetricBarCard
              title="NDCG@5"
              subtitle="Chất lượng xếp hạng có trọng số theo vị trí Top 5"
              entries={entries}
              getValue={(m) => m.ndcg_at_5}
              formatValue={formatScore}
              accentClass="bg-brass"
            />
            <MetricBarCard
              title="Refusal Accuracy"
              subtitle="Khả năng từ chối câu hỏi ngoài phạm vi kho dữ liệu"
              entries={entries}
              getValue={(m) => m.refusal_accuracy}
              formatValue={formatPercent}
              accentClass="bg-moss"
            />
          </section>

          <section className="rounded-[4px] border border-line bg-surface p-4 sm:p-5">
            <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
              <div>
                <h2 className="font-serif text-lg font-bold text-ink">
                  Bảng so sánh chi tiết Ablation Study
                </h2>
                <p className="mt-0.5 text-xs text-ink-muted">
                  Giá trị cao nhất ở từng cột chất lượng được tô đậm. Số liệu lấy trực tiếp từ{' '}
                  <code className="font-mono">GET /api/eval/results</code>.
                </p>
              </div>
              <span className="text-[11px] font-medium text-ink-muted">
                Độ trễ lớn nhất: <span className="font-mono">{formatLatency(maxLatency)}</span>
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full min-w-[680px] border-collapse border-b-[1.5px] border-t-[1.5px] border-navy text-xs">
                <thead>
                  <tr className="border-b border-line-strong text-left text-[10.5px] font-bold uppercase tracking-[0.05em] text-ink-muted">
                    <th className="py-2.5 pr-3">Cấu hình</th>
                    <th className="px-2 py-2.5 text-right font-mono">Recall@5</th>
                    <th className="px-2 py-2.5 text-right font-mono">MRR</th>
                    <th className="px-2 py-2.5 text-right font-mono">NDCG@5</th>
                    <th className="px-2 py-2.5 text-right font-mono">Refusal Acc.</th>
                    {generationFields.faithfulness && (
                      <th className="px-2 py-2.5 text-right font-mono">Faithfulness</th>
                    )}
                    {generationFields.answer_relevancy && (
                      <th className="px-2 py-2.5 text-right font-mono">Ans. Relevancy</th>
                    )}
                    {generationFields.citation_accuracy && (
                      <th className="px-2 py-2.5 text-right font-mono">Citation Acc.</th>
                    )}
                    <th className="py-2.5 pl-2 text-right font-mono">Độ trễ TB</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {entries.map((entry) => {
                    const m = entry.metrics;
                    return (
                      <tr
                        key={entry.key}
                        className={
                          entry.isBest ? 'bg-surface-tint/70' : 'hover:bg-paper/60'
                        }
                      >
                        <td className="py-3 pr-3">
                          <div className="flex flex-wrap items-center gap-2">
                            <span
                              className={`rounded-[2px] px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                                entry.isBest
                                  ? 'bg-navy-btn text-white'
                                  : 'bg-surface-warm text-ink-2'
                              }`}
                            >
                              {entry.code}
                            </span>
                            <span className="font-semibold text-ink">{entry.label}</span>
                            {entry.isBest && (
                              <span className="rounded-[2px] border border-navy/30 bg-navy-soft px-1.5 py-0.5 text-[10px] font-semibold text-navy">
                                Đề xuất
                              </span>
                            )}
                            {entry.isBaseline && !entry.isBest && (
                              <span className="rounded-[2px] border border-line-strong bg-surface px-1.5 py-0.5 text-[10px] font-medium text-ink-muted">
                                Cơ sở
                              </span>
                            )}
                          </div>
                          <div className="mt-0.5 text-[11.5px] text-ink-muted">
                            {entry.description}
                          </div>
                        </td>
                        <td
                          className={`px-2 py-3 text-right font-mono tabular-nums ${
                            m.recall_at_5 === columnMax.recall
                              ? 'font-bold text-navy'
                              : 'text-ink-2'
                          }`}
                        >
                          {formatPercent(m.recall_at_5)}
                        </td>
                        <td
                          className={`px-2 py-3 text-right font-mono tabular-nums ${
                            m.mrr === columnMax.mrr ? 'font-bold text-navy' : 'text-ink-2'
                          }`}
                        >
                          {formatScore(m.mrr)}
                        </td>
                        <td
                          className={`px-2 py-3 text-right font-mono tabular-nums ${
                            m.ndcg_at_5 === columnMax.ndcg
                              ? 'font-bold text-brass'
                              : 'text-ink-2'
                          }`}
                        >
                          {formatScore(m.ndcg_at_5)}
                        </td>
                        <td
                          className={`px-2 py-3 text-right font-mono tabular-nums ${
                            m.refusal_accuracy === columnMax.refusal && m.refusal_accuracy > 0
                              ? 'font-bold text-moss'
                              : 'text-ink-2'
                          }`}
                        >
                          {formatPercent(m.refusal_accuracy)}
                        </td>
                        {generationFields.faithfulness && (
                          <td
                            className={`px-2 py-3 text-right font-mono tabular-nums ${
                              typeof m.faithfulness === 'number' &&
                              m.faithfulness === columnMax.faithfulness
                                ? 'font-bold text-moss'
                                : 'text-ink-2'
                            }`}
                          >
                            {typeof m.faithfulness === 'number'
                              ? formatPercent(m.faithfulness)
                              : '—'}
                          </td>
                        )}
                        {generationFields.answer_relevancy && (
                          <td
                            className={`px-2 py-3 text-right font-mono tabular-nums ${
                              typeof m.answer_relevancy === 'number' &&
                              m.answer_relevancy === columnMax.relevancy
                                ? 'font-bold text-navy'
                                : 'text-ink-2'
                            }`}
                          >
                            {typeof m.answer_relevancy === 'number'
                              ? formatPercent(m.answer_relevancy)
                              : '—'}
                          </td>
                        )}
                        {generationFields.citation_accuracy && (
                          <td
                            className={`px-2 py-3 text-right font-mono tabular-nums ${
                              typeof m.citation_accuracy === 'number' &&
                              m.citation_accuracy === columnMax.citation
                                ? 'font-bold text-brass'
                                : 'text-ink-2'
                            }`}
                          >
                            {typeof m.citation_accuracy === 'number'
                              ? formatPercent(m.citation_accuracy)
                              : '—'}
                          </td>
                        )}
                        <td className="py-3 pl-2 text-right font-mono tabular-nums text-ink-2">
                          {formatLatency(m.avg_latency_ms)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

          {!hasGenerationMetrics && (
            <section className="rounded-[4px] border border-line border-l-[3px] border-l-brass bg-surface-warm/60 px-4 py-3 text-xs text-ink-2">
              <strong className="text-ink">Ghi chú về chỉ số Generation:</strong> Bộ số liệu hiện tại
              bao gồm các chỉ số truy xuất (Recall@5, MRR, NDCG@5), độ chính xác từ chối và độ trễ.
              Khi <code className="font-mono">eval/run_ablation.py</code> bổ sung thêm{' '}
              <code className="font-mono">faithfulness</code>,{' '}
              <code className="font-mono">answer_relevancy</code> hoặc{' '}
              <code className="font-mono">citation_accuracy</code>, bảng trên sẽ tự động hiển thị
              các cột tương ứng.
            </section>
          )}
        </>
      )}
      </div>
    </div>
  );
}
