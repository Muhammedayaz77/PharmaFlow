"""Regression tests for the PharmaFlow FastAPI backend.

These tests use an isolated SQLite database and never touch production data.
"""
from datetime import date, datetime, timedelta
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web"
BACKEND_DIR = WEB_DIR / "Backend"

_TEST_DIR = tempfile.TemporaryDirectory(prefix="pharmaflow-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TEST_DIR.name) / 'test.db'}"
os.environ["PHARMAFLOW_ENV"] = "test"
os.environ["PHARMAFLOW_SEED_DEMO_DATA"] = "false"
sys.path.insert(0, str(WEB_DIR))
sys.path.insert(0, str(BACKEND_DIR))

import main  # noqa: E402
import database  # noqa: E402
from fastapi import HTTPException  # noqa: E402


class PharmaFlowDateRegressionTests(unittest.TestCase):
    def create_admin(self, username: str, expiry: date) -> int:
        with main.get_connection() as db:
            cursor = db.execute(
                """INSERT INTO admins
                   (username,password_hash,name,business_name,subscription_plan,
                    subscription_start,subscription_expiry)
                   VALUES(?,?,?,?,?,?,?)""",
                (
                    username,
                    main.hash_password("TestPassword!234"),
                    username,
                    f"{username} Business",
                    "YEARLY",
                    date.today().isoformat(),
                    expiry.isoformat(),
                ),
            )
            return cursor.lastrowid

    def test_relative_sqlite_url_resolves_inside_backend_directory(self):
        target = database.BASE_DIR / 'relative-url-regression.db'
        if target.exists():
            target.unlink()
        with patch.object(database, 'DATABASE_URL', 'sqlite:///./relative-url-regression.db'):
            connection = database._sqlite_connection()
            try:
                actual = connection.execute('PRAGMA database_list').fetchone()[2]
                self.assertEqual(Path(actual), target)
            finally:
                connection.close()
                if target.exists():
                    target.unlink()

    def test_as_date_accepts_sqlite_and_mysql_date_values(self):
        expected = date(2026, 12, 21)
        self.assertEqual(main._as_date("2026-12-21"), expected)
        self.assertEqual(main._as_date(expected), expected)
        self.assertEqual(main._as_date(datetime(2026, 12, 21, 14, 30)), expected)

    def test_subscription_accepts_future_date(self):
        admin_id = self.create_admin("date_active_test", date.today() + timedelta(days=5))
        main._check_subscription(admin_id)

    def test_subscription_rejects_expired_date(self):
        admin_id = self.create_admin("date_expired_test", date.today() - timedelta(days=1))
        with self.assertRaises(HTTPException) as error:
            main._check_subscription(admin_id)
        self.assertEqual(error.exception.status_code, 403)

    def test_employee_login_uses_date_normalization(self):
        admin_id = self.create_admin("date_login_admin", date.today() + timedelta(days=5))
        with main.get_connection() as db:
            db.execute(
                """INSERT INTO users(admin_id,username,password_hash,role,name)
                   VALUES(?,?,?,?,?)""",
                (
                    admin_id,
                    "date_login_employee",
                    main.hash_password("EmployeePassword!234"),
                    "employee",
                    "Date Test Employee",
                ),
            )
        result = main.login(
            main.LoginInput(
                username="date_login_employee",
                password="EmployeePassword!234",
            )
        )
        self.assertEqual(result["role"], "employee")
        self.assertTrue(result["token"])

    def test_private_backend_folders_are_not_publicly_mounted(self):
        mounted_paths = {getattr(route, "path", None) for route in main.app.routes}
        self.assertNotIn("/Helper", mounted_paths)
        self.assertNotIn("/data", mounted_paths)

    def test_health_reports_final_platform_brand(self):
        result = main.health()
        self.assertEqual(result["product"], "PharmaFlow")
        self.assertEqual(result["brand"], "Hind Tech Group")
        self.assertEqual(result["database_status"], "connected")

    def test_production_refuses_sqlite_database(self):
        with patch.dict(os.environ, {"PHARMAFLOW_ENV": "production", "PHARMAFLOW_SEED_DEMO_DATA": "false"}):
            with self.assertRaisesRegex(RuntimeError, "Production requires MySQL"):
                main.initialize_database()

    def test_production_requires_strong_auth_secret(self):
        from Helper import auth
        with patch.dict(os.environ, {"PHARMAFLOW_ENV": "production"}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "must be configured"):
                auth._secret()
        with patch.dict(os.environ, {"PHARMAFLOW_ENV": "production", "PHARMAFLOW_AUTH_SECRET": "too-short"}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "at least 32 characters"):
                auth._secret()
        with patch.dict(os.environ, {"PHARMAFLOW_ENV": "production", "PHARMAFLOW_AUTH_SECRET": "a" * 40}, clear=True):
            self.assertEqual(auth._secret(), b"a" * 40)


if __name__ == "__main__":
    unittest.main()
