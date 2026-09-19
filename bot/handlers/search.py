import logging
from typing import cast

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError
from aiogram.types import Message

from bot.utils.formatters import format_search_results
from search.query import SearchQuery
from search.service import SearchService
from user_settings import SettingsStorage

logger = logging.getLogger(__name__)
router = Router()


@router.message(F.text)
async def search_query_handler(
    message: Message,
    search_service: SearchService,
    users_settings: SettingsStorage,
):
    if not message.from_user:
        return

    query = SearchQuery(text=cast(str, message.text))
    user_limit = users_settings.get_user_limits(message.from_user.id)
    search_results = await search_service.search(query, user_limit)
    text = format_search_results(search_results)

    for chunk in text:
        try:
            await message.answer(chunk)
        except TelegramForbiddenError:
            break
        except TelegramAPIError as err:
            logger.warning(f"Ошибка отправки сообщения: {err}")
            break
