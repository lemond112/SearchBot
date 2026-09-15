import asyncio
import logging
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

import httpx
from aiogram import Bot, Dispatcher, Router

from bot.handlers import router_search, router_settings, router_start
from config import settings
from search.providers import GitHubProvider, StackOverflow, WikipediaProvider
from search.service import SearchService
from user_settings import SettingsStorage


def setup_logging():
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    log_format = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    formatter = logging.Formatter(log_format)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    file_handler = TimedRotatingFileHandler(
        filename=log_dir / "bot.log",
        when="midnight",
        interval=1,
        backupCount=7,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    logging.basicConfig(
        level=logging.INFO,
        handlers=[console_handler, file_handler],
    )

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("aiogram").setLevel(logging.INFO)


async def main():
    setup_logging()

    client_timeout = httpx.Timeout(
        connect=0.8,
        read=1.2,
        write=0.5,
        pool=1.5,
    )
    client = httpx.AsyncClient(timeout=client_timeout)
    providers = [
        WikipediaProvider(client, settings.wikipedia_api_url),
        GitHubProvider(client, settings.github_api_url, settings.github_token),
        StackOverflow(client, settings.stackoverflow_api_url, settings.stack_api_key),
    ]

    router = Router()
    router.include_routers(router_start, router_settings, router_search)

    bot = Bot(token=settings.bot_token)
    dp = Dispatcher()
    dp.include_router(router)

    try:
        await dp.start_polling(
            bot,
            search_service=SearchService(providers),
            search_semaphore=asyncio.Semaphore(100),
            providers=providers,
            users_settings=SettingsStorage(
                {provider.name: 3 for provider in providers}
            ),
        )
    finally:
        await client.aclose()
        if bot.session:
            await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
