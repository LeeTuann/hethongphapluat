from dataclasses import dataclass
import logging

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)

PREFERRED_LEGAL_DOMAINS: tuple[str, ...] = (
    "vbpl.vn",
    "vanban.chinhphu.vn",
    "congbao.chinhphu.vn",
    "thuvienphapluat.vn",
    "luatvietnam.vn",
)

OFFICIAL_GOV_DOMAINS: tuple[str, ...] = (
    "vbpl.vn",
    "chinhphu.vn",
    "quochoi.vn",
    ".gov.vn",
)


@dataclass
class WebSearchResult:
    title: str
    url: str
    snippet: str


def _prioritize_results(results: list[WebSearchResult], limit: int = 5) -> list[WebSearchResult]:
    seen: set[str] = set()
    cleaned: list[WebSearchResult] = []
    for item in results:
        url = (item.url or "").strip()
        if not url.startswith(("http://", "https://")) or url in seen:
            continue
        seen.add(url)
        title = " ".join((item.title or "").split()).strip() or url
        snippet = " ".join((item.snippet or "").split()).strip()
        if len(snippet) > 600:
            snippet = snippet[:600].rsplit(" ", 1)[0] + "..."
        cleaned.append(WebSearchResult(title=title, url=url, snippet=snippet))

    def _priority(item: WebSearchResult) -> int:
        url_low = item.url.lower()
        if any(dom in url_low for dom in OFFICIAL_GOV_DOMAINS):
            return 0
        if any(dom in url_low for dom in PREFERRED_LEGAL_DOMAINS):
            return 1
        return 2

    cleaned.sort(key=_priority)
    return cleaned[:limit]


class WebSearchService:
    """
    Dịch vụ tìm kiếm web độc lập cho Corrective RAG (CRAG), tránh phụ thuộc hoàn toàn vào
    quota Google Search Grounding của Gemini Free:
    Tavily (1.000 lượt miễn phí/tháng) -> Serper (2.500 lượt miễn phí) -> Brave Search -> Gemini Grounding.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def active_provider(self) -> str:
        if (self.settings.tavily_api_key or "").strip():
            return "tavily"
        if (self.settings.serper_api_key or "").strip():
            return "serper"
        if (self.settings.brave_search_api_key or "").strip():
            return "brave"
        return "gemini_grounding"

    def has_dedicated_provider(self) -> bool:
        return self.active_provider != "gemini_grounding"

    def _search_tavily(self, query: str, max_results: int, timeout: float) -> list[WebSearchResult]:
        api_key = (self.settings.tavily_api_key or "").strip()
        if not api_key:
            return []
        url = "https://api.tavily.com/search"
        base_payload = {
            "api_key": api_key,
            "query": query,
            "search_depth": "basic",
            "max_results": max_results,
        }
        with httpx.Client(timeout=httpx.Timeout(timeout, connect=5.0)) as client:
            resp = client.post(
                url,
                json={**base_payload, "include_domains": list(PREFERRED_LEGAL_DOMAINS)},
            )
            resp.raise_for_status()
            raw_items = resp.json().get("results") or []
            if not raw_items:
                resp = client.post(url, json=base_payload)
                resp.raise_for_status()
                raw_items = resp.json().get("results") or []

        return [
            WebSearchResult(
                title=str(item.get("title") or ""),
                url=str(item.get("url") or ""),
                snippet=str(item.get("content") or item.get("snippet") or ""),
            )
            for item in raw_items
            if isinstance(item, dict)
        ]

    def _search_serper(self, query: str, max_results: int, timeout: float) -> list[WebSearchResult]:
        api_key = (self.settings.serper_api_key or "").strip()
        if not api_key:
            return []
        url = "https://google.serper.dev/search"
        headers = {"X-API-KEY": api_key, "Content-Type": "application/json"}
        scoped_q = (
            f"{query} site:vbpl.vn OR site:vanban.chinhphu.vn "
            "OR site:congbao.chinhphu.vn OR site:thuvienphapluat.vn"
        )
        with httpx.Client(timeout=httpx.Timeout(timeout, connect=5.0)) as client:
            resp = client.post(
                url,
                headers=headers,
                json={"q": scoped_q, "gl": "vn", "hl": "vi", "num": max_results},
            )
            resp.raise_for_status()
            raw_items = resp.json().get("organic") or []
            if not raw_items:
                resp = client.post(
                    url,
                    headers=headers,
                    json={"q": query, "gl": "vn", "hl": "vi", "num": max_results},
                )
                resp.raise_for_status()
                raw_items = resp.json().get("organic") or []

        return [
            WebSearchResult(
                title=str(item.get("title") or ""),
                url=str(item.get("link") or ""),
                snippet=str(item.get("snippet") or ""),
            )
            for item in raw_items
            if isinstance(item, dict)
        ]

    def _search_brave(self, query: str, max_results: int, timeout: float) -> list[WebSearchResult]:
        api_key = (self.settings.brave_search_api_key or "").strip()
        if not api_key:
            return []
        url = "https://api.search.brave.com/res/v1/web/search"
        headers = {
            "Accept": "application/json",
            "X-Subscription-Token": api_key,
        }
        with httpx.Client(timeout=httpx.Timeout(timeout, connect=5.0)) as client:
            resp = client.get(
                url,
                headers=headers,
                params={"q": query, "count": max_results, "search_lang": "vi"},
            )
            resp.raise_for_status()
            raw_items = (resp.json().get("web") or {}).get("results") or []

        return [
            WebSearchResult(
                title=str(item.get("title") or ""),
                url=str(item.get("url") or ""),
                snippet=str(item.get("description") or ""),
            )
            for item in raw_items
            if isinstance(item, dict)
        ]

    def search(
        self, query: str, max_results: int = 5, timeout: float = 10.0
    ) -> tuple[str, list[WebSearchResult]]:
        providers = (
            ("tavily", self.settings.tavily_api_key, self._search_tavily),
            ("serper", self.settings.serper_api_key, self._search_serper),
            ("brave", self.settings.brave_search_api_key, self._search_brave),
        )
        for name, key, fn in providers:
            if not (key or "").strip():
                continue
            try:
                raw = fn(query, max_results=max_results, timeout=timeout)
                prioritized = _prioritize_results(raw, limit=max_results)
                if prioritized:
                    return name, prioritized
            except Exception as exc:
                logger.warning("Lỗi tìm kiếm CRAG qua %s (%s), thử nguồn kế tiếp.", name, exc)
        return "", []
