import os
import unittest
from unittest.mock import patch

os.environ.setdefault("BOT_TOKEN", "123456:unit-test-token")
os.environ.setdefault("API_ID", "12345")
os.environ.setdefault("API_HASH", "unit-test-api-hash")
os.environ.setdefault("ENCRYPTION_KEY", "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=")
os.environ.setdefault("ADMIN_ID", "1")
os.environ.setdefault("DATABASE_URL", "postgresql://localhost/soatcha_test")

import asyncpg
import db


class FakePool:
    def __init__(self):
        self.released = []

    async def release(self, connection):
        self.released.append(connection)


class FakeConnection:
    pass


class ActiveTransaction:
    def __init__(self):
        self.rolled_back = False

    async def rollback(self):
        self.rolled_back = True


class InactiveTransaction:
    async def rollback(self):
        raise asyncpg.InterfaceError("cannot rollback; the transaction is not active")


class PollLockCleanupTests(unittest.IsolatedAsyncioTestCase):
    async def test_release_rolls_back_and_returns_connection(self):
        pool = FakePool()
        connection = FakeConnection()
        transaction = ActiveTransaction()
        with patch.object(db, "_db", return_value=pool):
            await db.release_bot_poll_lock((connection, transaction))
        self.assertTrue(transaction.rolled_back)
        self.assertEqual(pool.released, [connection])

    async def test_release_tolerates_already_finished_transaction(self):
        pool = FakePool()
        connection = FakeConnection()
        with patch.object(db, "_db", return_value=pool):
            await db.release_bot_poll_lock((connection, InactiveTransaction()))
        self.assertEqual(pool.released, [connection])


if __name__ == "__main__":
    unittest.main()
