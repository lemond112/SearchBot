import asyncio
import os
import httpx
from aiogram import Bot, Dispatcher, Router, F
from aiogram.types import Message
from aiogram.filters import CommandStart
from dotenv import load_dotenv
from providers.wikipedia import WikipediaProvider
from providers.github import GitHubProvider
from providers.stackoverflow import StackOverflow
from result import SearchResult
from search.service import SearchService


load_dotenv()

dp = Dispatcher()
router_search = Router()
dp.include_router(router_search)
client = httpx.AsyncClient()
providers = [
    WikipediaProvider(client),
    GitHubProvider(client),
    StackOverflow(client)
]
search_service = SearchService(providers)

def format_search_results(search_results: list[SearchResult], message: Message) -> str:
    if not search_results:
        return f'Не найдены результаты по запросу: {message.text}'

    answers = []

    for result in search_results:
        answers.append(
            f'Источник: {result.source}\n'
            f'Заголовок: {result.title}\n'
            f'Описание: {result.description}\n'
            f'Ссылка: {result.url}\n\n'
        )

    return ''.join(answers)


@router_search.message(CommandStart())
async def start_handler(message: Message):
    await message.answer('Привет! Отправь поисковый запрос.')

@router_search.message(F.text)
async def message_handler(message: Message):
    search_results = await search_service.search(message.text)
    answer = format_search_results(search_results, message)
    await message.answer(answer)


async def main():
    bot = Bot(token=os.getenv("BOT_TOKEN"))
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())