import asyncio
import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


class SettingsStorage:
    SETTINGS_FILE = DATA_DIR / "user_settings.json"
    TEMP_FILE = DATA_DIR / "temp_user_settings.json"

    def __init__(self, default_limit: dict[str, int]):
        self.default_limit = default_limit
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.users = self._load_settings()
        self._lock = asyncio.Lock()

    def _load_settings(self):
        try:
            with open(self.SETTINGS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _save_settings(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(self.TEMP_FILE, "w", encoding="utf-8") as f:
            json.dump(self.users, f, indent=4)
        os.replace(self.TEMP_FILE, self.SETTINGS_FILE)

    def get_user_limits(self, user_id: int) -> dict[str, int]:
        user_key = str(user_id)
        if user_key not in self.users:
            self.users[user_key] = self.default_limit.copy()
        return self.users[user_key]

    async def update_user_limit(
        self, user_id: int, provider_name: str, step: int
    ) -> bool:
        async with self._lock:
            user_limit = self.get_user_limits(user_id)
            provider_limit = user_limit.get(provider_name, 3)
            new_val = max(1, min(10, provider_limit + step))

            if new_val == provider_limit:
                return False

            user_limit[provider_name] = new_val
            await asyncio.to_thread(self._save_settings)
            return True
