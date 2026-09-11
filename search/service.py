import asyncio
from provider import SearchProvider
from result import SearchResult, SearchResponse

class SearchService:
    def __init__(self, providers: list[SearchProvider]):
        self.providers = providers

    @staticmethod
    async def _safe_search(provider, query: str) -> list[SearchResult]:
        return await asyncio.wait_for(provider.search(query), timeout=3.0)

    async def search(self, query: str) -> SearchResponse:
        responses = await asyncio.gather(*(self._safe_search(provider, query) for provider in self.providers), return_exceptions=True)

        results = []
        failed_providers = []

        for provider, res in zip(self.providers, responses):
            if isinstance(res, Exception):
                failed_providers.append(provider.name)
            else:
                results.extend(res)

        return SearchResponse(results, failed_providers)