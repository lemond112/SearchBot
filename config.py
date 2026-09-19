import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    bot_token: str | None = os.getenv("BOT_TOKEN")
    github_token: str | None = os.getenv("GITHUB_TOKEN")
    stack_api_key: str | None = os.getenv("STACKOVERFLOW_API_TOKEN")

    github_api_url: str = "https://api.github.com/search/repositories"
    wikipedia_api_url: str = "https://{lang}.wikipedia.org/w/api.php"
    stackoverflow_api_url: str = "https://api.stackexchange.com/2.3/search/advanced"

    user_agent: str | None = os.getenv("USER_AGENT")

    semaphore: int = 100
    default_results_limit: int = 3


settings = Settings()
