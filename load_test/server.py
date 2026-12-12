import argparse
import asyncio
import logging
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
from aiogram import Bot, Dispatcher
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiohttp import web

from bot.handlers import handlers_router
from config import settings
from load_test.metrics import MeasuredSearchService, provider_headers
from load_test.mock_providers import create_mock_providers
from load_test.mock_session import MockedSession
from search.providers import GitHubProvider, StackOverflowProvider, WikipediaProvider
from search.service import SearchService
from user_settings import SettingsStorage

logger = logging.getLogger("load_test.server")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="SearchBot Load Testing Webhook Server"
    )
    parser.add_argument(
        "--host",
        type=str,
        default="127.0.0.1",
        help="Host to bind the webhook server (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="Port to bind the webhook server (default: 8080)",
    )
    parser.add_argument(
        "--path",
        type=str,
        default="/webhook",
        help="Webhook URL path (default: /webhook)",
    )
    parser.add_argument(
        "--real-providers",
        action="store_true",
        help="Use real external APIs instead of mock providers (to test aiolimiter/timeouts under load)",
    )
    parser.add_argument(
        "--simulated-delay-ms",
        type=float,
        default=25.0,
        help="Simulated network latency in milliseconds per mock provider (default: 25ms)",
    )
    parser.add_argument(
        "--semaphore-limit",
        type=int,
        default=settings.semaphore,
        help=f"Concurrent search semaphore limit (default: {settings.semaphore})",
    )
    parser.add_argument(
        "--handle-in-background",
        action="store_true",
        default=False,
        help="Run handlers in background task (fast 200 OK, default: False for accurate latency measurement)",
    )
    return parser.parse_args()


async def health_check_handler(request: web.Request) -> web.Response:
    mode = request.app["test_mode"]
    return web.json_response({"status": "ok", "mode": mode})


def create_app(args: argparse.Namespace) -> web.Application:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    # HTTPX logs request URLs at INFO, including query parameters with API keys.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("aiogram").setLevel(logging.WARNING)
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)

    # Telegram calls are mocked even when the search providers are real.
    bot = Bot(token="1234567890:TEST_TOKEN_FOR_LOAD_TESTING", session=MockedSession())

    # Build providers (Mock by default, Real if --real-providers passed)
    http_client = None
    if args.real_providers:
        logger.warning(
            "Running with REAL external providers (Wikipedia, GitHub, StackOverflow). "
            "High RPS will hit rate limits and trigger ResourceLimitError timeouts!"
        )
        client_timeout = httpx.Timeout(
            connect=0.8,
            read=1.2,
            write=0.5,
            pool=1.5,
        )
        http_client = httpx.AsyncClient(
            timeout=client_timeout,
            headers={"User-Agent": settings.user_agent or "learning-bot"},
        )
        providers = [
            WikipediaProvider(http_client, settings.wikipedia_api_url),
            GitHubProvider(http_client, settings.github_api_url, settings.github_token),
            StackOverflowProvider(
                http_client, settings.stackoverflow_api_url, settings.stack_api_key
            ),
        ]
        mode = "real_providers"
    else:
        logger.info(
            f"Running with MOCK providers (simulated latency {args.simulated_delay_ms}ms). "
            "Safe for high-concurrency 100+ RPS tests."
        )
        providers = create_mock_providers(simulated_delay_ms=args.simulated_delay_ms)
        mode = "mock_providers"

    search_semaphore = asyncio.Semaphore(args.semaphore_limit)
    service_class = (
        SearchService if args.handle_in_background else MeasuredSearchService
    )
    search_service = service_class(
        providers, settings.default_results_limit, search_semaphore
    )
    default_limits = {
        provider.name: settings.default_results_limit for provider in providers
    }
    settings_dir = TemporaryDirectory(prefix="searchbot-load-test-")
    users_settings = SettingsStorage(default_limits, data_dir=Path(settings_dir.name))

    dp = Dispatcher()
    dp.include_router(handlers_router)

    # Populate workflow data for DI injection into handlers
    dp["search_service"] = search_service
    dp["providers"] = providers
    dp["users_settings"] = users_settings

    app = web.Application(
        middlewares=[] if args.handle_in_background else [provider_headers]
    )
    app["test_mode"] = mode
    app["http_client"] = http_client

    # Health check route
    app.router.add_get("/health", health_check_handler)

    # Register aiogram webhook handler
    webhook_handler = SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        handle_in_background=args.handle_in_background,
        search_service=search_service,
        providers=providers,
        users_settings=users_settings,
    )
    webhook_handler.register(app, path=args.path)
    setup_application(app, dp, bot=bot)

    async def on_cleanup(app_: web.Application):
        try:
            if app_.get("http_client"):
                await app_["http_client"].aclose()
        finally:
            settings_dir.cleanup()

    app.on_cleanup.append(on_cleanup)
    return app


def main():
    args = parse_args()
    app = create_app(args)
    logger.info(
        f"Starting load-testing webhook server on http://{args.host}:{args.port}{args.path}"
    )
    web.run_app(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
