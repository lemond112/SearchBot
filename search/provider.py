from abc import ABC, abstractmethod
from search.result import SearchResult


class SearchProvider(ABC):
    name: str

    @abstractmethod
    async def search(self, query: str, count_result: int) -> list[SearchResult]:
        pass