import re
from html import unescape
from search.provider import SearchProvider
from search.result import SearchResult
from httpx import AsyncClient

_HTML_TAG_RE = re.compile(r"<[^>]+>")


class WikipediaProvider(SearchProvider):

    headers = {"User-Agent": "learning-bot"}

    def __init__(self, client: AsyncClient):
        self.client = client
        self.name = "Wikipedia"

    @staticmethod
    def _get_api_url_lang(query: str) -> str:
        is_cyrillic = any("а" <= char.lower() <= "я" for char in query)
        return "ru" if is_cyrillic else "en"


    @staticmethod
    def _clean_snippet(snippet: str) -> str:
        """
        Убирает html-теги (<span class="searchmatch">) и раскодирует
        html-сущности (&#039;, &amp; и т.п.) в сниппете из Wikipedia API.
        """
        text_without_tags = _HTML_TAG_RE.sub("", snippet)
        return unescape(text_without_tags)

    async def search(self, query: str) -> list[SearchResult]:       # Добавить возможность выбирать количество вариантов ответа.

        url_lang = self._get_api_url_lang(query)
        url = f"https://{url_lang}.wikipedia.org/w/api.php"
        response = await self.client.get(
            url,
            params={
            "action": "query",
            "format": "json",
            "list": "search",
            "srlimit": 1,
            "srprop": "snippet",
            "srqdprofile": "perfield_builder_title_filter",
            "srsearch": query
            },
            headers=self.headers
        )

        response.raise_for_status()

        data = response.json()
        answers = data.get("query", {}).get("search", [])

        results = []

        if not answers:
            return results

        for answer in answers:
            results.append(
                SearchResult(
                    title=answer.get('title'),
                    description=self._clean_snippet(answer.get('snippet')),
                    url=f"https://{url_lang}.wikipedia.org/?curid={answer.get('pageid')}",
                    source=self.name
                )
            )

        return results