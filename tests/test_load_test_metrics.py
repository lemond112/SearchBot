import asyncio
from unittest import IsolatedAsyncioTestCase

import httpx
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from exceptions import NetworkTimeoutError, ResourceLimitError, ServiceOverloadedError
from load_test.metrics import MeasuredSearchService, provider_headers, provider_outcome
from search.providers import GitHubProvider, StackOverflowProvider, WikipediaProvider
from search.query import SearchQuery


class LoadTestMetricsTests(IsolatedAsyncioTestCase):
    def test_deadline_is_distinct_from_rate_limits_and_network_failures(self):
        deadline = ResourceLimitError()
        deadline.__cause__ = TimeoutError()
        self.assertEqual(provider_outcome(deadline), "timeout")
        self.assertEqual(provider_outcome(ResourceLimitError()), "limited")
        self.assertEqual(provider_outcome(NetworkTimeoutError()), "network_error")

    async def test_parallel_webhooks_report_their_own_provider_outcomes(self):
        def respond(request: httpx.Request) -> httpx.Response:
            if request.url.host == "wiki.invalid":
                return httpx.Response(200, json={"query": {"search": []}})
            if request.url.host == "stack.invalid":
                return httpx.Response(503)
            if request.url.params["q"].startswith("limited"):
                return httpx.Response(429)
            return httpx.Response(200, json={"items": [{"full_name": "example"}]})

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
            providers = [
                WikipediaProvider(http, "https://wiki.invalid"),
                GitHubProvider(http, "https://github.invalid"),
                StackOverflowProvider(http, "https://stack.invalid", "placeholder"),
            ]
            service = MeasuredSearchService(providers, 3, asyncio.Semaphore(2))

            async def webhook(request: web.Request) -> web.Response:
                query = SearchQuery(request.match_info["text"])
                # aiogram handles each update in a child task.
                await asyncio.create_task(service.search(query, {}))
                return web.json_response({})

            app = web.Application(middlewares=[provider_headers])
            app.router.add_post("/{text}", webhook)
            async with TestClient(TestServer(app)) as client:
                with self.assertLogs("search", "WARNING"):
                    ok, limited = await asyncio.gather(
                        client.post("/normal"), client.post("/limited")
                    )
                self.assertEqual(ok.headers["X-Provider-GitHub"], "success")
                self.assertEqual(limited.headers["X-Provider-GitHub"], "limited")
                for response in (ok, limited):
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.headers["X-Provider-Wikipedia"], "empty")
                    self.assertEqual(
                        response.headers["X-Provider-StackOverflow"], "error"
                    )

    async def test_overload_still_reaches_the_bot_error_handler(self):
        service = MeasuredSearchService([], 3, asyncio.Semaphore(0))
        with self.assertRaises(ServiceOverloadedError):
            await service.search(SearchQuery("example"), {})
