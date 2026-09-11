import asyncio
import httpx
from config import settings
from aiogram import Bot, Dispatcher, Router, F
from aiogram.types import Message
from aiogram.filters import CommandStart
from providers.wikipedia import WikipediaProvider
from providers.github import GitHubProvider
from providers.stackoverflow import StackOverflow
from result import SearchResponse
from search.service import SearchService
import logging
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

router_search = Router()
TELEGRAM_LIMIT = 4000    # 96 запас под разделители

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

def format_search_results(search_results: SearchResponse, message: Message) -> list[str]:
    if not search_results.results and not search_results.failed_providers:
        return [f'Не найдены результаты по запросу: {message.text}']

    groups = [[]]
    length = 0

    def add_block(block: str) -> None:
        nonlocal length
        if length + len(block) > TELEGRAM_LIMIT and groups[-1]:
            groups.append([])
            length = 0
        groups[-1].append(block)
        length += len(block)

    for name in search_results.failed_providers:
        add_block(f'Источник {name} временно недоступен.')

    for result in search_results.results:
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


@router_search.message(CommandStart())
async def start_handler(message: Message):
    await message.answer('Привет! Отправь поисковый запрос.')

@router_search.message(F.text)
async def message_handler(
        message: Message,
        search_service: SearchService,
        search_semaphore: asyncio.Semaphore
    ):
    async with search_semaphore:
        search_results = await search_service.search(message.text)

    for chunk in format_search_results(search_results, message):
        await message.answer(chunk)


async def main():
    setup_logging()
    bot = Bot(token=settings.bot_token)
    dp = Dispatcher()
    dp.include_router(router_search)
    client_timeout = httpx.Timeout(2)
    client = httpx.AsyncClient(timeout=client_timeout)
    providers = [
        WikipediaProvider(client),
        GitHubProvider(client, settings.github_token),
        StackOverflow(client, settings.stack_api_key),
    ]
    search_service = SearchService(providers)
    search_semaphore = asyncio.Semaphore(100)

    try:
        await dp.start_polling(
            bot,
            search_service=search_service,
            search_semaphore=search_semaphore
        )
    finally:
        await client.aclose()
        if bot.session:
            await bot.session.close()

if __name__ == '__main__':
    asyncio.run(main())