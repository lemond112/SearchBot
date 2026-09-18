import asyncio

import httpx
from aiolimiter import AsyncLimiter

from search.provider import SearchProvider
from search.query import SearchQuery
from search.result import SearchResult


class MockSearchProvider(SearchProvider):
    """
    Mock search provider with configurable simulated network latency.
    Emulates search providers (Wikipedia, GitHub, StackOverflow) in memory,
    allowing 100+ RPS stress tests without getting IP-banned or hitting external API quotas.
    """

    def __init__(self, name: str, simulated_delay_ms: float = 20.0):
        dummy_client = httpx.AsyncClient()
        dummy_limiter = AsyncLimiter(max_rate=100_000, time_period=1)
        super().__init__(
            client=dummy_client,
            limiter=dummy_limiter,
            url=f"https://mock.{name.lower()}.local",
        )
        self.name = name
        self.simulated_delay_ms = simulated_delay_ms

    async def search(self, query: SearchQuery, count_result: int) -> list[SearchResult]:
        if self.simulated_delay_ms > 0:
            await asyncio.sleep(self.simulated_delay_ms / 1000.0)

        return [
            SearchResult(
                source=self.name,
                title=f"[{self.name}] Result {i + 1} for '{query.text}'",
                description=f"Simulated snippet {i + 1} for '{query.text}'.",
                url=f"https://mock.{self.name.lower()}.local/item/{i + 1}",
            )
            for i in range(count_result)
        ]


def create_mock_providers(simulated_delay_ms: float = 20.0) -> list[SearchProvider]:
    """Factory returning simulated implementations for Wikipedia, GitHub, and StackOverflow."""
    return [
        MockSearchProvider("Wikipedia", simulated_delay_ms=simulated_delay_ms),
        MockSearchProvider("GitHub", simulated_delay_ms=simulated_delay_ms),
        MockSearchProvider("StackOverflow", simulated_delay_ms=simulated_delay_ms),
    ]
