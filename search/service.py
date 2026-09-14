import asyncio
import logging
from search.provider import SearchProvider
from search.result import SearchResult
from exceptions import SearchProviderError


logger = logging.getLogger(__name__)

class SearchService:
    TELEGRAM_LIMIT = 4000  # 96 запас под разделители

    def __init__(self, providers: list[SearchProvider]):
        self.providers = providers

    async def search(self, query: str, count_results: dict[str, int]) -> list[str]:
        responses = await asyncio.gather(
            *(
                provider.search(
                    query,
                    count_results.get(provider.name, 3)
                ) for provider in self.providers
            ),
            return_exceptions=True
        )

        return self._format_search_results(responses, query)


    def _format_search_results(self, search_result: list[list[SearchResult]], query: str) -> list[str]:
        groups = [[]]
        length = 0

        def add_block(block: str) -> None:
            nonlocal length
            if length + len(block) > self.TELEGRAM_LIMIT and groups[-1]:
                groups.append([])
                length = 0
            groups[-1].append(block)
            length += len(block)

        for provider, results in zip(self.providers, search_result):
            if not results:
                add_block(f'Источник {provider.name}: поиск не дал результата.')
            elif isinstance(results, SearchProviderError):
                add_block(f'Источник {provider.name}: {str(results)}')
            else:
                for result in results:
                    clean_desc = (
                        (result.description[:300] + "...")
                        if len(result.description) > 300
                        else result.description
                    )
                    add_block(
                        f'Источник: {result.source}\n'
                        f'Заголовок: {result.title}\n'
                        f'Описание: {clean_desc}\n'
                        f'Ссылка: {result.url}'
                    )

        return ['\n\n'.join(group) for group in groups]