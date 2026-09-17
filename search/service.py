import asyncio
import logging

from search.provider import SearchProvider
from search.query import SearchQuery
from search.result import SearchResult

logger = logging.getLogger(__name__)


class SearchService:
    def __init__(self, providers: list[SearchProvider]):
        self.providers = providers

    async def search(
        self, query: SearchQuery, user_limit: dict[str, int]
    ) -> list[tuple[str, list[SearchResult] | BaseException]]:
        responses = await asyncio.gather(
            *(
                provider.search(query, user_limit.get(provider.name, 3))
                for provider in self.providers
            ),
            return_exceptions=True,
        )
        return [
            (provider.name, res) for provider, res in zip(self.providers, responses)
        ]
