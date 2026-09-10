from search.provider import SearchProvider
from search.result import SearchResult
from httpx import AsyncClient

class GitHubProvider(SearchProvider):

    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }
    url = "https://api.github.com/search/repositories"

    def __init__(self, client: AsyncClient):
        self.client = client
        self.name = "GitHub"

    async def search(self, query: str) -> list[SearchResult]:
        quality_filter = "stars:>=10 archived:false fork:false"

        response = await self.client.get(
            self.url,
            params={
                "q": f"{query} {quality_filter}",
                "per_page": 3,                    # Добавить возможность выбирать количество вариантов ответа.
                "page": 1
            },
            headers=self.headers
        )

        response.raise_for_status()
        data = response.json()

        results = []
        for answer in data.get("items", []):
            results.append(
                SearchResult(
                    title=answer.get('full_name'),
                    description=answer.get('description'),
                    url=answer.get('html_url'),
                    source=self.name
                )
            )

        return results
