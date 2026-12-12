from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase

from user_settings import SettingsStorage


class SettingsStorageTests(IsolatedAsyncioTestCase):
    async def test_separate_directories_keep_independent_limits_after_reload(self):
        defaults = {"GitHub": 3}
        with TemporaryDirectory() as root:
            bot_dir = Path(root) / "bot"
            test_dir = Path(root) / "load-test"
            bot = SettingsStorage(defaults, data_dir=bot_dir)
            await bot.update_user_limit(42, "GitHub", 1)

            stand = SettingsStorage(defaults, data_dir=test_dir)
            self.assertEqual(stand.get_user_limits(42), {"GitHub": 3})
            await stand.update_user_limit(42, "GitHub", -1)

            bot = SettingsStorage(defaults, data_dir=bot_dir)
            stand = SettingsStorage(defaults, data_dir=test_dir)
            self.assertEqual(bot.get_user_limits(42), {"GitHub": 4})
            self.assertEqual(stand.get_user_limits(42), {"GitHub": 2})
