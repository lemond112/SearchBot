from search.provider import SearchProvider
from search.result import SearchResult
from httpx import AsyncClient
from aiolimiter import AsyncLimiter

class GitHubProvider(SearchProvider):

    url = "https://api.github.com/search/repositories"

    def __init__(self, client: AsyncClient, token: str | None = None):
        self.client = client
        self._token = token
        self.name = "GitHub"
        self.quality_filter = "stars:>=10 archived:false fork:false"
        self.headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "learning-bot"
        }
        if self._token:
            self.headers["Authorization"] = f"Bearer {self._token}"

        self.limiter = AsyncLimiter(max_rate=25, time_period=60) if self._token else AsyncLimiter(max_rate=8, time_period=60)

    async def search(self, query: str, count_result: int) -> list[SearchResult]:
        params = {
            "q": f"{query} {self.quality_filter}",
            "per_page": count_result,
            "page": 1
        }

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
            results.append(
                SearchResult(
                    title=answer.get('full_name', "Заголовок отсутствует"),
                    description=answer.get('description') or "Описание отсутствует",
                    url=answer.get('html_url', "Ссылка отсутствует"),
                    source=self.name
                )
            )

        return results
