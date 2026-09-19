import asyncio
import logging

from exceptions import ServiceOverloadedError
from search.provider import SearchProvider
from search.query import SearchQuery
from search.result import SearchResult

logger = logging.getLogger(__name__)


class SearchService:
    def __init__(
        self,
        providers: list[SearchProvider],
        default_limit: int,
        semaphore: asyncio.Semaphore,
    ):
        self.providers = providers
        self.default_limit = default_limit
        self.semaphore = semaphore

    async def search(
        self, query: SearchQuery, user_limit: dict[str, int]
    ) -> list[tuple[str, list[SearchResult] | BaseException]]:
        if self.semaphore.locked():
            raise ServiceOverloadedError()

        async with self.semaphore:
            responses = await asyncio.gather(
                *(
                    provider.search(
                        query, user_limit.get(provider.name, self.default_limit)
                    )
                    for provider in self.providers
                ),
                return_exceptions=True,
            )
            return [
                (provider.name, res) for provider, res in zip(self.providers, responses)
            ]
