import asyncio
import logging
import sys

import httpx
from aiogram import Bot, Dispatcher

from bot.handlers import handlers_router
from config import settings
from search.providers import GitHubProvider, StackOverflowProvider, WikipediaProvider
from search.service import SearchService
from user_settings import SettingsStorage


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("aiogram").setLevel(logging.INFO)


async def main():
    setup_logging()

    if not settings.bot_token:
        logging.critical("Переменная BOT_TOKEN не задана в .env!")
        sys.exit("Ошибка: BOT_TOKEN не задан. Запуск невозможен.")

    client_timeout = httpx.Timeout(
        connect=1.0,
        read=2.0,
        write=0.5,
        pool=1.0,
    )
    client = httpx.AsyncClient(
        timeout=client_timeout,
        headers={"User-Agent": settings.user_agent or "searching-bot"},
    )
    providers = [
        WikipediaProvider(client, settings.wikipedia_api_url),
        GitHubProvider(client, settings.github_api_url, settings.github_token),
        StackOverflowProvider(
            client, settings.stackoverflow_api_url, settings.stack_api_key
        ),
    ]

    bot = Bot(token=settings.bot_token)
    dp = Dispatcher()
    dp.include_router(handlers_router)

    try:
        await dp.start_polling(
            bot,
            search_service=SearchService(
                providers,
                settings.default_results_limit,
                asyncio.Semaphore(settings.semaphore),
            ),
            providers=providers,
            users_settings=SettingsStorage(
                {
                    provider.name: settings.default_results_limit
                    for provider in providers
                }
            ),
        )
    finally:
        await client.aclose()
        if bot.session:
            await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
