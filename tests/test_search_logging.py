import traceback
from collections.abc import Callable
from unittest import IsolatedAsyncioTestCase

import httpx

from exceptions import NetworkTimeoutError, ResourceLimitError, SearchProviderError
from search.providers import StackOverflowProvider
from search.query import SearchQuery

TEST_KEY = "placeholder-stack-key"
TEST_QUERY = "placeholder-search-query"


class SearchLoggingTests(IsolatedAsyncioTestCase):
    async def assert_safe_diagnostics(
        self,
        handler: Callable[[httpx.Request], httpx.Response],
        error_type: type[SearchProviderError],
        expected_log_text: str,
    ) -> None:
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            provider = StackOverflowProvider(
                client, "https://stack.example.invalid/search", TEST_KEY
            )
            with self.assertLogs("search", "WARNING") as logs:
                with self.assertRaises(error_type) as caught:
                    await provider.search(SearchQuery(TEST_QUERY), 3)

        self.assertIs(type(caught.exception), error_type)
        log_text = "\n".join(logs.output)
        self.assertFalse(TEST_KEY in log_text, "The log contains the test key")
        self.assertFalse(TEST_QUERY in log_text, "The log contains the test query")
        self.assertIn(expected_log_text, log_text)

        traceback_text = "".join(traceback.format_exception(caught.exception))
        self.assertFalse(
            TEST_KEY in traceback_text, "The traceback contains the test key"
        )
        self.assertFalse(
            TEST_QUERY in traceback_text, "The traceback contains the test query"
        )

    async def test_http_status_error(self) -> None:
        await self.assert_safe_diagnostics(
            lambda request: httpx.Response(400), SearchProviderError, "HTTP 400"
        )

    async def test_network_error(self) -> None:
        def fail(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout(str(request.url), request=request)

        await self.assert_safe_diagnostics(fail, NetworkTimeoutError, "ReadTimeout")

    async def test_stack_exchange_error_body(self) -> None:
        def fail(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200, json={"error_id": 400, "error_message": str(request.url)}
            )

        await self.assert_safe_diagnostics(fail, ResourceLimitError, "id: 400")
