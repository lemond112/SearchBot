import asyncio
import os
from aiogram import Bot, Dispatcher, Router
from aiogram.types import Message
from dotenv import load_dotenv

load_dotenv()

dp = Dispatcher()
router_search = Router()
dp.include_router(router_search)


@router_search.message()
async def message_handler(message: Message):
    await message.answer('Hello from my bot!')

async def main():
    bot = Bot(token=os.getenv("BOT_TOKEN"))
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())