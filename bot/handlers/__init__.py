from aiogram import Router

from .errors import router as error_router
from .search import router as search_router
from .settings import router as settings_router
from .start import router as start_router

handlers_router = Router()
handlers_router.include_routers(
    error_router,
    start_router,
    settings_router,
    search_router,
)

__all__ = ["handlers_router"]
