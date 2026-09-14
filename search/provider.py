import httpx
import asyncio
import logging
from abc import ABC, abstractmethod
from aiolimiter import AsyncLimiter
from search.result import SearchResult
from exceptions import NetworkTimeoutError, ResourceLimitError, SearchProviderError
from typing import Any

logger = logging.getLogger(__name__)

class SearchProvider(ABC):
    name: str

    def __init__(self,client: httpx.AsyncClient, limiter: AsyncLimiter, url: str) -> None:
        self.client = client
        self.limiter = limiter
        self.url = url
        self.headers = {"User-Agent": "learning-bot"}


    @abstractmethod
    async def search(self, query: str, count_result: int) -> list[SearchResult]:
        pass

    async def _make_request(self, params: dict) -> dict[str, Any]:
        async with self.limiter:
            try:
                response = await self.client.get(
                    self.url,
                    params=params,
                    headers=self.headers
                )
                response.raise_for_status()
                data = response.json()

            except httpx.PoolTimeout as e:
                logger.error("Закончились свободные соединения в пуле httpx!")
                raise ResourceLimitError() from e

            except httpx.TimeoutException as e:
                logger.warning(f"Внешний сервис не ответил за 2с: {e}")
                raise NetworkTimeoutError() from e

            except httpx.HTTPStatusError as e:
                if e.response.status_code in (429, 403):
                    logger.warning(
                        f"Внешний сервис {self.name} ограничил нас по частоте, код {e.response.status_code}"
                    )
                    raise ResourceLimitError() from e
                logger.exception(f"Ошибка статуса: {e}")
                raise SearchProviderError() from e

            except Exception as e:
                logger.exception(f"Непредвиденный сбой при запросе к провайдеру: {e}")
                raise SearchProviderError() from e

            return data


    async def _safe_search(self, params: dict) -> dict[str, Any]:
        try:
            response = await asyncio.wait_for(self._make_request(params), timeout=3.0)
            return response

        except TimeoutError as e:
            logger.error(f"Очередь рейт-лимитера {self.__class__.__name__} перегружена, не дождались слота за 3с")
            raise ResourceLimitError() from e
