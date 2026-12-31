import logging
import re
import time

import httpx

from app.config import Settings
from app.rag.retry import call_with_retry
from app.rag.tokenizer import normalize_text
from app.rag.web_search import WebSearchResult, WebSearchService
from app.schemas import Citation

logger = logging.getLogger(__name__)

REFUSAL_MESSAGE = (
    "Hiện tại kho văn bản pháp luật nội bộ chưa có điều khoản đủ độ tin cậy để trả lời câu hỏi này. "
    "Hệ thống từ chối suy diễn để tránh ảo giác pháp lý. Bạn có thể nạp thêm văn bản liên quan trong "
    "mục Quản trị tài liệu hoặc bật chế độ tra cứu bổ sung trực tuyến (Corrective RAG)."
)

CRAG_QUOTA_REFUSAL_MESSAGE = (
    "Hiện tại kho văn bản pháp luật nội bộ chưa có điều khoản đủ độ tin cậy để trả lời câu hỏi này. "
    "Chế độ tra cứu mở rộng trực tuyến (Corrective RAG) đã được bật nhưng tạm thời không thực hiện được "
    "do API Google Search Grounding đã hết hạn mức (HTTP 429). Bạn có thể bổ sung TAVILY_API_KEY "
    "(miễn phí 1.000 lượt/tháng tại tavily.com) hoặc SERPER_API_KEY vào file .env để tra cứu web độc lập, "
    "hoặc nạp trực tiếp văn bản liên quan trong mục Kho văn bản."
)

CRAG_WEB_SYSTEM_PROMPT = (
    "Bạn là trợ lý tra cứu pháp luật Việt Nam đang ở chế độ Corrective RAG (tra cứu web bổ sung).\n"
    "Quy tắc bắt buộc:\n"
    "1. CHỈ tóm tắt dựa trên các đoạn kết quả tìm kiếm web được cung cấp bên dưới. Tuyệt đối KHÔNG tự bịa số Điều, Khoản, mức phạt hay hiệu lực.\n"
    "2. Nếu các kết quả tìm kiếm KHÔNG chứa quy định pháp luật thực tế để trả lời câu hỏi "
    "(ví dụ câu hỏi giả tưởng không có trong thực tế hoặc kết quả lệch chủ đề), "
    "hãy bắt đầu câu trả lời bằng đúng nhãn [KHÔNG_ĐỦ_CĂN_CỨ] rồi giải thích ngắn gọn.\n"
    "3. Nếu có thông tin liên quan, nêu rõ tên/số hiệu văn bản, tình trạng hiệu lực (nếu có trong đoạn trích) "
    "và dẫn nguồn bằng [Web 1], [Web 2]... bằng tiếng Việt ngắn gọn, rõ ràng."
)

CRAG_UNAVAILABLE_REFUSAL_MESSAGE = (
    "Hiện tại kho văn bản pháp luật nội bộ chưa có điều khoản đủ độ tin cậy để trả lời câu hỏi này. "
    "Chế độ tra cứu mở rộng trực tuyến (Corrective RAG) đã được bật nhưng tạm thời gặp sự cố kết nối "
    "hoặc quá thời gian chờ. Vui lòng thử lại sau hoặc nạp trực tiếp văn bản liên quan trong mục Kho văn bản."
)

SYSTEM_PROMPT = (
    "Bạn là trợ lý tra cứu văn bản pháp luật Việt Nam sử dụng Hybrid RAG.\n"
    "Quy tắc bắt buộc:\n"
    "1. CHỈ trả lời dựa trên các đoạn căn cứ được cung cấp bên dưới. Tuyệt đối KHÔNG tự bịa số Điều, Khoản hoặc mức phạt.\n"
    "2. Sau mỗi ý hoặc căn cứ pháp lý, BẮT BUỘC trích dẫn nguồn theo đúng định dạng [Nguồn 1], [Nguồn 2]...\n"
    "3. Nếu câu hỏi là tình huống gồm nhiều hành vi, hãy tách thành từng mục rõ ràng (Hành vi 1, Hành vi 2...).\n"
    "4. CHỈ bắt đầu bằng nhãn [KHÔNG_ĐỦ_CĂN_CỨ] khi TẤT CẢ các đoạn căn cứ đều thuộc lĩnh vực khác hoặc hoàn toàn KHÔNG trả lời được bất kỳ ý nào của câu hỏi. Nếu trả lời được ít nhất 1 ý từ [Nguồn i], TUYỆT ĐỐI KHÔNG dùng nhãn [KHÔNG_ĐỦ_CĂN_CỨ]: hãy trả lời rõ phần có căn cứ kèm [Nguồn i], rồi nêu ngắn gọn giới hạn cho phần còn thiếu.\n"
    "5. Trình bày ngắn gọn, rõ ràng, dễ đối chiếu bằng tiếng Việt chuẩn."
)

UNGROUNDED_MARKER_RE = re.compile(r"\[\s*kh[ôo]ng[_\s]+đ[ủu][_\s]+c[ăa]n[_\s]+c[ứu]\s*\]", re.IGNORECASE)
CITATION_REF_RE = re.compile(r"\[\s*nguồn\s+\d+", re.IGNORECASE)
_SUBSTANTIVE_ANSWER_HINTS: tuple[str, ...] = (
    "phạt tiền",
    "phạt tù",
    "phạt cảnh cáo",
    "đồng",
    "trừ ",
    "tạm giữ",
    "tước quyền",
    "quy định như sau",
    "dưới đây là",
    "cụ thể",
    "thời hạn",
    "bồi thường",
    "có thể bị",
)
UNGROUNDED_PHRASES: tuple[str, ...] = (
    "hoàn toàn không chứa thông tin",
    "hoàn toàn không chứa quy định",
    "không chứa bất kỳ thông tin hay quy định",
    "không chứa bất kỳ quy định pháp luật nào liên quan",
)


def is_ungrounded_llm_answer(answer_text: str) -> tuple[bool, str]:
    """Phát hiện khi LLM kết luận toàn bộ căn cứ truy xuất được không liên quan câu hỏi."""
    raw = (answer_text or "").strip()
    if not raw:
        return False, raw

    has_marker = bool(UNGROUNDED_MARKER_RE.search(raw))
    norm = normalize_text(raw)
    has_phrase = any(phrase in norm for phrase in UNGROUNDED_PHRASES)
    if not has_marker and not has_phrase:
        return False, raw

    cleaned = UNGROUNDED_MARKER_RE.sub("", raw).lstrip(" :-\t\r\n").strip()
    if has_marker and not has_phrase:
        citations_found = CITATION_REF_RE.findall(cleaned)
        cleaned_norm = normalize_text(cleaned)
        if citations_found and (
            len(citations_found) >= 2
            or (len(cleaned) >= 180 and any(h in cleaned_norm for h in _SUBSTANTIVE_ANSWER_HINTS))
        ):
            return False, cleaned

    return True, cleaned

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"


def _call_openai_compatible(
    url: str,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    extra_headers: dict[str, str] | None = None,
    timeout_seconds: float = 30.0,
) -> str:
    """Gọi endpoint chuẩn OpenAI Chat Completions (dùng chung cho Groq & OpenRouter miễn phí)."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if extra_headers:
        headers.update(extra_headers)
    payload = {
        "model": model,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    with httpx.Client(timeout=httpx.Timeout(timeout_seconds, connect=8.0)) as client:
        resp = client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    choices = data.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    return str(message.get("content") or "").strip()


def _call_ollama(
    ollama_url: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
) -> str:
    """Gọi Ollama chạy local tại máy (fail-fast khi cổng 11434 chưa bật)."""
    endpoint = f"{ollama_url.rstrip('/')}/api/chat"
    payload = {
        "model": model,
        "stream": False,
        "options": {"temperature": 0.1},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    with httpx.Client(timeout=httpx.Timeout(45.0, connect=1.5)) as client:
        resp = client.post(endpoint, json=payload)
        resp.raise_for_status()
        data = resp.json()
    message = data.get("message") or {}
    return str(message.get("content") or "").strip()


class LLMService:
    """
    Sinh câu trả lời kèm trích dẫn với chuỗi dự phòng tự động miễn phí đa tầng:
    Gemini (xoay nhiều key + fallback model lite) -> Groq -> OpenRouter -> Ollama local -> mock.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.provider = settings.llm_provider
        self.last_used_provider = settings.llm_provider
        self.last_crag_error = ""
        self.web_search = WebSearchService(settings)
        self._gemini_clients: list = []
        self._active_gemini_idx = 0

        gemini_keys = settings.get_gemini_api_keys()
        if gemini_keys and (
            self.provider == "gemini" or "gemini" in settings.get_llm_fallback_order()
        ):
            try:
                from google import genai
                from google.genai import types

                timeout_ms = int(max(5.0, float(settings.llm_timeout_seconds)) * 1000)
                http_opts = types.HttpOptions(timeout=timeout_ms)
                self._gemini_clients = [
                    genai.Client(api_key=key, http_options=http_opts) for key in gemini_keys
                ]
            except Exception as exc:
                logger.warning("Không khởi tạo được Gemini LLM client (%s).", exc)
        elif self.provider == "gemini":
            logger.warning("Thiếu GEMINI_API_KEY cho LLM gemini, sẽ chuyển sang chuỗi dự phòng.")

    def _build_context(self, citations: list[Citation]) -> str:
        blocks: list[str] = []
        for c in citations:
            loc = " - ".join(x for x in [c.so_hieu, c.dieu, c.khoan] if x)
            blocks.append(f"[Nguồn {c.index}] ({loc} | trạng thái: {c.trang_thai}):\n{c.excerpt}")
        return "\n\n".join(blocks)

    def _build_user_prompt(self, query: str, citations: list[Citation], sub_queries: list[str]) -> str:
        context = self._build_context(citations)
        sub_q_note = (
            "\nCác truy vấn con đã phân rã: " + " | ".join(sub_queries)
            if len(sub_queries) > 1
            else ""
        )
        return (
            f"Câu hỏi / Tình huống người dùng: {query}{sub_q_note}\n\n"
            f"=== CÁC ĐOẠN CĂN CỨ TRUY XUẤT ===\n{context}\n\n"
            "Hãy trả lời có cấu trúc rõ ràng và trích dẫn [Nguồn i]."
        )

    def _mock_answer(self, query: str, citations: list[Citation], sub_queries: list[str]) -> str:
        lines: list[str] = [
            "Dưới đây là các căn cứ pháp lý liên quan được truy xuất từ kho dữ liệu "
            "(chế độ trích xuất cục bộ `mock` - cấu hình `GEMINI_API_KEY`, `GROQ_API_KEY`, "
            "`OPENROUTER_API_KEY` hoặc bật `Ollama` để LLM tổng hợp tự nhiên):"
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

    def _candidate_chain(self) -> list[str]:
        chain: list[str] = [self.provider]
        for item in self.settings.get_llm_fallback_order():
            if item not in chain:
                chain.append(item)
        if "mock" not in chain:
            chain.append("mock")
        return chain

    def _has_non_mock_fallback(self, current: str, chain: list[str]) -> bool:
        try:
            pos = chain.index(current)
        except ValueError:
            return False
        return any(p != "mock" for p in chain[pos + 1 :])

    def _gemini_models_list(self) -> list[str]:
        models: list[str] = [self.settings.gemini_model]
        fb = (self.settings.gemini_fallback_model or "").strip()
        if fb and fb not in models:
            models.append(fb)
        return models

    def _try_gemini(
        self,
        full_prompt: str,
        has_fallback: bool,
    ) -> tuple[str, str]:
        if not self._gemini_clients:
            return "", ""

        from google.genai import types

        models = self._gemini_models_list()
        n_clients = len(self._gemini_clients)
        fast_fail = n_clients > 1 or len(models) > 1 or has_fallback
        retries = 1 if fast_fail else self.settings.api_max_retries

        for m_idx, model_name in enumerate(models):
            for offset in range(n_clients):
                c_idx = (self._active_gemini_idx + offset) % n_clients
                client = self._gemini_clients[c_idx]
                try:
                    response = call_with_retry(
                        lambda c=client, m=model_name: c.models.generate_content(
                            model=m,
                            contents=full_prompt,
                            config=types.GenerateContentConfig(temperature=0.1),
                        ),
                        max_retries=retries,
                        base_delay=self.settings.api_retry_base_delay,
                        label=f"gemini.generate_answer[{model_name}/key#{c_idx + 1}]",
                    )
                    text = (response.text or "").strip()
                    if text:
                        self._active_gemini_idx = c_idx
                        label = "gemini" if m_idx == 0 else f"gemini:{model_name} (fallback)"
                        return text, label
                except Exception as exc:
                    logger.warning(
                        "Lỗi Gemini LLM (model=%s, key#%d: %s), thử phương án kế tiếp.",
                        model_name,
                        c_idx + 1,
                        exc,
                    )
        return "", ""

    @property
    def crag_search_provider(self) -> str:
        return self.web_search.active_provider

    def _try_groq(
        self, user_prompt: str, is_fallback: bool, system_prompt: str = SYSTEM_PROMPT
    ) -> tuple[str, str]:
        api_key = (self.settings.groq_api_key or "").strip()
        if not api_key:
            return "", ""
        try:
            text = call_with_retry(
                lambda: _call_openai_compatible(
                    GROQ_CHAT_URL,
                    api_key,
                    self.settings.groq_model,
                    system_prompt,
                    user_prompt,
                ),
                max_retries=1 if is_fallback else self.settings.api_max_retries,
                base_delay=self.settings.api_retry_base_delay,
                label="groq.chat",
            )
            if text:
                return text, "groq (fallback)" if is_fallback else "groq"
        except Exception as exc:
            logger.warning("Lỗi gọi Groq LLM (%s), chuyển tầng dự phòng.", exc)
        return "", ""

    def _try_openrouter(
        self, user_prompt: str, is_fallback: bool, system_prompt: str = SYSTEM_PROMPT
    ) -> tuple[str, str]:
        api_key = (self.settings.openrouter_api_key or "").strip()
        if not api_key:
            return "", ""
        try:
            text = call_with_retry(
                lambda: _call_openai_compatible(
                    OPENROUTER_CHAT_URL,
                    api_key,
                    self.settings.openrouter_model,
                    system_prompt,
                    user_prompt,
                    extra_headers={"X-Title": "VN Legal Hybrid RAG"},
                ),
                max_retries=1 if is_fallback else self.settings.api_max_retries,
                base_delay=self.settings.api_retry_base_delay,
                label="openrouter.chat",
            )
            if text:
                return text, "openrouter (fallback)" if is_fallback else "openrouter"
        except Exception as exc:
            logger.warning("Lỗi gọi OpenRouter LLM (%s), chuyển tầng dự phòng.", exc)
        return "", ""

    def _try_ollama(
        self, user_prompt: str, is_fallback: bool, system_prompt: str = SYSTEM_PROMPT
    ) -> tuple[str, str]:
        try:
            text = _call_ollama(
                self.settings.ollama_url,
                self.settings.ollama_model,
                system_prompt,
                user_prompt,
            )
            if text:
                return text, "ollama (fallback)" if is_fallback else "ollama"
        except Exception as exc:
            logger.debug("Ollama local chưa sẵn sàng (%s), bỏ qua.", exc)
        return "", ""

    def _generate_raw_with_chain(self, system_prompt: str, user_prompt: str) -> tuple[str, str]:
        full_prompt = f"{system_prompt}\n\n{user_prompt}"
        chain = [p for p in self._candidate_chain() if p != "mock"]
        for provider_name in chain:
            is_fallback = provider_name != self.provider
            text = ""
            used_label = ""
            if provider_name == "gemini":
                has_fb = self._has_non_mock_fallback(provider_name, [*chain, "mock"])
                text, used_label = self._try_gemini(full_prompt, has_fallback=has_fb)
                if used_label == "gemini" and is_fallback:
                    used_label = "gemini (fallback)"
            elif provider_name == "groq":
                text, used_label = self._try_groq(
                    user_prompt, is_fallback=is_fallback, system_prompt=system_prompt
                )
            elif provider_name == "openrouter":
                text, used_label = self._try_openrouter(
                    user_prompt, is_fallback=is_fallback, system_prompt=system_prompt
                )
            elif provider_name == "ollama":
                text, used_label = self._try_ollama(
                    user_prompt, is_fallback=is_fallback, system_prompt=system_prompt
                )
            if text:
                return text, used_label
        return "", ""

    def _synthesize_web_crag(
        self, query: str, provider_name: str, results: list[WebSearchResult]
    ) -> tuple[bool, str]:
        provider_labels = {
            "tavily": "Tavily",
            "serper": "Serper",
            "brave": "Brave Search",
        }
        provider_label = provider_labels.get(provider_name, provider_name)
        web_blocks = [
            f"[Web {idx}] {item.title} ({item.url}):\n{item.snippet or '(không có đoạn trích)'}"
            for idx, item in enumerate(results, start=1)
        ]
        user_prompt = (
            f"Câu hỏi người dùng: {query}\n\n"
            f"=== KẾT QUẢ TÌM KIẾM WEB ({provider_label}) ===\n"
            + "\n\n".join(web_blocks)
            + "\n\nHãy tóm tắt ngắn gọn, chính xác bằng tiếng Việt kèm dẫn chiếu [Web i]."
        )
        synthesized, _ = self._generate_raw_with_chain(CRAG_WEB_SYSTEM_PROMPT, user_prompt)
        if synthesized:
            ungrounded, _ = is_ungrounded_llm_answer(synthesized)
            if ungrounded:
                return False, REFUSAL_MESSAGE
            body = synthesized.strip()
        else:
            # Fallback trích xuất trực tiếp nếu toàn bộ LLM đều tạm hết quota / ở chế độ mock
            body = "Dưới đây là các kết quả liên quan tìm được từ nguồn trực tuyến:\n" + "\n".join(
                f"- **{item.title}** [Web {idx}]: {item.snippet}"
                for idx, item in enumerate(results[:3], start=1)
            )

        out = f"**[Nguồn tra cứu trực tuyến - Corrective RAG ({provider_label})]**\n\n{body}"
        out += "\n\n**Nguồn tham chiếu trực tuyến:**\n" + "\n".join(
            f"- [{item.title}]({item.url})" for item in results
        )
        return True, out

    def generate_answer_with_meta(
        self, query: str, citations: list[Citation], sub_queries: list[str]
    ) -> tuple[str, str]:
        if not citations:
            self.last_used_provider = self.provider
            return REFUSAL_MESSAGE, self.provider

        user_prompt = self._build_user_prompt(query, citations, sub_queries)
        full_prompt = f"{SYSTEM_PROMPT}\n\n{user_prompt}"
        chain = self._candidate_chain()

        for provider_name in chain:
            is_fallback = provider_name != self.provider
            if provider_name == "mock":
                label = "mock (fallback)" if is_fallback else "mock"
                self.last_used_provider = label
                return self._mock_answer(query, citations, sub_queries), label

            text = ""
            used_label = ""
            if provider_name == "gemini":
                has_fb = self._has_non_mock_fallback(provider_name, chain)
                text, used_label = self._try_gemini(full_prompt, has_fallback=has_fb)
                if used_label == "gemini" and is_fallback:
                    used_label = "gemini (fallback)"
            elif provider_name == "groq":
                text, used_label = self._try_groq(user_prompt, is_fallback=is_fallback)
            elif provider_name == "openrouter":
                text, used_label = self._try_openrouter(user_prompt, is_fallback=is_fallback)
            elif provider_name == "ollama":
                text, used_label = self._try_ollama(user_prompt, is_fallback=is_fallback)

            if text:
                self.last_used_provider = used_label
                return text, used_label

        self.last_used_provider = "mock (fallback)"
        return self._mock_answer(query, citations, sub_queries), "mock (fallback)"

    def generate_answer(
        self, query: str, citations: list[Citation], sub_queries: list[str]
    ) -> str:
        text, _ = self.generate_answer_with_meta(query, citations, sub_queries)
        return text

    def generate_crag_answer(self, query: str) -> tuple[bool, str]:
        """
        Nhánh mở rộng Corrective RAG (CRAG): chỉ kích hoạt khi kho nội bộ không đủ căn cứ
        và người dùng bật enable_crag=True.
        - Tầng 1 (khuyên dùng): Tìm web độc lập (Tavily -> Serper -> Brave Search) rồi tổng hợp bằng chuỗi LLM.
        - Tầng 2 (fallback): Google Search Grounding của Gemini (ưu tiên vbpl.vn, vanban.chinhphu.vn).
        """
        self.last_crag_error = ""

        # Tầng 1: Dịch vụ tìm kiếm web độc lập (tránh lỗi 429 quota Search Grounding của Gemini Free)
        if self.web_search.has_dedicated_provider():
            search_timeout = min(10.0, max(5.0, float(self.settings.crag_timeout_seconds)))
            provider_name, results = self.web_search.search(
                query, max_results=5, timeout=search_timeout
            )
            if results:
                ok, out = self._synthesize_web_crag(query, provider_name, results)
                if ok:
                    return True, out
                # LLM kết luận kết quả web không chứa căn cứ thực tế (vd câu hỏi giả tưởng) -> từ chối an toàn
                self.last_crag_error = ""
                return False, REFUSAL_MESSAGE

        # Tầng 2: Gemini Google Search Grounding
        if not self._gemini_clients:
            self.last_crag_error = "unavailable"
            return False, REFUSAL_MESSAGE

        from google.genai import types

        prompt = (
            "Kho văn bản nội bộ hiện chưa có đủ căn cứ cho câu hỏi sau. "
            "Hãy tìm kiếm trên các nguồn pháp luật Việt Nam chính thống "
            "(ưu tiên site:vbpl.vn hoặc site:vanban.chinhphu.vn) và tóm tắt ngắn gọn "
            "kèm tên/số hiệu văn bản, trạng thái hiệu lực và cảnh báo rõ đây là "
            "[Nguồn tra cứu trực tuyến].\n\n"
            f"Câu hỏi: {query}"
        )
        models = self._gemini_models_list()
        n_clients = len(self._gemini_clients)
        budget = max(5.0, float(self.settings.crag_timeout_seconds))
        deadline = time.monotonic() + budget
        saw_quota = False
        saw_timeout = False
        for model_name in models:
            for offset in range(n_clients):
                remaining = deadline - time.monotonic()
                if remaining < 2.0:
                    logger.warning(
                        "CRAG hết ngân sách thời gian (%.1fs), dừng thử model/key tiếp theo.",
                        budget,
                    )
                    self.last_crag_error = "quota" if saw_quota else "timeout"
                    return False, REFUSAL_MESSAGE
                c_idx = (self._active_gemini_idx + offset) % n_clients
                client = self._gemini_clients[c_idx]
                try:
                    response = client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            temperature=0.1,
                            tools=[types.Tool(google_search=types.GoogleSearch())],
                            http_options=types.HttpOptions(timeout=int(remaining * 1000)),
                        ),
                    )
                    text = (response.text or "").strip()
                    if text:
                        self._active_gemini_idx = c_idx
                        links = _extract_crag_grounding_links(response)
                        out = f"**[Nguồn tra cứu trực tuyến - Corrective RAG]**\n\n{text}"
                        if links:
                            out += "\n\n**Nguồn tham chiếu trực tuyến:**\n" + "\n".join(
                                f"- [{title}]({uri})" for title, uri in links
                            )
                        return True, out
                except Exception as exc:
                    err_low = str(exc).lower()
                    if "429" in err_low or "resource_exhausted" in err_low or "quota" in err_low:
                        saw_quota = True
                    elif isinstance(exc, TimeoutError) or "timeout" in err_low or "timed out" in err_low:
                        saw_timeout = True
                    logger.warning(
                        "Lỗi CRAG Google Search Grounding (%s, key#%d: %s).",
                        model_name,
                        c_idx + 1,
                        exc,
                    )

        self.last_crag_error = "quota" if saw_quota else ("timeout" if saw_timeout else "unavailable")
        return False, REFUSAL_MESSAGE


_OFFICIAL_GROUNDING_DOMAINS: tuple[str, ...] = (
    "vbpl.vn",
    "chinhphu.vn",
    "quochoi.vn",
    ".gov.vn",
)


def _extract_crag_grounding_links(response) -> list[tuple[str, str]]:
    """Trích xuất tối đa 5 liên kết nguồn từ grounding_metadata, ưu tiên cổng pháp luật Nhà nước."""
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        return []
    metadata = getattr(candidates[0], "grounding_metadata", None)
    chunks = getattr(metadata, "grounding_chunks", None) or []

    seen: set[str] = set()
    collected: list[tuple[str, str]] = []
    for chunk in chunks:
        web = getattr(chunk, "web", None)
        uri = str(getattr(web, "uri", "") or "").strip()
        if not uri or not uri.startswith(("http://", "https://")) or uri in seen:
            continue
        seen.add(uri)
        title = str(getattr(web, "title", "") or "").strip() or uri
        collected.append((title, uri))

    def _priority(item: tuple[str, str]) -> int:
        uri_low = item[1].lower()
        return 0 if any(dom in uri_low for dom in _OFFICIAL_GROUNDING_DOMAINS) else 1

    collected.sort(key=_priority)
    return collected[:5]
