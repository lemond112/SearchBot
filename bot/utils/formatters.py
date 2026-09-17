import logging

from exceptions import SearchProviderError
from search.result import SearchResult

logger = logging.getLogger(__name__)
TELEGRAM_LIMIT = 4000  # 96 запас под разделители


def format_search_results(
    search_result: list[tuple[str, list[SearchResult] | BaseException]],
) -> list[str]:
    groups: list[list[str]] = [[]]
    length = 0

    def add_block(block: str) -> None:
        nonlocal length
        if length + len(block) > TELEGRAM_LIMIT and groups[-1]:
            groups.append([])
            length = 0
        groups[-1].append(block)
        length += len(block)

    for provider_name, results in search_result:
        if not results:
            add_block(f"Источник {provider_name}: поиск не дал результата.")
        elif isinstance(results, SearchProviderError):
            add_block(f"Источник {provider_name}: {results!s}")
        elif isinstance(results, BaseException):
            logger.error(
                f"Непредвиденная ошибка в провайдере {provider_name}: {results!r}",
                exc_info=results,
            )
            add_block(f"Источник {provider_name}: произошла внутренняя ошибка сервиса.")
        else:
            for result in results:
                clean_desc = (
                    (result.description[:300] + "...")
                    if len(result.description) > 300
                    else result.description
                )
                add_block(
                    f"Источник: {result.source}\n"
                    f"Заголовок: {result.title}\n"
                    f"Описание: {clean_desc}\n"
                    f"Ссылка: {result.url}"
                )

    return ["\n\n".join(group) for group in groups]
