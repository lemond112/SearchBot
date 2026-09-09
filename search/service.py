import asyncio
from provider import SearchProvider
from result import SearchResult

class SearchService:
    def __init__(self, providers: list[SearchProvider]):
        self.providers = providers

    async def search(self, query: str) -> list[SearchResult]:
        if not isinstance(query, str):
            raise TypeError("Запрос должен быть строкой")

        responses = await asyncio.gather(*(provider.search(query) for provider in self.providers), return_exceptions=True)

        results = []
        for response in responses:      # Добавить обработку исключений.
            if response:
                results.extend(response)

        return results