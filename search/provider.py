import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Any

import httpx
from aiolimiter import AsyncLimiter

from config import settings
from exceptions import NetworkTimeoutError, ResourceLimitError, SearchProviderError
from search.query import SearchQuery
from search.result import SearchResult

logger = logging.getLogger(__name__)


class SearchProvider(ABC):
    name: str
    url: str

    def __init__(self, client: httpx.AsyncClient, limiter: AsyncLimiter, url: str):
        self.client = client
        self.limiter = limiter
        self.url = url
        self.headers = {"User-Agent": settings.user_agent or "learning-bot"}

    @abstractmethod
    async def search(self, query: SearchQuery, count_result: int) -> list[SearchResult]:
        pass

    async def _fetch_once(
        self, target_url: str, params: dict[str, Any]
    ) -> dict[str, Any]:
        async with self.limiter:
            try:
                response = await self.client.get(
                    target_url, params=params, headers=self.headers
                )
                response.raise_for_status()
                return response.json()
            except httpx.PoolTimeout as e:
                logger.error(
                    f"[{self.name}] Закончились свободные соединения в пуле httpx!"
                )
                raise ResourceLimitError() from e
            except (httpx.TimeoutException, httpx.NetworkError) as e:
                logger.warning(
                    f"[{self.name}] Сбой сети или таймаут при обращении к сервису: {e}"
                )
                raise NetworkTimeoutError() from e
            except httpx.HTTPStatusError as e:
                status = e.response.status_code
                if status in (429, 403):
                    logger.warning(
                        f"[{self.name}] Сервис ограничил нас по частоте (HTTP {status})"
                    )
                    raise ResourceLimitError() from e
                logger.exception(
                    f"[{self.name}] Ошибка статуса внешнего сервиса (HTTP {status})"
                )
                raise SearchProviderError() from e
            except Exception as e:
                logger.exception(
                    f"[{self.name}] Непредвиденный сбой при запросе к провайдеру"
                )
                raise SearchProviderError() from e

    async def _fetch_with_retry(
        self, params: dict[str, Any], url: str | None = None
    ) -> dict[str, Any]:
        if url is None:
            url = self.url

        max_attempts = 2

        for attempt in range(1, max_attempts + 1):
            try:
                return await self._fetch_once(url, params)
            except NetworkTimeoutError:
                if attempt == max_attempts:
                    logger.warning(
                        f"[{self.name}] Сеть не ответила после {max_attempts} попыток"
                    )
                    raise

                logger.info(f"[{self.name}] Таймаут сети. Быстрый повтор попытки 2...")
                await asyncio.sleep(0.1)

        raise NetworkTimeoutError(f"[{self.name}] Не удалось получить ответ от сервиса")

    async def _safe_search(
        self, params: dict[str, Any], url: str | None = None
    ) -> dict[str, Any]:
        try:
            return await asyncio.wait_for(
                self._fetch_with_retry(params, url), timeout=3.0
            )
        except TimeoutError as e:
            logger.error(
                f"[{self.name}] Очередь рейт-лимитера перегружена или сервис не уложился в лимит 3с"
            )
            raise ResourceLimitError() from e
