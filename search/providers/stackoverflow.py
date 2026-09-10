from search.provider import SearchProvider
from search.result import SearchResult
from httpx import AsyncClient
from html import unescape


class StackOverflow(SearchProvider):

    headers = {"User-Agent": "learning-bot"}
    url = "https://api.stackexchange.com/2.3/search/advanced"

    def __init__(self, client: AsyncClient):
        self.client = client
        self.name = "StackOverflow"

    async def search(self, query: str) -> list[SearchResult]:

        response = await self.client.get(
            self.url,
            params={
                "site": "stackoverflow",
                "q": query,
                "pagesize": 3,
                "page": 1,
                "sort": "relevance",
                "order": "desc",
                "accepted": True,
                "answers": 1,
                "score": 1,
            },
            headers=self.headers
        )

        response.raise_for_status()
        data = response.json()

        results = []
        for answer in data.get("items", []):
            results.append(
                SearchResult(
                    title=unescape(answer.get('title')),
                    description=answer.get('tags'),
                    url=answer.get('link'),
                    source=self.name
                )
            )

        return results