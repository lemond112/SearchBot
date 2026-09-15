from asyncio import Semaphore

from aiogram import F, Router
from aiogram.types import Message

from bot.utils.formatters import format_search_results
from search.service import SearchService
from user_settings import SettingsStorage


router_search = Router()

@router_search.message(F.text)
async def search_query_handler(
        message: Message,
        search_service: SearchService,
        search_semaphore: Semaphore,
        users_settings: SettingsStorage
    ):
    query = message.text.strip()

    if len(query) < 2:
        await message.answer("Запрос слишком короткий. Введите хотя бы 2 символа.")
        return

    if len(query) > 200:
        await message.answer(
            "Запрос слишком длинный (максимум 200 символов). Попробуйте сформулировать короче."
        )
        return

    user_limit = users_settings.get_user_limits(message.from_user.id)

    async with search_semaphore:
        search_results = await search_service.search(query, user_limit)

    text = format_search_results(search_results)

    for chunk in text:
        await message.answer(chunk)