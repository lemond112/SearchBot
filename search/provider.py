from abc import ABC, abstractmethod
from search.result import SearchResult


class SearchProvider(ABC):

    @abstractmethod
    async def search(self, query: str) -> SearchResult:
        pass