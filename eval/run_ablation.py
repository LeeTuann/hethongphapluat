"""
Script thực nghiệm đối chứng (Ablation Study) 4 cấu hình Hybrid RAG:
  1. C1_Naive_Fixed_Vector
  2. C2_Structure_Vector
  3. C3_Structure_Hybrid_RRF
  4. C4_Full_Hybrid_Rerank_Decomp

Chạy từ thư mục gốc dự án:
    backend\\.venv\\Scripts\\python.exe eval\\run_ablation.py
"""

import argparse
import asyncio
import json
import math
import re
import sys
import tempfile
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.db.store import MetadataStore
from app.rag.pipeline import LegalRAGPipeline
from app.schemas import ChatRequest, RetrievedChunkScore


def _extract_article_hit(chunk: RetrievedChunkScore, expected_articles: list[str]) -> str | None:
    if chunk.dieu and chunk.dieu in expected_articles:
        return chunk.dieu
    text_lower = chunk.content.lower()
    for art in expected_articles:
        if re.search(rf"\b{re.escape(art.lower())}\b", text_lower):
            return art
    return None


def _compute_metrics_for_query(
    chunks: list[RetrievedChunkScore], expected_articles: list[str], k: int = 5
) -> tuple[float, float, float]:
    if not expected_articles:
        return 1.0, 1.0, 1.0

    top = chunks[:k]
    found: set[str] = set()
    first_hit_rank: int | None = None
    dcg = 0.0
    matched_binary: list[int] = []

    for rank, c in enumerate(top, start=1):
        art = _extract_article_hit(c, expected_articles)
        if art is not None and art not in found:
            found.add(art)
            if first_hit_rank is None:
                first_hit_rank = rank
            dcg += 1.0 / math.log2(rank + 1)
            matched_binary.append(1)
        else:
            matched_binary.append(0)

    recall = len(found) / len(expected_articles)
    mrr = (1.0 / first_hit_rank) if first_hit_rank else 0.0
    ideal_hits = min(len(expected_articles), k)
    idcg = sum(1.0 / math.log2(r + 1) for r in range(1, ideal_hits + 1))
    ndcg = (dcg / idcg) if idcg > 0 else 0.0
    return recall, mrr, ndcg


async def evaluate(
    corpus: str = "sample",
    embedding: str = "local_hash",
    threshold: float = 0.22,
    dataset_override: str | None = None,
) -> None:
    dataset_path = (
        Path(dataset_override).resolve()
        if dataset_override
        else PROJECT_ROOT / "data" / "eval" / "golden_dataset.sample.json"
    )
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as tmp_dir:
        settings = Settings(
            sqlite_path=str(Path(tmp_dir) / "eval.db"),
            vector_backend="memory",
            embedding_provider=embedding,  # type: ignore[arg-type]
            reranker_provider="lexical",
            rerank_confidence_threshold=threshold,
            llm_provider="mock",
        )
        store = MetadataStore(settings.resolve_sqlite_path())
        pipeline = LegalRAGPipeline(settings=settings, store=store)
        if corpus == "official":
            pipeline.seed_official_corpus()
        else:
            pipeline.seed_sample_documents()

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

            for item in dataset:
                q = item["question"]
                expected_articles = item.get("expected_articles", [])
                should_refuse = bool(item.get("should_refuse", False))
                only_effective = bool(item.get("only_effective", True))

                t0 = time.perf_counter()
                refused = False
                if cfg == "C1_Naive_Fixed_Vector":
                    chunks = pipeline.retriever.search(q, "fixed", "vector", only_effective, 5)
                elif cfg == "C2_Structure_Vector":
                    chunks = pipeline.retriever.search(q, "structure", "vector", only_effective, 5)
                elif cfg == "C3_Structure_Hybrid_RRF":
                    chunks = pipeline.retriever.search(q, "structure", "hybrid", only_effective, 5)
                else:
                    resp = await pipeline.answer(
                        ChatRequest(query=q, mode="hybrid", only_effective=only_effective, top_k=5),
                        log=False,
                    )
                    chunks = resp.retrieved_chunks
                    refused = resp.refused
                latencies.append((time.perf_counter() - t0) * 1000.0)

                if should_refuse:
                    refusal_checks.append(1 if refused else 0)
                else:
                    r, m, n = _compute_metrics_for_query(chunks, expected_articles, k=5)
                    recalls.append(r)
                    mrrs.append(m)
                    ndcgs.append(n)

            summary[cfg] = {
                "recall_at_5": round(sum(recalls) / len(recalls), 4) if recalls else 0.0,
                "mrr": round(sum(mrrs) / len(mrrs), 4) if mrrs else 0.0,
                "ndcg_at_5": round(sum(ndcgs) / len(ndcgs), 4) if ndcgs else 0.0,
                "refusal_accuracy": (
                    round(sum(refusal_checks) / len(refusal_checks), 4) if refusal_checks else 0.0
                ),
                "avg_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
            }

    try:
        dataset_label = str(dataset_path.relative_to(PROJECT_ROOT))
    except ValueError:
        dataset_label = str(dataset_path)

    out_path = PROJECT_ROOT / "eval" / "ablation_results.json"
    out_path.write_text(
        json.dumps(
            {
                "dataset": dataset_label,
                "num_questions": len(dataset),
                "results": summary,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\n=== KẾT QUẢ ABLATION STUDY (DỮ LIỆU MẪU) ===")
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
    parser.add_argument("--embedding", choices=("local_hash", "local_onnx"), default="local_hash")
    parser.add_argument("--threshold", type=float, default=0.22)
    parser.add_argument("--dataset", default=None)
    args = parser.parse_args()
    asyncio.run(
        evaluate(
            corpus=args.corpus,
            embedding=args.embedding,
            threshold=args.threshold,
            dataset_override=args.dataset,
        )
    )
