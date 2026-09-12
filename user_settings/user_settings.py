import json
import asyncio
import os

class SettingsStorage:
    SETTINGS_FILE = "user_settings/user_settings.json"
    TEMP_FILE = "user_settings/temp_user_settings.json"

    def __init__(self, default_limit: dict[str, int]):
        self.default_limit = default_limit
        self.users = self._load_settings()
        self._lock = asyncio.Lock()

    def _load_settings(self):
        try:
            with open(self.SETTINGS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_settings(self):
        with open(self.TEMP_FILE, "w", encoding="utf-8") as f:
            json.dump(self.users, f, indent=4)
        os.replace(self.TEMP_FILE, self.SETTINGS_FILE)

    def get_user_limits(self, user_id: int) -> dict[str, int]:
        user_id = str(user_id)
        if user_id not in self.users:
            self.users[user_id] = self.default_limit.copy()
        return self.users[user_id]

    async def update_user_limit(self, user_id: int, provider_name: str, step: int) -> None:
        async with self._lock:
            user_limit = self.get_user_limits(user_id)
            provider_limit = user_limit.get(provider_name, 3)
            user_limit[provider_name] = provider_limit + step
            await asyncio.to_thread(self._save_settings)
