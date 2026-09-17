from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from bot.keyboards.settings import get_settings_keyboard
from user_settings import SettingsStorage

router_settings = Router()


def get_settings_text(user_limits: dict[str, int]) -> str:
    lines = ["⚙️ <b>Количество ответов от провайдеров:</b>\n"]

    for provider_name, value in user_limits.items():
        lines.append(f" {provider_name}: <b>{value}</b>")

    lines.append("\nНажимайте кнопки ниже для регулировки:")
    return "\n".join(lines)


@router_settings.callback_query(F.data == "save_settings")
async def save_settings_handler(callback: CallbackQuery):
    if not isinstance(callback.message, Message):
        return

    await callback.message.delete()
    await callback.message.answer(
        "Настройки сохранены! Теперь введите поисковый запрос"
    )
    await callback.answer()


@router_settings.callback_query(F.data.startswith("change:"))
async def change_limit_handler(
    callback: CallbackQuery,
    users_settings: SettingsStorage,
):
    if not callback.data or not isinstance(callback.message, Message):
        return

    _, provider_name, action = callback.data.split(":")
    user_id = callback.from_user.id
    user_limits = users_settings.get_user_limits(user_id)

    step = 1 if action == "inc" else -1
    updated = await users_settings.update_user_limit(user_id, provider_name, step)

    if not updated:
        msg = "Достигнут максимум" if action == "inc" else "Достигнут минимум"
        await callback.answer(msg, show_alert=False)
        return

    text = get_settings_text(user_limits)
    reply_markup = get_settings_keyboard(user_limits)

    await callback.message.edit_text(text, reply_markup=reply_markup, parse_mode="HTML")
    await callback.answer()
