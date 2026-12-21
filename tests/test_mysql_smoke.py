"""Production-dialect smoke tests, executed against a disposable MySQL service in CI."""
from datetime import date, timedelta
import os
from pathlib import Path
import sys
import unittest

if not os.getenv("DATABASE_URL", "").lower().startswith(("mysql://", "mysql+pymysql://")):
    raise unittest.SkipTest("MySQL integration tests require a MySQL DATABASE_URL.")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "web"))
sys.path.insert(0, str(ROOT / "web" / "Backend"))

import main  # noqa: E402
import database  # noqa: E402


class PharmaFlowMySQLSmokeTests(unittest.TestCase):
    def test_database_engine_and_health(self):
        self.assertEqual(database.database_engine(), "mysql")
        health = main.health()
        self.assertEqual(health["status"], "ok")
        self.assertEqual(health["database"], "mysql")
        self.assertEqual(health["database_status"], "connected")

    def test_mysql_date_values_work_for_employee_login_and_subscription(self):
        expiry = date.today() + timedelta(days=10)
        with main.get_connection() as db:
            admin_cursor = db.execute(
                """INSERT INTO admins
                   (username,password_hash,name,business_name,subscription_plan,
                    subscription_start,subscription_expiry)
                   VALUES(?,?,?,?,?,?,?)""",
                (
                    "mysql_date_admin",
                    main.hash_password("AdminTestPassword!234"),
                    "MySQL Test Admin",
                    "MySQL Test Business",
                    "YEARLY",
                    date.today().isoformat(),
                    expiry.isoformat(),
                ),
            )
            admin_id = admin_cursor.lastrowid
            db.execute(
                """INSERT INTO users(admin_id,username,password_hash,role,name)
                   VALUES(?,?,?,?,?)""",
                (
                    admin_id,
                    "mysql_date_employee",
                    main.hash_password("EmployeeTestPassword!234"),
                    "employee",
                    "MySQL Test Employee",
                ),
            )

        result = main.login(
            main.LoginInput(
                username="mysql_date_employee",
                password="EmployeeTestPassword!234",
            )
        )
        self.assertEqual(result["role"], "employee")
        self.assertTrue(result["token"])
        main._check_subscription(admin_id)


if __name__ == "__main__":
    unittest.main()
