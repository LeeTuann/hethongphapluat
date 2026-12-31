"""
Script thực nghiệm đối chứng (Ablation Study) 4 cấu hình Hybrid RAG:
  1. C1_Naive_Fixed_Vector
  2. C2_Structure_Vector
  3. C3_Structure_Hybrid_RRF
  4. C4_Full_Hybrid_Rerank_Decomp

Chạy trên kho dữ liệu thật (tái sử dụng cache embedding trong SQLite, không ghi chat_logs):
    backend\\.venv\\Scripts\\python.exe eval\\run_ablation.py --sqlite-path data\\legal_rag.db --embedding local_onnx --dataset data\\eval\\golden_dataset.json --verbose
"""

import argparse
import asyncio
import json
import math
import re
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.db.store import MetadataStore
from app.rag.pipeline import LegalRAGPipeline
from app.schemas import ChatRequest, RetrievedChunkScore


def _extract_article_hit(
    chunk: RetrievedChunkScore,
    expected_articles: list[str],
    expected_docs: list[str] | None = None,
) -> str | None:
    if expected_docs:
        allowed_docs = {s.strip().upper() for s in expected_docs if s.strip()}
        if allowed_docs and chunk.so_hieu.strip().upper() not in allowed_docs:
            return None
    if chunk.dieu and chunk.dieu in expected_articles:
        return chunk.dieu
    text_lower = chunk.content.lower()
    for art in expected_articles:
        if re.search(rf"\b{re.escape(art.lower())}\b", text_lower):
            return art
    return None


def _compute_metrics_for_query(
    chunks: list[RetrievedChunkScore],
    expected_articles: list[str],
    k: int = 5,
    expected_docs: list[str] | None = None,
) -> tuple[float, float, float]:
    if not expected_articles:
        return 1.0, 1.0, 1.0

    top = chunks[:k]
    found: set[str] = set()
    first_hit_rank: int | None = None
    dcg = 0.0

    for rank, c in enumerate(top, start=1):
        art = _extract_article_hit(c, expected_articles, expected_docs=expected_docs)
        if art is not None and art not in found:
            found.add(art)
            if first_hit_rank is None:
                first_hit_rank = rank
            dcg += 1.0 / math.log2(rank + 1)

    recall = len(found) / len(expected_articles)
    mrr = (1.0 / first_hit_rank) if first_hit_rank else 0.0
    ideal_hits = min(len(expected_articles), k)
    idcg = sum(1.0 / math.log2(r + 1) for r in range(1, ideal_hits + 1))
    ndcg = (dcg / idcg) if idcg > 0 else 0.0
    return recall, mrr, ndcg


async def _run_eval_loop(
    pipeline: LegalRAGPipeline,
    dataset: list[dict],
    verbose: bool = False,
) -> dict[str, dict[str, float]]:
    configs = [
        "C1_Naive_Fixed_Vector",
        "C2_Structure_Vector",
        "C3_Structure_Hybrid_RRF",
        "C4_Full_Hybrid_Rerank_Decomp",
    ]

    summary: dict[str, dict[str, float]] = {}

    for cfg in configs:
        recalls: list[float] = []
        mrrs: list[float] = []
        ndcgs: list[float] = []
        refusal_checks: list[int] = []
        latencies: list[float] = []

        cat_recalls: dict[str, list[float]] = defaultdict(list)
        cat_refusals: dict[str, list[int]] = defaultdict(list)
        misses: list[str] = []

        for item in dataset:
            qid = str(item.get("id", "?"))
            cat = str(item.get("category", "uncategorized"))
            q = item["question"]
            expected_docs = item.get("expected_doc_so_hieu", [])
            expected_articles = item.get("expected_articles", [])
            should_refuse = bool(item.get("should_refuse", False))
            only_effective = bool(item.get("only_effective", True))

            t0 = time.perf_counter()
            refused = False
            if cfg == "C1_Naive_Fixed_Vector":
                chunks = pipeline.retriever.search(q, "fixed", "vector", only_effective, 5, "")
            elif cfg == "C2_Structure_Vector":
                chunks = pipeline.retriever.search(q, "structure", "vector", only_effective, 5, "")
            elif cfg == "C3_Structure_Hybrid_RRF":
                chunks = pipeline.retriever.search(q, "structure", "hybrid", only_effective, 5, "")
            else:
                resp = await pipeline.answer(
                    ChatRequest(
                        query=q,
                        mode="hybrid",
                        linh_vuc="",
                        only_effective=only_effective,
                        enable_crag=False,
                        top_k=5,
                    ),
                    log=False,
                )
                refused = resp.refused
                chunks = [] if refused else resp.retrieved_chunks
            latencies.append((time.perf_counter() - t0) * 1000.0)

            if should_refuse:
                ok = 1 if refused else 0
                refusal_checks.append(ok)
                cat_refusals[cat].append(ok)
                if verbose and cfg == "C4_Full_Hybrid_Rerank_Decomp" and not ok:
                    top_preview = [(c.so_hieu, c.dieu, round(c.rerank_score, 3)) for c in chunks[:2]]
                    misses.append(f"  [FALSE_ANSWER] {qid} ({cat}): {q[:70]} -> {top_preview}")
            else:
                r, m, n = _compute_metrics_for_query(
                    chunks, expected_articles, k=5, expected_docs=expected_docs
                )
                recalls.append(r)
                mrrs.append(m)
                ndcgs.append(n)
                cat_recalls[cat].append(r)
                if verbose and cfg == "C4_Full_Hybrid_Rerank_Decomp" and r < 1.0:
                    tag = "FALSE_REFUSE" if refused else f"RECALL={r:.2f}"
                    got = [(c.so_hieu, c.dieu, round(c.rerank_score, 3)) for c in chunks[:5]]
                    misses.append(
                        f"  [{tag}] {qid} ({cat}): exp={list(zip(expected_docs, expected_articles))} got={got}"
                    )

        summary[cfg] = {
            "recall_at_5": round(sum(recalls) / len(recalls), 4) if recalls else 0.0,
            "mrr": round(sum(mrrs) / len(mrrs), 4) if mrrs else 0.0,
            "ndcg_at_5": round(sum(ndcgs) / len(ndcgs), 4) if ndcgs else 0.0,
            "refusal_accuracy": (
                round(sum(refusal_checks) / len(refusal_checks), 4) if refusal_checks else 0.0
            ),
            "avg_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
        }

        if verbose and cfg == "C4_Full_Hybrid_Rerank_Decomp":
            print("\n=== CHI TIẾT THEO NHÓM (C4) ===")
            for cat in sorted(set(cat_recalls) | set(cat_refusals)):
                if cat in cat_recalls:
                    vals = cat_recalls[cat]
                    print(f"  {cat:24s}: Recall@5={sum(vals)/len(vals):.4f} ({len(vals)} câu)")
                if cat in cat_refusals:
                    vals = cat_refusals[cat]
                    print(f"  {cat:24s}: RefusalAcc={sum(vals)/len(vals):.4f} ({len(vals)} câu)")
            if misses:
                print(f"\n=== CÁC CÂU CHƯA ĐẠT TUYỆT ĐỐI ({len(misses)}) ===")
                for line in misses:
                    print(line)

    return summary


async def evaluate(
    corpus: str = "sample",
    embedding: str = "local_hash",
    reranker: str = "lexical",
    threshold: float = 0.22,
    dataset_override: str | None = None,
    sqlite_path: str | None = None,
    verbose: bool = False,
) -> None:
    dataset_path = (
        Path(dataset_override).resolve()
        if dataset_override
        else PROJECT_ROOT / "data" / "eval" / "golden_dataset.sample.json"
    )
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))

    if sqlite_path:
        db_path = Path(sqlite_path).resolve()
        if not db_path.exists():
            raise FileNotFoundError(f"Không tìm thấy cơ sở dữ liệu SQLite: {db_path}")
        settings = Settings(
            sqlite_path=str(db_path),
            vector_backend="memory",
            embedding_provider=embedding,  # type: ignore[arg-type]
            reranker_provider=reranker,  # type: ignore[arg-type]
            rerank_confidence_threshold=threshold,
            llm_provider="mock",
            enable_crag_default=False,
            tavily_api_key="",
            serper_api_key="",
            brave_search_api_key="",
        )
        store = MetadataStore(settings.resolve_sqlite_path())
        pipeline = LegalRAGPipeline(settings=settings, store=store)
        doc_count = len(store.list_documents())
        corpus_label = f"sqlite:{db_path.name}"
        print(
            f"Đã nạp {doc_count} văn bản từ {db_path} "
            f"(embedding={embedding}, reranker={reranker}, threshold={threshold})."
        )
        summary = await _run_eval_loop(pipeline, dataset, verbose=verbose)
    else:
        with tempfile.TemporaryDirectory() as tmp_dir:
            settings = Settings(
                sqlite_path=str(Path(tmp_dir) / "eval.db"),
                vector_backend="memory",
                embedding_provider=embedding,  # type: ignore[arg-type]
                reranker_provider=reranker,  # type: ignore[arg-type]
                rerank_confidence_threshold=threshold,
                llm_provider="mock",
                enable_crag_default=False,
                tavily_api_key="",
                serper_api_key="",
                brave_search_api_key="",
            )
            store = MetadataStore(settings.resolve_sqlite_path())
            pipeline = LegalRAGPipeline(settings=settings, store=store)
            if corpus == "official":
                pipeline.seed_official_corpus()
            else:
                pipeline.seed_sample_documents()
            doc_count = len(store.list_documents())
            corpus_label = corpus
            summary = await _run_eval_loop(pipeline, dataset, verbose=verbose)

    try:
        dataset_label = dataset_path.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        dataset_label = str(dataset_path)

    out_path = PROJECT_ROOT / "eval" / "ablation_results.json"
    out_path.write_text(
        json.dumps(
            {
                "dataset": dataset_label,
                "num_questions": len(dataset),
                "corpus": corpus_label,
                "document_count": doc_count,
                "embedding": embedding,
                "reranker": reranker,
                "threshold": threshold,
                "results": summary,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"\n=== KẾT QUẢ ABLATION STUDY ({len(dataset)} CÂU | {doc_count} VĂN BẢN) ===")
    print("| Cấu hình | Recall@5 | MRR | NDCG@5 | Refusal Acc | Latency (ms) |")
    print("| :--- | :---: | :---: | :---: | :---: | :---: |")
    for cfg, m in summary.items():
        print(
            f"| {cfg} | {m['recall_at_5']:.4f} | {m['mrr']:.4f} | {m['ndcg_at_5']:.4f} "
            f"| {m['refusal_accuracy']:.2%} | {m['avg_latency_ms']:.2f} |"
        )
    print(f"\nĐã lưu báo cáo JSON tại: {out_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chạy Ablation Study 4 cấu hình Hybrid RAG.")
    parser.add_argument("--corpus", choices=("sample", "official"), default="sample")
    parser.add_argument("--sqlite-path", default=None)
    parser.add_argument("--embedding", choices=("local_hash", "local_onnx"), default="local_hash")
    parser.add_argument("--reranker", choices=("lexical", "local_onnx"), default="lexical")
    parser.add_argument("--threshold", type=float, default=0.22)
    parser.add_argument("--dataset", default=None)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    asyncio.run(
        evaluate(
            corpus=args.corpus,
            embedding=args.embedding,
            reranker=args.reranker,
            threshold=args.threshold,
            dataset_override=args.dataset,
            sqlite_path=args.sqlite_path,
            verbose=args.verbose,
        )
    )
