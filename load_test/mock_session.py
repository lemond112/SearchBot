from datetime import datetime, timezone
from typing import Any, AsyncGenerator

from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import TelegramMethod
from aiogram.types import Chat, Message


class MockedSession(BaseSession):
    """
    Mocked session for aiogram 3 Bot to intercept all outbound Telegram Bot API calls.
    Prevents making external HTTP requests to https://api.telegram.org, avoiding rate limits
    (30 msg/sec) and token revocation during high-throughput load tests.
    """

    async def close(self) -> None:
        pass

    async def make_request(
        self,
        bot: Bot,
        method: TelegramMethod[Any],
        timeout: int | None = None,
    ) -> Any:
        returning = getattr(method, "__returning__", None)

        if returning is bool:
            return True

        return Message(
            message_id=1,
            date=datetime.now(timezone.utc),
            chat=Chat(id=1, type="private"),
        )

    async def stream_content(
        self,
        url: str,
        headers: dict[str, Any] | None = None,
        timeout: int = 30,
        chunk_size: int = 65536,
        raise_for_status: bool = True,
    ) -> AsyncGenerator[bytes, None]:
        yield b""
