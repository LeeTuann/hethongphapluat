import json
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app.config import PROJECT_ROOT
from app.schemas import EvalMetricSet, EvalResultsResponse

router = APIRouter(prefix="/eval", tags=["Evaluation"])

EVAL_RESULTS_PATH = PROJECT_ROOT / "eval" / "ablation_results.json"


@router.get("/results", response_model=EvalResultsResponse)
def get_eval_results() -> EvalResultsResponse:
    if not EVAL_RESULTS_PATH.exists():
        raise HTTPException(
            status_code=404,
            detail="Chưa có file eval/ablation_results.json. Hãy chạy eval/run_ablation.py trước.",
        )

    try:
        raw = json.loads(EVAL_RESULTS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Không đọc được file kết quả đánh giá: {exc}",
        ) from exc

    raw_results = raw.get("results")
    if not isinstance(raw_results, dict) or not raw_results:
        raise HTTPException(
            status_code=422,
            detail="Định dạng eval/ablation_results.json không hợp lệ (thiếu trường 'results').",
        )

    parsed_results: dict[str, EvalMetricSet] = {
        config_name: EvalMetricSet(**metrics)
        for config_name, metrics in raw_results.items()
        if isinstance(metrics, dict)
    }

    mtime = EVAL_RESULTS_PATH.stat().st_mtime
    updated_at = datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()

    return EvalResultsResponse(
        dataset=str(raw.get("dataset", "")),
        num_questions=int(raw.get("num_questions", 0)),
        updated_at=updated_at,
        results=parsed_results,
    )