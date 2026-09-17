from html import unescape

from aiolimiter import AsyncLimiter
from httpx import AsyncClient

from search.provider import SearchProvider
from search.query import SearchQuery
from search.result import SearchResult


class StackOverflow(SearchProvider):
    url = "https://api.stackexchange.com/2.3/search/advanced"

    def __init__(self, client: AsyncClient, url: str, api_key: str | None = None):
        self._api_key = api_key
        self.name = "StackOverflow"
        limiter = (
            AsyncLimiter(max_rate=10, time_period=1)
            if self._api_key
            else AsyncLimiter(max_rate=1, time_period=1)
        )
        super().__init__(client, limiter=limiter, url=url)

    async def search(self, query: SearchQuery, count_result: int) -> list[SearchResult]:

        params = {
            "q": query.text,
            "site": "stackoverflow",
            "pagesize": count_result,
            "page": 1,
            "sort": "relevance",
            "order": "desc",
            "accepted": True,
            "answers": 1,
            "score": 1,
        }
        if self._api_key:
            params["key"] = self._api_key

        data = await self._safe_search(params)

        results = []
        for answer in data.get("items", []):
            tags = ", ".join(answer.get("tags", []))
            results.append(
                SearchResult(
                    title=unescape(answer.get("title", "Заголовок отсутствует")),
                    description=f"Теги({tags})" if tags else "Описание отсутствует",
                    url=answer.get("link", "Ссылка отсутствует"),
                    source=self.name,
                )
            )

        return results
