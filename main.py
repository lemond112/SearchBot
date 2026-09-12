import asyncio
import logging
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
import httpx
from config import settings
from search.providers import GitHubProvider, StackOverflow, WikipediaProvider
from search.result import SearchResponse
from search.service import SearchService
from user_settings import SettingsStorage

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

def format_search_results(search_results: SearchResponse,message: Message) -> list[str]:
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


def render_settings(
        users_settings: SettingsStorage,
        user_id: int
        ) -> tuple[str, InlineKeyboardMarkup]:
    lines = ["⚙️ <b>Количество ответов от провайдеров:</b>\n"]
    inline_keyboard = []

    user_limits = users_settings.get_user_limits(user_id)

    for provider_name, value in user_limits.items():
        lines.append(f" {provider_name}: <b>{value}</b>")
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
        [InlineKeyboardButton(text="✅ Сохранить и закрыть", callback_data="save_settings")]
    )

    lines.append("\nНажимайте кнопки ниже для регулировки:")
    text = "\n".join(lines)

    markup = InlineKeyboardMarkup(inline_keyboard=inline_keyboard)
    return text, markup

@router_search.message(CommandStart())
async def cmd_start(message: Message, users_settings: SettingsStorage):
    text, reply_markup = render_settings(users_settings, message.from_user.id)
    await message.answer(text, reply_markup=reply_markup, parse_mode="HTML")

@router_search.callback_query(F.data == "save_settings")
async def save_settings_handler(callback: CallbackQuery):
    await callback.message.delete()
    await callback.message.answer(
        "Настройки сохранены! Теперь введите поисковый запрос"
    )
    await callback.answer()

@router_search.callback_query(F.data.startswith("change:"))
async def change_limit_handler(callback: CallbackQuery, users_settings: SettingsStorage,):
    _, provider_name, action = callback.data.split(":")
    user_id = callback.from_user.id
    user_limits = users_settings.get_user_limits(user_id)

    if provider_name in user_limits:
        if action == "inc" and user_limits[provider_name] < 10:
            await users_settings.update_user_limit(user_id, provider_name, 1 )
        elif action == "dec" and user_limits[provider_name] > 1:
            await users_settings.update_user_limit(user_id, provider_name, -1 )

    text, reply_markup = render_settings(users_settings, user_id)

    await callback.message.edit_text(
        text, reply_markup=reply_markup, parse_mode="HTML"
    )
    await callback.answer()

@router_search.message(F.text)
async def message_handler(
        message: Message,
        search_service: SearchService,
        search_semaphore: asyncio.Semaphore,
        users_settings: SettingsStorage
    ):
    user_limit = users_settings.get_user_limits(message.from_user.id)

    async with search_semaphore:
        search_results = await search_service.search(message.text, user_limit)

    for chunk in format_search_results(search_results, message):
        await message.answer(chunk)


async def main():
    setup_logging()

    client = httpx.AsyncClient(timeout=httpx.Timeout(2))
    providers = [
        WikipediaProvider(client),
        GitHubProvider(client, settings.github_token),
        StackOverflow(client, settings.stack_api_key),
    ]

    bot = Bot(token=settings.bot_token)
    dp = Dispatcher()
    dp.include_router(router_search)

    try:
        await dp.start_polling(
            bot,
            search_service=SearchService(providers),
            search_semaphore=asyncio.Semaphore(100),
            providers=providers,
            users_settings=SettingsStorage(
                {provider.name: 3 for provider in providers}
            )
        )
    finally:
        await client.aclose()
        if bot.session:
            await bot.session.close()

if __name__ == '__main__':
    asyncio.run(main())