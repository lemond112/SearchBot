import re
from html import unescape
from search.provider import SearchProvider
from search.result import SearchResult
from httpx import AsyncClient
from aiolimiter import AsyncLimiter

_HTML_TAG_RE = re.compile(r"<[^>]+>")


class WikipediaProvider(SearchProvider):

    def __init__(self, client: AsyncClient, url: str):
        self.name = "Wikipedia"
        super().__init__(client, limiter=AsyncLimiter(max_rate=2, time_period=1), url=url)

    @staticmethod
    def _get_api_url_lang(query: str) -> str:
        is_cyrillic = any("а" <= char.lower() <= "я" or char.lower() == "ё" for char in query)
        return "ru" if is_cyrillic else "en"


    @staticmethod
    def _clean_snippet(snippet: str) -> str:
        """
        Убирает html-теги (<span class="searchmatch">) и раскодирует
        html-сущности (&#039;, &amp; и т.п.) в сниппете из Wikipedia API.
        """
        text_without_tags = _HTML_TAG_RE.sub("", snippet)
        return unescape(text_without_tags)

    async def search(self, query: str, count_result: int) -> list[SearchResult]:

        url_lang = self._get_api_url_lang(query)
        if url_lang == "ru":
            self.url = self.url.replace("https://en.", "https://ru.", 1)

        params = {
            "action": "query",
            "format": "json",
            "list": "search",
            "srlimit": count_result,
            "srprop": "snippet",
            "srqdprofile": "perfield_builder_title_filter",
            "srsearch": query
        }

        data = await self._safe_search(params)

        results = []
        for answer in data.get("query", {}).get("search", []):
            page_id = answer.get("pageid")
            results.append(
                SearchResult(
                    title=answer.get('title', "Заголовок отсутствует"),
                    description=self._clean_snippet(answer.get('snippet', "Описание отсутствует")),
                    url=f"https://{url_lang}.wikipedia.org/?curid={page_id}" if page_id else "Ссылка отсутствует",
                    source=self.name
                )
            )

        return results