class SearchProviderError(Exception):
    """Базовое исключение для поисковых провайдеров."""

    def __init__(
        self,
        message: str = "Произошла неизвестная ошибка при поиске.",
    ):
        super().__init__(message)


class ResourceLimitError(SearchProviderError):
    """Исчерпаны доступные ресурсы: заняты слоты рейт-лимитера или пул соединений."""

    def __init__(
        self,
        message: str = "Слишком много запросов. Подождите пару секунд и попробуйте снова.",
    ):
        super().__init__(message)


class NetworkTimeoutError(SearchProviderError):
    """Поисковый сервис не ответил за 2 секунды."""

    def __init__(
        self,
        message: str = "Поисковый сервис временно недоступен. Попробуйте позже.",
    ):
        super().__init__(message)


class InvalidSearchQueryError(ValueError):
    """Исключение при некорректной длине или формате поискового запроса."""

    pass

class ServiceOverloadedError(SearchProviderError):
    """Слишком много одновременных поисковых запросов."""

    def __init__(
        self,
        message: str = "Все линии поиска сейчас заняты. Пожалуйста, повторите запрос через пару секунд.",
    ):
        super().__init__(message)

