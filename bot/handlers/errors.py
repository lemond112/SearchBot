import logging

from aiogram import Router
from aiogram.filters import ExceptionTypeFilter
from aiogram.types import ErrorEvent

from exceptions import InvalidSearchQueryError, ServiceOverloadedError

logger = logging.getLogger(__name__)
router = Router()


@router.error(ExceptionTypeFilter(InvalidSearchQueryError, ServiceOverloadedError))
async def handle_user_facing_error(event: ErrorEvent) -> None:
    if event.update.message:
        await event.update.message.answer(str(event.exception))

