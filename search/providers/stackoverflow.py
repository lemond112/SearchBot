import logging
from html import unescape

from aiolimiter import AsyncLimiter
from httpx import AsyncClient

from exceptions import ResourceLimitError
from search.provider import SearchProvider
from search.query import SearchQuery
from search.result import SearchResult

logger = logging.getLogger(__name__)


class StackOverflowProvider(SearchProvider):
    def __init__(self, client: AsyncClient, url: str, api_key: str | None = None):
        self._api_key = api_key
        self.name = "StackOverflow"
        limiter = (
            AsyncLimiter(max_rate=5, time_period=1)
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

        if "error_id" in data:
            error_id = data["error_id"]
            logger.warning(
                "[%s] Ошибка API (id: %s)",
                self.name,
                error_id if isinstance(error_id, int) else "не указан",
            )
            raise ResourceLimitError()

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
