import hashlib
import hmac
import json
import os
import time
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from urllib.parse import urlencode

from cryptography.fernet import Fernet

os.environ.setdefault("BOT_TOKEN", "123456:TEST_TOKEN")
os.environ.setdefault("API_ID", "1")
os.environ.setdefault("API_HASH", "test-api-hash")
os.environ.setdefault("ENCRYPTION_KEY", Fernet.generate_key().decode())
os.environ.setdefault("ADMIN_ID", "1")
os.environ.setdefault("DATABASE_URL", "postgresql://test:test@127.0.0.1:5432/test")

from aiohttp import web
from telethon.tl.types import UserStatusOffline, UserStatusOnline, UserStatusRecently

from services.autoreply import _choose_response, _inside_schedule, _matches_exception, _owner_is_online
from miniapp import _wordle_score, _wordle_answer, validate_init_data
from handlers.inline import _wordle_grid
import db


class AutoReplyTests(unittest.TestCase):
    def test_overnight_schedule(self):
        self.assertTrue(_inside_schedule(datetime(2026, 12, 6, 23, 30), "22:00", "08:00"))
        self.assertTrue(_inside_schedule(datetime(2026, 12, 6, 7, 59), "22:00", "08:00"))
        self.assertFalse(_inside_schedule(datetime(2026, 12, 6, 8, 0), "22:00", "08:00"))

    def test_daytime_schedule_boundaries(self):
        self.assertTrue(_inside_schedule(datetime(2026, 12, 6, 9, 0), "09:00", "17:00"))
        self.assertFalse(_inside_schedule(datetime(2026, 12, 6, 17, 0), "09:00", "17:00"))
        self.assertFalse(_inside_schedule(datetime(2026, 12, 6, 12, 0), "12:00", "12:00"))

    def test_keyword_matching_uses_word_boundaries(self):
        row = {"auto_reply_message": "Default", "auto_reply_rules": json.dumps([
            {"keywords": ["hello", "hi"], "reply": "Greeting"}
        ])}
        self.assertEqual(_choose_response(row, "Say HELLO please"), "Greeting")
        self.assertEqual(_choose_response(row, "helloworld"), "Default")

    def test_exception_matches_username_and_id(self):
        sender = SimpleNamespace(username="ExampleUser", id=98765)
        self.assertTrue(_matches_exception(sender, ["@exampleuser"]))
        self.assertTrue(_matches_exception(sender, ["98765"]))
        self.assertFalse(_matches_exception(sender, ["other"]))

    def test_only_explicit_offline_status_allows_reply(self):
        class Client:
            def __init__(self, status):
                self.status = status
            async def get_me(self):
                return SimpleNamespace(status=self.status)

        offline = UserStatusOffline(was_online=datetime.now(timezone.utc) - timedelta(minutes=2))
        online = UserStatusOnline(expires=datetime.now(timezone.utc) + timedelta(minutes=5))
        async def run():
            self.assertFalse(await _owner_is_online(Client(offline)))
            self.assertTrue(await _owner_is_online(Client(online)))
            self.assertTrue(await _owner_is_online(Client(UserStatusRecently())))
            self.assertTrue(await _owner_is_online(Client(None)))
        import asyncio
        asyncio.run(run())


class WordleTests(unittest.TestCase):
    def test_wordle_guess_validation_accepts_every_daily_length(self):
        import miniapp
        from datetime import timedelta
        start = datetime(2026, 12, 7).date()
        for size in range(3, 10):
            day = next(
                start + timedelta(days=offset)
                for offset in range(365)
                if miniapp._wordle_length(start + timedelta(days=offset)) == size
            )
            answer = miniapp._wordle_answer(day)
            self.assertEqual(miniapp._validate_wordle_guess(answer.upper(), day), answer)
            with self.assertRaises(ValueError):
                miniapp._validate_wordle_guess(answer[:-1], day)

    def test_wordle_guess_validation_normalizes_uzbek_apostrophes(self):
        import miniapp
        from datetime import timedelta
        start = datetime(2026, 12, 7).date()
        day = next(start + timedelta(days=offset) for offset in range(365)
                   if miniapp._wordle_length(start + timedelta(days=offset)) == 5)
        self.assertEqual(miniapp._validate_wordle_guess("o‘qish", day), "oqish")

    def test_duplicate_letters_are_scored_once(self):
        self.assertEqual(
            _wordle_score("allee", "apple"),
            ["correct", "present", "absent", "absent", "correct"],
        )

    def test_daily_answer_is_deterministic_and_launch_day_stays_five_letters(self):
        day = datetime(2026, 12, 6).date()
        self.assertEqual(_wordle_answer(day), _wordle_answer(day))
        self.assertEqual(len(_wordle_answer(day)), 5)

    def test_fallback_words_are_included_in_the_guess_dictionary(self):
        import miniapp
        expected = {
            word for word in miniapp._WORDLE_FALLBACK.split()
            if 3 <= len(word) <= 9 and word.isascii() and word.isalpha()
        }
        self.assertTrue(expected)
        self.assertTrue(expected.issubset(miniapp.WORDLE_ALLOWED))

    def test_dictionary_has_valid_words_for_every_supported_length(self):
        import miniapp
        self.assertGreaterEqual(len(miniapp.WORDLE_DICTIONARY), 10000)
        self.assertGreaterEqual(len(miniapp.WORDLE_ALLOWED), 10000)
        for size in range(3, 10):
            words = miniapp.WORDLE_ANSWERS_BY_LENGTH[size]
            self.assertTrue(words, f"Missing {size}-letter answer pool")
            self.assertEqual(len(words), len(set(words)))
            for word in words:
                self.assertRegex(word, rf"^[a-z]{{{size}}}$")
                self.assertIn(word, miniapp.WORDLE_ALLOWED)

    def test_inline_wordle_grid_supports_every_daily_word_length(self):
        from datetime import timedelta
        import miniapp
        from handlers.inline import _wordle_grid

        start = datetime(2026, 12, 7).date()
        for size in range(3, 10):
            puzzle_date = next(
                start + timedelta(days=offset)
                for offset in range(365)
                if miniapp._wordle_length(start + timedelta(days=offset)) == size
            )
            answer = _wordle_answer(puzzle_date)
            rendered = _wordle_grid([{"word": answer}], puzzle_date)
            self.assertEqual(len(rendered.splitlines()), 1)
            self.assertEqual(len(rendered.splitlines()[0]), size)
            self.assertEqual(set(rendered), {"🟩"})

    def test_daily_answer_cycle_uses_deterministic_lengths_from_three_to_nine(self):
        from datetime import timedelta
        import miniapp
        start = datetime(2026, 12, 7).date()
        lengths = set()
        for offset in range(365):
            day = start + timedelta(days=offset)
            answer = _wordle_answer(day)
            self.assertEqual(len(answer), miniapp._wordle_length(day))
            self.assertIn(len(answer), range(3, 10))
            self.assertIn(answer, miniapp.WORDLE_ANSWERS_BY_LENGTH[len(answer)])
            self.assertEqual(answer, _wordle_answer(day))
            lengths.add(len(answer))
        self.assertEqual(lengths, set(range(3, 10)))


class MiniAppAuthTests(unittest.TestCase):
    token = "123456:TEST_TOKEN"

    def make_init_data(self, auth_date=None):
        values = {
            "auth_date": str(auth_date or int(time.time())),
            "user": json.dumps({"id": 12345, "first_name": "Test"}, separators=(",", ":")),
        }
        secret = hmac.new(self.token.encode(), b"WebAppData", hashlib.sha256).digest()
        check = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
        values["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        return urlencode(values)

    def test_valid_init_data_returns_user(self):
        user = validate_init_data(self.make_init_data(), self.token)
        self.assertEqual(user["id"], 12345)

    def test_expired_init_data_is_rejected(self):
        expired = self.make_init_data(int(time.time()) - 90000)
        with self.assertRaises(web.HTTPUnauthorized):
            validate_init_data(expired, self.token)

    def test_duplicate_init_data_fields_are_rejected(self):
        valid = self.make_init_data()
        with self.assertRaises(web.HTTPUnauthorized):
            validate_init_data(valid + "&auth_date=" + str(int(time.time())), self.token)



class ApiKeyAndMcpAuthTests(unittest.TestCase):
    def test_bearer_api_key_is_extracted(self):
        from api_keys import request_api_key
        request = SimpleNamespace(headers={"Authorization": "Bearer sct_example-secret"})
        self.assertEqual(request_api_key(request), "sct_example-secret")

    def test_x_api_key_fallback_is_supported(self):
        from api_keys import request_api_key
        request = SimpleNamespace(headers={"X-API-Key": "sct_example-secret"})
        self.assertEqual(request_api_key(request), "sct_example-secret")

    def test_read_scope_cannot_write(self):
        from api_keys import require_scope
        with self.assertRaises(web.HTTPForbidden):
            require_scope({"_auth_scopes": ["read"]}, "write")

    def test_read_write_scope_can_write(self):
        from api_keys import require_scope
        require_scope({"_auth_scopes": ["read", "write"]}, "write")

    def test_mcp_private_call_explains_bearer_key_when_missing_auth(self):
        import asyncio
        from mcp_server import _authenticated_user

        class Request(dict):
            headers = {}
            app = {"bot_token": "123456:TEST_TOKEN"}

        with self.assertRaises(web.HTTPUnauthorized) as caught:
            asyncio.run(_authenticated_user(Request()))
        self.assertIn("Authorization: Bearer", caught.exception.text)

    def test_mcp_wordle_schema_supports_three_to_nine_letters(self):
        from mcp_server import TOOLS
        tool = next(item for item in TOOLS if item["name"] == "soatcha_submit_wordle_guess")
        schema = tool["inputSchema"]["properties"]["guess"]
        self.assertEqual(schema["pattern"], "^[a-zA-Z]{3,9}$")
        self.assertEqual(schema["minLength"], 3)
        self.assertEqual(schema["maxLength"], 9)

    def test_mcp_auto_reply_modes_match_rest_validation(self):
        from mcp_server import TOOLS
        tool = next(item for item in TOOLS if item["name"] == "soatcha_update_auto_reply")
        modes = tool["inputSchema"]["properties"]["auto_reply_mode"]["enum"]
        self.assertEqual(set(modes), {"always", "manual", "schedule", "both"})


class McpEnvelopeTests(unittest.TestCase):
    def test_mcp_envelope_accepts_valid_request(self):
        from mcp_server import _validate_rpc_envelope
        self.assertEqual(
            _validate_rpc_envelope({"jsonrpc": "2.0", "id": 7, "method": "tools/list"}),
            ("tools/list", 7, {}),
        )

    def test_mcp_envelope_rejects_wrong_protocol_version(self):
        from mcp_server import _validate_rpc_envelope
        with self.assertRaises(ValueError):
            _validate_rpc_envelope({"jsonrpc": "1.0", "id": 1, "method": "ping"})

    def test_mcp_envelope_rejects_boolean_request_id(self):
        from mcp_server import _validate_rpc_envelope
        with self.assertRaises(ValueError):
            _validate_rpc_envelope({"jsonrpc": "2.0", "id": True, "method": "ping"})

    def test_mcp_envelope_rejects_non_object_params(self):
        from mcp_server import _validate_rpc_envelope
        with self.assertRaises(TypeError):
            _validate_rpc_envelope({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": []})


class PollingLockTests(unittest.IsolatedAsyncioTestCase):
    async def test_postgres_polling_lock_is_released(self):
        class FakeTransaction:
            def __init__(self):
                self.is_active = False
                self.rolled_back = False
            async def start(self):
                self.is_active = True
            async def rollback(self):
                self.rolled_back = True
                self.is_active = False

        class FakeConnection:
            def __init__(self):
                self.queries = []
                self.tx = FakeTransaction()
            def transaction(self):
                return self.tx
            async def execute(self, query, *args):
                self.queries.append((query, args))

        class FakePool:
            def __init__(self):
                self.connection = FakeConnection()
                self.released = False
            async def acquire(self):
                return self.connection
            async def release(self, connection):
                self.released = connection is self.connection

        previous = db._pool
        pool = FakePool()
        db._pool = pool
        try:
            lock = await db.acquire_bot_poll_lock()
            connection, transaction = lock
            self.assertIs(connection, pool.connection)
            self.assertTrue(transaction.is_active)
            self.assertIn("pg_advisory_xact_lock", pool.connection.queries[0][0])
            await db.release_bot_poll_lock(lock)
            self.assertTrue(transaction.rolled_back)
            self.assertTrue(pool.released)
        finally:
            db._pool = previous


if __name__ == "__main__":
    unittest.main()
