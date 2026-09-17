from aiolimiter import AsyncLimiter
from httpx import AsyncClient

from search.provider import SearchProvider
from search.query import SearchQuery
from search.result import SearchResult


class GitHubProvider(SearchProvider):
    def __init__(self, client: AsyncClient, url: str, token: str | None = None):
        self._token = token
        limiter = (
            AsyncLimiter(max_rate=25, time_period=60)
            if self._token
            else AsyncLimiter(max_rate=8, time_period=60)
        )
        super().__init__(client, limiter=limiter, url=url)
        self.name = "GitHub"
        self.quality_filter = "stars:>=10 archived:false fork:false"
        self.headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "learning-bot",
        }
        if self._token:
            self.headers["Authorization"] = f"Bearer {self._token}"

    async def search(self, query: SearchQuery, count_result: int) -> list[SearchResult]:
        params = {
            "q": f"{query.text} {self.quality_filter}",
            "per_page": count_result,
            "page": 1,
        }

        data = await self._safe_search(params)

        results = []
        for answer in data.get("items", []):
            results.append(
                SearchResult(
                    title=answer.get("full_name", "Заголовок отсутствует"),
                    description=answer.get("description") or "Описание отсутствует",
                    url=answer.get("html_url", "Ссылка отсутствует"),
                    source=self.name,
                )
            )

        return results
