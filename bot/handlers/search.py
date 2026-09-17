from asyncio import Semaphore
from typing import cast

from aiogram import F, Router
from aiogram.types import Message

from bot.utils.formatters import format_search_results
from exceptions import InvalidSearchQueryError
from search.query import SearchQuery
from search.service import SearchService
from user_settings import SettingsStorage

router_search = Router()


@router_search.message(F.text)
async def search_query_handler(
    message: Message,
    search_service: SearchService,
    search_semaphore: Semaphore,
    users_settings: SettingsStorage,
):
    if not message.from_user:
        return

    try:
        query = SearchQuery(text=cast(str, message.text))
    except InvalidSearchQueryError as err:
        await message.answer(str(err))
        return

    user_limit = users_settings.get_user_limits(message.from_user.id)

    async with search_semaphore:
        search_results = await search_service.search(query, user_limit)

    text = format_search_results(search_results)

    for chunk in text:
        await message.answer(chunk)
