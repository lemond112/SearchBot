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


router_search = Router()

def format_search_results(search_results: SearchResponse, message: Message) -> str:
    if not search_results.results and not search_results.failed_providers:
        return f'Не найдены результаты по запросу: {message.text}'

    answers = []

    for failed_provider_name in search_results.failed_providers:
        answers.append(
            f"Источник {failed_provider_name} временно недоступен."
        )

    for result in search_results.results:
        answers.append(
            f'Источник: {result.source}\n'
            f'Заголовок: {result.title}\n'
            f'Описание: {result.description}\n'
            f'Ссылка: {result.url}'
        )

    return '\n\n'.join(answers)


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
    answer = format_search_results(search_results, message)
    await message.answer(answer)


async def main():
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