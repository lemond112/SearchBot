from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def get_settings_keyboard(user_limits: dict[str, int]) -> InlineKeyboardMarkup:
    inline_keyboard = []

    for provider_name, value in user_limits.items():
        row = [
            InlineKeyboardButton(
                text=f"➖ {provider_name}",
                callback_data=f"change:{provider_name}:dec",
            ),
            InlineKeyboardButton(
                text=f"➕ {provider_name}",
                callback_data=f"change:{provider_name}:inc",
            ),
        ]
        inline_keyboard.append(row)

    inline_keyboard.append(
        [
            InlineKeyboardButton(
                text="✅ Сохранить и закрыть", callback_data="save_settings"
            )
        ]
    )

    return InlineKeyboardMarkup(inline_keyboard=inline_keyboard)
