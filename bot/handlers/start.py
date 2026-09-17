from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from bot.handlers.settings import get_settings_text
from bot.keyboards.settings import get_settings_keyboard
from user_settings import SettingsStorage

router_start = Router()


@router_start.message(CommandStart())
async def cmd_start(message: Message, users_settings: SettingsStorage):
    if not message.from_user:
        return
    user_id = message.from_user.id
    user_limits = users_settings.get_user_limits(user_id)
    text = get_settings_text(user_limits)
    reply_markup = get_settings_keyboard(user_limits)
    await message.answer(text, reply_markup=reply_markup, parse_mode="HTML")
