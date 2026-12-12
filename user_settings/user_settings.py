import asyncio
import json
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


class SettingsStorage:
    def __init__(self, default_limit: dict[str, int], *, data_dir: Path = DATA_DIR):
        self.default_limit = default_limit
        self.settings_file = data_dir / "user_settings.json"
        data_dir.mkdir(parents=True, exist_ok=True)
        self.users = self._load_settings()
        self._lock = asyncio.Lock()

    def _load_settings(self):
        try:
            with self.settings_file.open(encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _write_file(self, content: str) -> None:
        data_dir = self.settings_file.parent
        data_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w",
            dir=data_dir,
            delete=False,
            encoding="utf-8",
        ) as f:
            f.write(content)
            temp_path = Path(f.name)
        temp_path.replace(self.settings_file)

    def get_user_limits(self, user_id: int) -> dict[str, int]:
        user_key = str(user_id)
        saved_limits = self.users.get(user_key, {})
        return self.default_limit | saved_limits

    async def update_user_limit(
        self, user_id: int, provider_name: str, step: int
    ) -> bool:
        user_key = str(user_id)

        async with self._lock:
            if provider_name not in self.default_limit:
                return False

            if user_key not in self.users:
                self.users[user_key] = self.default_limit.copy()

            user_limit = self.users[user_key]
            provider_limit = user_limit.get(
                provider_name, self.default_limit[provider_name]
            )
            new_val = max(1, min(10, provider_limit + step))

            if new_val == provider_limit:
                return False

            user_limit[provider_name] = new_val
            payload = json.dumps(self.users, indent=4)

            await asyncio.to_thread(self._write_file, payload)

        return True
