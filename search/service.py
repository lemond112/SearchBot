import asyncio
from search.provider import SearchProvider
from search.result import SearchResult, SearchResponse
import logging

logger = logging.getLogger(__name__)

class SearchService:
    def __init__(self, providers: list[SearchProvider]):
        self.providers = providers

    @staticmethod
    async def _safe_search(provider: SearchProvider, query: str, count_result: int) -> list[SearchResult]:
        return await asyncio.wait_for(provider.search(query, count_result), timeout=3.0)

    async def search(self, query: str, count_results: dict[str, int]) -> SearchResponse:
        responses = await asyncio.gather(
            *(self._safe_search(provider, query, count_results.get(provider.name, 3)) for provider in self.providers),
            return_exceptions=True
        )

        results = []
        failed_providers = []

        for provider, res in zip(self.providers, responses):
            if isinstance(res, Exception):
                logger.error(
                    f"Ошибка поиска в источнике {provider.name}: {res!r}",
                    exc_info=res,
                )
                failed_providers.append(provider.name)
            else:
                results.extend(res)

        return SearchResponse(results, failed_providers)