import os
import unittest
from unittest.mock import AsyncMock, patch

from cryptography.fernet import Fernet

os.environ.setdefault("BOT_TOKEN", "123456:unit-test-token")
os.environ.setdefault("API_ID", "12345")
os.environ.setdefault("API_HASH", "unit-test-api-hash")
os.environ.setdefault("ENCRYPTION_KEY", Fernet.generate_key().decode())
os.environ.setdefault("ADMIN_ID", "1")
os.environ.setdefault("DATABASE_URL", "postgresql://localhost/soatcha_test")

from services.userbot import UserbotManager


class FakeClient:
    def __init__(self, authorized=False, connect_error=None):
        self.authorized = authorized
        self.connect_error = connect_error
        self.disconnected = False

    async def connect(self):
        if self.connect_error:
            raise self.connect_error

    async def is_user_authorized(self):
        return self.authorized

    async def disconnect(self):
        self.disconnected = True


class UserbotRecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_revoked_session_is_cleared_and_automation_paused(self):
        manager = UserbotManager()
        client = FakeClient(authorized=False)
        with (
            patch("services.userbot.get_settings", new=AsyncMock(return_value={"session": "encrypted"})),
            patch("services.userbot.decrypt_session", return_value="session-string"),
            patch("services.userbot.StringSession", return_value="valid-session"),
            patch("services.userbot.TelegramClient", return_value=client),
            patch("services.userbot.clear_session", new=AsyncMock()) as clear,
            patch("services.userbot.set_value", new=AsyncMock()) as set_value,
        ):
            result = await manager.connect(123)

        self.assertIsNone(result)
        self.assertTrue(client.disconnected)
        clear.assert_awaited_once_with(123)
        self.assertEqual(
            [call.args for call in set_value.await_args_list],
            [
                ("clock_enabled", False, 123),
                ("bio_enabled", False, 123),
                ("auto_reply_enabled", False, 123),
            ],
        )

    async def test_connection_failures_use_exponential_backoff(self):
        manager = UserbotManager()
        client = FakeClient(connect_error=OSError("network unavailable"))
        with (
            patch("services.userbot.get_settings", new=AsyncMock(return_value={"session": "encrypted"})),
            patch("services.userbot.decrypt_session", return_value="session-string"),
            patch("services.userbot.StringSession", return_value="valid-session"),
            patch("services.userbot.TelegramClient", return_value=client) as factory,
        ):
            with self.assertRaises(OSError):
                await manager.connect(456)
            result = await manager.connect(456)

        self.assertIsNone(result)
        factory.assert_called_once()
        self.assertGreater(manager.retry_after[456], 0)
        self.assertEqual(manager.failures[456], 1)


if __name__ == "__main__":
    unittest.main()
