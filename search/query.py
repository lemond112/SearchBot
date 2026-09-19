from dataclasses import dataclass
from typing import ClassVar

from exceptions import InvalidSearchQueryError


@dataclass(slots=True)
class SearchQuery:
    text: str

    MIN_LENGTH: ClassVar[int] = 2
    MAX_LENGTH: ClassVar[int] = 200

    def __post_init__(self) -> None:
        self.text = self.text.strip()

        if len(self.text) < self.MIN_LENGTH:
            raise InvalidSearchQueryError(
                f"Запрос слишком короткий. Введите хотя бы {self.MIN_LENGTH} символа."
            )
        if len(self.text) > self.MAX_LENGTH:
            raise InvalidSearchQueryError(
                f"Запрос слишком длинный (максимум {self.MAX_LENGTH} символов). "
                "Попробуйте сформулировать короче."
            )
