from search.provider import SearchProvider
from search.result import SearchResult
from httpx import AsyncClient
from html import unescape
from aiolimiter import AsyncLimiter


class StackOverflow(SearchProvider):

    url = "https://api.stackexchange.com/2.3/search/advanced"

    def __init__(self, client: AsyncClient, api_key: str | None = None):
        self.client = client
        self._api_key = api_key
        self.name = "StackOverflow"
        self.headers = {"User-Agent": "learning-bot"}
        self.limiter = AsyncLimiter(max_rate=10, time_period=1) if self._api_key else AsyncLimiter(max_rate=1, time_period=1)

    async def search(self, query: str, count_result: int) -> list[SearchResult]:

        params = {
            "q": query,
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

        async with self.limiter:
            response = await self.client.get(
                self.url,
                params=params,
                headers=self.headers
            )

        response.raise_for_status()
        data = response.json()

        results = []
        for answer in data.get("items", []):
            tags = ", ".join(answer.get("tags", []))
            results.append(
                SearchResult(
                    title=unescape(answer.get("title", "Заголовок отсутствует")),
                    description=f"Теги({tags})" if tags else "Описание отсутствует",
                    url=answer.get('link', "Ссылка отсутствует"),
                    source=self.name
                )
            )

        return results