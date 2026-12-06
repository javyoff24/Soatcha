import json
import os
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

# services.autoreply imports the database module, whose config is validated
# at import time. Tests use inert local values and never open a DB connection.
os.environ.setdefault("BOT_TOKEN", "123456:unit-test-token")
os.environ.setdefault("API_ID", "12345")
os.environ.setdefault("API_HASH", "unit-test-api-hash")
os.environ.setdefault("ENCRYPTION_KEY", "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=")
os.environ.setdefault("ADMIN_ID", "1")
os.environ.setdefault("DATABASE_URL", "postgresql://localhost/soatcha_test")

from services.autoreply import (
    _active,
    _choose_response,
    _inside_schedule,
    _matches_exception,
    _normalize,
    _render_response,
)


class AutoReplyLogicTests(unittest.TestCase):
    def test_cross_midnight_schedule(self):
        zone = ZoneInfo("Asia/Tashkent")
        self.assertTrue(_inside_schedule(datetime(2026, 12, 6, 23, 30, tzinfo=zone), "22:00", "08:00"))
        self.assertTrue(_inside_schedule(datetime(2026, 12, 6, 7, 59, tzinfo=zone), "22:00", "08:00"))
        self.assertFalse(_inside_schedule(datetime(2026, 12, 6, 8, 0, tzinfo=zone), "22:00", "08:00"))
        self.assertFalse(_inside_schedule(datetime(2026, 12, 6, 12, 0, tzinfo=zone), "22:00", "08:00"))

    def test_equal_schedule_times_disable_schedule(self):
        zone = ZoneInfo("Asia/Tashkent")
        self.assertFalse(_inside_schedule(datetime(2026, 12, 6, 12, 0, tzinfo=zone), "00:00", "00:00"))

    def test_modes_use_selected_timezone_and_manual_flag(self):
        row = {
            "timezone": "Asia/Tashkent",
            "auto_reply_start": "22:00",
            "auto_reply_end": "08:00",
            "auto_reply_away": True,
            "auto_reply_mode": "manual",
        }
        now = datetime(2026, 12, 6, 12, 0, tzinfo=ZoneInfo("Asia/Tashkent"))
        self.assertTrue(_active(row, now))
        row["auto_reply_mode"] = "schedule"
        self.assertFalse(_active(row, now))
        row["auto_reply_mode"] = "both"
        self.assertTrue(_active(row, now))
        row["auto_reply_mode"] = "unknown"
        self.assertFalse(_active(row, now))

    def test_keyword_matching_ignores_punctuation_and_prefers_specific_rule(self):
        row = {
            "auto_reply_message": "Default",
            "auto_reply_rules": json.dumps([
                {"keywords": ["narx"], "reply": "General price reply"},
                {"keywords": ["yetkazib berish narxi"], "reply": "Delivery price reply"},
            ]),
        }
        self.assertEqual(
            _choose_response(row, "Salom! Yetkazib berish narxi qancha?"),
            "Delivery price reply",
        )
        self.assertEqual(_normalize("  SALOM!!!  "), "salom")

    def test_exception_matches_id_and_username(self):
        sender = type("Sender", (), {"id": 123456, "username": "Some_User"})()
        self.assertTrue(_matches_exception(sender, ["123456"]))
        self.assertTrue(_matches_exception(sender, ["@some_user"]))
        self.assertFalse(_matches_exception(sender, ["another_user"]))

    def test_personal_placeholders(self):
        sender = type("Sender", (), {"first_name": "Ali", "username": "ali_01"})()
        row = {"timezone": "Asia/Tashkent"}
        self.assertEqual(
            _render_response("Salom {name} ({username})", sender, row),
            "Salom Ali (@ali_01)",
        )


if __name__ == "__main__":
    unittest.main()
