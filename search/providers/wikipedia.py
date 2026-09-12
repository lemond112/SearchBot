import re
from html import unescape
from search.provider import SearchProvider
from search.result import SearchResult
from httpx import AsyncClient
from aiolimiter import AsyncLimiter

_HTML_TAG_RE = re.compile(r"<[^>]+>")


class WikipediaProvider(SearchProvider):

    def __init__(self, client: AsyncClient):
        self.client = client
        self.name = "Wikipedia"
        self.headers = {"User-Agent": "learning-bot"}
        self.limiter = AsyncLimiter(max_rate=50, time_period=1)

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

    async def search(self, query: str, count_result: int) -> list[SearchResult]:       # Добавить возможность выбирать количество вариантов ответа.

        url_lang = self._get_api_url_lang(query)
        url = f"https://{url_lang}.wikipedia.org/w/api.php"

        async with self.limiter:
            response = await self.client.get(
                url,
                params={
                    "action": "query",
                    "format": "json",
                    "list": "search",
                    "srlimit": count_result,
                    "srprop": "snippet",
                    "srqdprofile": "perfield_builder_title_filter",
                    "srsearch": query
                },
                headers=self.headers
            )

        response.raise_for_status()
        data = response.json()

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