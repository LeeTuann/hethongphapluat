import logging

from app.config import Settings
from app.rag.retry import call_with_retry
from app.schemas import Citation

logger = logging.getLogger(__name__)

REFUSAL_MESSAGE = (
    "Hiện tại kho văn bản pháp luật nội bộ chưa có điều khoản đủ độ tin cậy để trả lời câu hỏi này. "
    "Hệ thống từ chối suy diễn để tránh ảo giác pháp lý. Bạn có thể nạp thêm văn bản liên quan trong "
    "mục Quản trị tài liệu hoặc bật chế độ tra cứu bổ sung trực tuyến (Corrective RAG)."
)

SYSTEM_PROMPT = (
    "Bạn là trợ lý tra cứu văn bản pháp luật Việt Nam sử dụng Hybrid RAG.\n"
    "Quy tắc bắt buộc:\n"
    "1. CHỈ trả lời dựa trên các đoạn căn cứ được cung cấp bên dưới. Tuyệt đối KHÔNG tự bịa số Điều, Khoản hoặc mức phạt.\n"
    "2. Sau mỗi ý hoặc căn cứ pháp lý, BẮT BUỘC trích dẫn nguồn theo đúng định dạng [Nguồn 1], [Nguồn 2]...\n"
    "3. Nếu câu hỏi là tình huống gồm nhiều hành vi, hãy tách thành từng mục rõ ràng (Hành vi 1, Hành vi 2...).\n"
    "4. Nếu các đoạn căn cứ không đủ để kết luận, hãy nêu rõ giới hạn thay vì suy diễn.\n"
    "5. Trình bày ngắn gọn, rõ ràng, dễ đối chiếu bằng tiếng Việt chuẩn."
)


class LLMService:
    """Sinh câu trả lời kèm trích dẫn (Gemini API hoặc chế độ trích xuất cục bộ mock)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.provider = settings.llm_provider
        self._client = None

        if self.provider == "gemini" and settings.gemini_api_key:
            try:
                from google import genai

                self._client = genai.Client(api_key=settings.gemini_api_key)
            except Exception as exc:
                logger.warning("Không khởi tạo được Gemini LLM client (%s), fallback mock.", exc)
                self.provider = "mock"
        elif self.provider == "gemini":
            logger.warning("Thiếu GEMINI_API_KEY cho LLM gemini, fallback mock.")
            self.provider = "mock"

    def _build_context(self, citations: list[Citation]) -> str:
        blocks: list[str] = []
        for c in citations:
            loc = " - ".join(x for x in [c.so_hieu, c.dieu, c.khoan] if x)
            blocks.append(f"[Nguồn {c.index}] ({loc} | trạng thái: {c.trang_thai}):\n{c.excerpt}")
        return "\n\n".join(blocks)

    def _mock_answer(self, query: str, citations: list[Citation], sub_queries: list[str]) -> str:
        lines: list[str] = [
            "Dưới đây là các căn cứ pháp lý liên quan được truy xuất từ kho dữ liệu "
            "(chế độ trích xuất cục bộ `LLM_PROVIDER=mock` - cấu hình `GEMINI_API_KEY` để LLM tổng hợp tự nhiên):"
        ]
        if len(sub_queries) > 1:
            lines.append("")
            lines.append("**Các ý pháp lý đã phân rã từ tình huống:**")
            for idx, sq in enumerate(sub_queries, start=1):
                lines.append(f"- Ý {idx}: {sq}")

        lines.append("")
        lines.append("**Căn cứ pháp lý trích xuất:**")
        for c in citations:
            loc = " | ".join(x for x in [c.so_hieu, c.dieu, c.khoan] if x)
            snippet = c.excerpt.replace("\n", " ")
            if len(snippet) > 360:
                snippet = snippet[:360].rsplit(" ", 1)[0] + "..."
            lines.append(f"- **{loc}** [Nguồn {c.index}]: {snippet}")

        return "\n".join(lines)

    def generate_answer(
        self, query: str, citations: list[Citation], sub_queries: list[str]
    ) -> str:
        if not citations:
            return REFUSAL_MESSAGE

        if self.provider == "gemini" and self._client is not None:
            try:
                from google.genai import types

                context = self._build_context(citations)
                sub_q_note = (
                    "\nCác truy vấn con đã phân rã: " + " | ".join(sub_queries)
                    if len(sub_queries) > 1
                    else ""
                )
                prompt = (
                    f"{SYSTEM_PROMPT}\n\n"
                    f"Câu hỏi / Tình huống người dùng: {query}{sub_q_note}\n\n"
                    f"=== CÁC ĐOẠN CĂN CỨ TRUY XUẤT ===\n{context}\n\n"
                    "Hãy trả lời có cấu trúc rõ ràng và trích dẫn [Nguồn i]."
                )
                response = call_with_retry(
                    lambda: self._client.models.generate_content(
                        model=self.settings.gemini_model,
                        contents=prompt,
                        config=types.GenerateContentConfig(temperature=0.1),
                    ),
                    max_retries=self.settings.api_max_retries,
                    base_delay=self.settings.api_retry_base_delay,
                    label="gemini.generate_answer",
                )
                text = (response.text or "").strip()
                if text:
                    return text
            except Exception as exc:
                logger.warning("Lỗi gọi Gemini LLM (%s), fallback mock.", exc)

        return self._mock_answer(query, citations, sub_queries)

    def generate_crag_answer(self, query: str) -> tuple[bool, str]:
        """
        Nhánh mở rộng Corrective RAG (CRAG): chỉ kích hoạt khi kho nội bộ không đủ căn cứ
        và người dùng bật enable_crag=True. Sử dụng Google Search Grounding (ưu tiên vbpl.vn, vanban.chinhphu.vn).
        """
        if self.provider == "gemini" and self._client is not None:
            try:
                from google.genai import types

                prompt = (
                    "Kho văn bản nội bộ hiện chưa có đủ căn cứ cho câu hỏi sau. "
                    "Hãy tìm kiếm trên các nguồn pháp luật Việt Nam chính thống "
                    "(ưu tiên site:vbpl.vn hoặc site:vanban.chinhphu.vn) và tóm tắt ngắn gọn "
                    "kèm tên/số hiệu văn bản, trạng thái hiệu lực và cảnh báo rõ đây là "
                    "[Nguồn tra cứu trực tuyến].\n\n"
                    f"Câu hỏi: {query}"
                )
                response = call_with_retry(
                    lambda: self._client.models.generate_content(
                        model=self.settings.gemini_model,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            temperature=0.1,
                            tools=[types.Tool(google_search=types.GoogleSearch())],
                        ),
                    ),
                    max_retries=self.settings.api_max_retries,
                    base_delay=self.settings.api_retry_base_delay,
                    label="gemini.generate_crag_answer",
                )
                text = (response.text or "").strip()
                if text:
                    return True, f"**[Nguồn tra cứu trực tuyến - Corrective RAG]**\n\n{text}"
            except Exception as exc:
                logger.warning("Lỗi CRAG Google Search Grounding (%s).", exc)

        return False, REFUSAL_MESSAGE
