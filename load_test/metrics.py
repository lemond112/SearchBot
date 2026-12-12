from contextvars import ContextVar

from aiohttp import web
from aiohttp.typedefs import Handler

from exceptions import NetworkTimeoutError, ResourceLimitError, ServiceOverloadedError
from search.query import SearchQuery
from search.result import SearchResult
from search.service import SearchService

# aiogram copies the request context into a child task. Both tasks share this
# request's dictionary so the HTTP handler can report the completed search.
_headers: ContextVar[dict[str, str] | None] = ContextVar("search_headers", default=None)


@web.middleware
async def provider_headers(
    request: web.Request, handler: Handler
) -> web.StreamResponse:
    headers: dict[str, str] = {}
    token = _headers.set(headers)
    try:
        response = await handler(request)
        response.headers.update(headers)
        return response
    finally:
        _headers.reset(token)


def provider_outcome(result: list[SearchResult] | BaseException) -> str:
    if isinstance(result, list):
        return "success" if result else "empty"
    if isinstance(result, ResourceLimitError):
        # _safe_search preserves the deadline exception as the cause.
        return "timeout" if isinstance(result.__cause__, TimeoutError) else "limited"
    if isinstance(result, NetworkTimeoutError):
        return "network_error"
    return "error"


class MeasuredSearchService(SearchService):
    """Report one final outcome per provider, including any retry in that outcome."""

    async def search(
        self, query: SearchQuery, user_limit: dict[str, int]
    ) -> list[tuple[str, list[SearchResult] | BaseException]]:
        headers = _headers.get()
        try:
            results = await super().search(query, user_limit)
        except ServiceOverloadedError:
            if headers is not None:
                headers["X-Search-Overloaded"] = "1"
            raise

        if headers is not None:
            for name, result in results:
                headers[f"X-Provider-{name}"] = provider_outcome(result)
        return results
