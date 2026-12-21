"""PharmaFlow database layer.

Local development: SQLite.
Production/hosting: MySQL.

Set DATABASE_URL to choose the database:
  sqlite:///./hind_pharma.db
  mysql+pymysql://USER:PASSWORD@HOST:3306/DATABASE
"""

from datetime import date
from pathlib import Path
import os
import sqlite3
from urllib.parse import unquote, urlparse

try:
    import pymysql
    from pymysql.cursors import DictCursor
except ImportError:
    pymysql = None
    DictCursor = None

try:
    from Helper.password import hash_password
except ModuleNotFoundError:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from Helper.password import hash_password


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_SQLITE_PATH = BASE_DIR / "hind_pharma.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_SQLITE_PATH}")
DB_ENGINE = "mysql" if DATABASE_URL.lower().startswith(("mysql://", "mysql+pymysql://")) else "sqlite"


def database_engine():
    return DB_ENGINE


def _mysql_connection():
    if pymysql is None:
        raise RuntimeError("PyMySQL is required for MySQL. Install the Backend requirements.")
    parsed = urlparse(DATABASE_URL.replace("mysql+pymysql://", "mysql://", 1))
    if not parsed.hostname or not parsed.path.strip("/"):
        raise RuntimeError("Invalid MySQL DATABASE_URL.")
    return pymysql.connect(
        host=parsed.hostname,
        port=parsed.port or 3306,
        user=unquote(parsed.username or ""),
        password=unquote(parsed.password or ""),
        database=parsed.path.lstrip("/"),
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
    )


def _sqlite_connection():
    parsed = urlparse(DATABASE_URL)
    raw_path = parsed.path or str(DEFAULT_SQLITE_PATH)
    if parsed.netloc:
        raw_path = f"/{parsed.netloc}{raw_path}"
    elif raw_path.startswith("//"):
        raw_path = raw_path[1:]  # Four-slash SQLite URLs represent absolute paths.
    elif raw_path.startswith("/"):
        raw_path = raw_path.lstrip("/")  # Three-slash SQLite URLs represent relative paths.
    path = Path(raw_path)
    if not path.is_absolute():
        path = BASE_DIR / path
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _mysql_sql(sql):
    sql = sql.replace("INSERT OR IGNORE", "INSERT IGNORE")
    return sql.replace("?", "%s")


class DatabaseConnection:
    def __init__(self):
        self.engine = DB_ENGINE
        self.raw = _mysql_connection() if self.engine == "mysql" else _sqlite_connection()

    def execute(self, sql, params=()):
        if self.engine == "mysql":
            cursor = self.raw.cursor()
            cursor.execute(_mysql_sql(sql), params)
            return cursor
        return self.raw.execute(sql, params)

    def executemany(self, sql, params):
        if self.engine == "mysql":
            cursor = self.raw.cursor()
            cursor.executemany(_mysql_sql(sql), params)
            return cursor
        return self.raw.executemany(sql, params)

    def executescript(self, script):
        if self.engine == "mysql":
            for statement in script.split(";"):
                statement = statement.strip()
                if statement:
                    self.raw.cursor().execute(statement)
            return
        return self.raw.executescript(script)

    def commit(self):
        self.raw.commit()

    def rollback(self):
        self.raw.rollback()

    def close(self):
        self.raw.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type is None:
                self.commit()
            else:
                self.rollback()
        finally:
            self.close()


def get_connection():
    return DatabaseConnection()


def _next_year(value: date) -> date:
    try:
        return value.replace(year=value.year + 1)
    except ValueError:
        return value.replace(year=value.year + 1, day=28)


SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS super_admins(id INTEGER PRIMARY KEY AUTOINCREMENT,username TEXT NOT NULL UNIQUE,password_hash TEXT NOT NULL,name TEXT NOT NULL,is_active INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS superAdminTenants(id INTEGER PRIMARY KEY AUTOINCREMENT,slug TEXT NOT NULL UNIQUE,business_name TEXT NOT NULL,subtitle TEXT,address TEXT,phone TEXT,email TEXT,dl_20b TEXT,dl_21b TEXT,fssai TEXT,gstin TEXT,logo TEXT,barcode TEXT,upi TEXT,is_active INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS superAdminApplications(id INTEGER PRIMARY KEY AUTOINCREMENT,tenant_id INTEGER,admin_username TEXT NOT NULL,admin_name TEXT,application_status TEXT NOT NULL DEFAULT 'pending_payment',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(tenant_id) REFERENCES superAdminTenants(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS superAdminPayments(id INTEGER PRIMARY KEY AUTOINCREMENT,application_id INTEGER NOT NULL,tenant_id INTEGER,amount REAL NOT NULL DEFAULT 0,payment_status TEXT NOT NULL DEFAULT 'pending',transaction_id TEXT,payment_method TEXT,paid_at TEXT,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(application_id) REFERENCES superAdminApplications(id) ON DELETE CASCADE,FOREIGN KEY(tenant_id) REFERENCES superAdminTenants(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS superAdminActivityLogs(id INTEGER PRIMARY KEY AUTOINCREMENT,action TEXT NOT NULL,tenant_id INTEGER,application_id INTEGER,details TEXT,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(tenant_id) REFERENCES superAdminTenants(id) ON DELETE SET NULL,FOREIGN KEY(application_id) REFERENCES superAdminApplications(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS admins(id INTEGER PRIMARY KEY AUTOINCREMENT,username TEXT NOT NULL UNIQUE,password_hash TEXT NOT NULL,name TEXT,business_name TEXT NOT NULL,phone TEXT,email TEXT,address TEXT,tenant_id INTEGER,is_active INTEGER NOT NULL DEFAULT 1,subscription_plan TEXT NOT NULL DEFAULT 'YEARLY',subscription_start TEXT NOT NULL,subscription_expiry TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(tenant_id) REFERENCES superAdminTenants(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,admin_id INTEGER NOT NULL,username TEXT NOT NULL UNIQUE,password_hash TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('manager','employee')),name TEXT,phone TEXT,is_active INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(admin_id) REFERENCES admins(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS medicals(id INTEGER PRIMARY KEY AUTOINCREMENT,admin_id INTEGER NOT NULL,name TEXT NOT NULL,area TEXT,phone TEXT,is_active INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(admin_id) REFERENCES admins(id) ON DELETE CASCADE,UNIQUE(admin_id,name,area));
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY AUTOINCREMENT,admin_id INTEGER NOT NULL,product_id TEXT,code TEXT,name TEXT NOT NULL,unit TEXT,mrp REAL,formula TEXT,company TEXT,image TEXT,is_active INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(admin_id) REFERENCES admins(id) ON DELETE CASCADE,UNIQUE(admin_id,product_id));
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT,admin_id INTEGER NOT NULL,medical_id INTEGER,created_by INTEGER,status TEXT NOT NULL DEFAULT 'pending',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(admin_id) REFERENCES admins(id) ON DELETE CASCADE,FOREIGN KEY(medical_id) REFERENCES medicals(id) ON DELETE SET NULL,FOREIGN KEY(created_by) REFERENCES users(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS order_items(id INTEGER PRIMARY KEY AUTOINCREMENT,order_id INTEGER NOT NULL,product_id INTEGER NOT NULL,quantity INTEGER NOT NULL CHECK(quantity>0),price REAL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE,FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE RESTRICT);
CREATE TABLE IF NOT EXISTS calling_logs(id INTEGER PRIMARY KEY AUTOINCREMENT,admin_id INTEGER NOT NULL,medical_id INTEGER NOT NULL,employee_id INTEGER NOT NULL,called_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,is_call INTEGER NOT NULL DEFAULT 1 CHECK(is_call IN(0,1)),is_pick INTEGER,is_not_pick INTEGER,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(admin_id) REFERENCES admins(id) ON DELETE CASCADE,FOREIGN KEY(medical_id) REFERENCES medicals(id) ON DELETE CASCADE,FOREIGN KEY(employee_id) REFERENCES users(id) ON DELETE CASCADE,CHECK((is_pick IS NULL AND is_not_pick IS NULL) OR ((is_pick IN(0,1)) AND (is_not_pick IN(0,1)) AND (is_pick+is_not_pick=1))));
CREATE TABLE IF NOT EXISTS audit_logs(id INTEGER PRIMARY KEY AUTOINCREMENT,admin_id INTEGER,user_id INTEGER,actor_type TEXT NOT NULL,action TEXT NOT NULL,entity_type TEXT,entity_id TEXT,details TEXT,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(admin_id) REFERENCES admins(id) ON DELETE SET NULL,FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE SET NULL);
CREATE INDEX IF NOT EXISTS idx_superAdminTenants_slug ON superAdminTenants(slug);
CREATE INDEX IF NOT EXISTS idx_superAdminApplications_status ON superAdminApplications(application_status);
CREATE INDEX IF NOT EXISTS idx_superAdminPayments_status ON superAdminPayments(payment_status);
CREATE INDEX IF NOT EXISTS idx_users_admin_id ON users(admin_id);
CREATE INDEX IF NOT EXISTS idx_medicals_admin_id ON medicals(admin_id);
CREATE INDEX IF NOT EXISTS idx_products_admin_id ON products(admin_id);
CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);
CREATE INDEX IF NOT EXISTS idx_products_code ON products(code);
CREATE INDEX IF NOT EXISTS idx_orders_admin_id ON orders(admin_id);
CREATE INDEX IF NOT EXISTS idx_orders_created_by ON orders(created_by);
CREATE INDEX IF NOT EXISTS idx_calling_logs_admin_id ON calling_logs(admin_id);
CREATE INDEX IF NOT EXISTS idx_calling_logs_employee_id ON calling_logs(employee_id);
CREATE INDEX IF NOT EXISTS idx_calling_logs_medical_id ON calling_logs(medical_id);
CREATE INDEX IF NOT EXISTS idx_calling_logs_called_at ON calling_logs(called_at);
CREATE INDEX IF NOT EXISTS idx_audit_admin_id ON audit_logs(admin_id);
CREATE INDEX IF NOT EXISTS idx_audit_created_at ON audit_logs(created_at);
"""

MYSQL_SCHEMA = """
CREATE TABLE IF NOT EXISTS super_admins(id BIGINT PRIMARY KEY AUTO_INCREMENT,username VARCHAR(255) NOT NULL UNIQUE,password_hash TEXT NOT NULL,name VARCHAR(255) NOT NULL,is_active TINYINT NOT NULL DEFAULT 1,created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS superAdminTenants(id BIGINT PRIMARY KEY AUTO_INCREMENT,slug VARCHAR(255) NOT NULL UNIQUE,business_name VARCHAR(255) NOT NULL,subtitle VARCHAR(255),address VARCHAR(500),phone VARCHAR(100),email VARCHAR(255),dl_20b VARCHAR(255),dl_21b VARCHAR(255),fssai VARCHAR(255),gstin VARCHAR(255),logo TEXT,barcode TEXT,upi TEXT,is_active TINYINT NOT NULL DEFAULT 0,created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS superAdminApplications(id BIGINT PRIMARY KEY AUTO_INCREMENT,tenant_id BIGINT,admin_username VARCHAR(255) NOT NULL,admin_name VARCHAR(255),application_status VARCHAR(50) NOT NULL DEFAULT 'pending_payment',created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(tenant_id) REFERENCES superAdminTenants(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS superAdminPayments(id BIGINT PRIMARY KEY AUTO_INCREMENT,application_id BIGINT NOT NULL,tenant_id BIGINT,amount DECIMAL(12,2) NOT NULL DEFAULT 0,payment_status VARCHAR(50) NOT NULL DEFAULT 'pending',transaction_id VARCHAR(255),payment_method VARCHAR(100),paid_at DATETIME,created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(application_id) REFERENCES superAdminApplications(id) ON DELETE CASCADE,FOREIGN KEY(tenant_id) REFERENCES superAdminTenants(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS superAdminActivityLogs(id BIGINT PRIMARY KEY AUTO_INCREMENT,action VARCHAR(255) NOT NULL,tenant_id BIGINT,application_id BIGINT,details TEXT,created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(tenant_id) REFERENCES superAdminTenants(id) ON DELETE SET NULL,FOREIGN KEY(application_id) REFERENCES superAdminApplications(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS admins(id BIGINT PRIMARY KEY AUTO_INCREMENT,username VARCHAR(255) NOT NULL UNIQUE,password_hash TEXT NOT NULL,name VARCHAR(255),business_name VARCHAR(255) NOT NULL,phone VARCHAR(100),email VARCHAR(255),address VARCHAR(500),tenant_id BIGINT,is_active TINYINT NOT NULL DEFAULT 1,subscription_plan VARCHAR(50) NOT NULL DEFAULT 'YEARLY',subscription_start DATE NOT NULL,subscription_expiry DATE NOT NULL,created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(tenant_id) REFERENCES superAdminTenants(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS users(id BIGINT PRIMARY KEY AUTO_INCREMENT,admin_id BIGINT NOT NULL,username VARCHAR(255) NOT NULL UNIQUE,password_hash TEXT NOT NULL,role VARCHAR(20) NOT NULL,name VARCHAR(255),phone VARCHAR(100),is_active TINYINT NOT NULL DEFAULT 1,created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(admin_id) REFERENCES admins(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS medicals(id BIGINT PRIMARY KEY AUTO_INCREMENT,admin_id BIGINT NOT NULL,name VARCHAR(255) NOT NULL,area VARCHAR(255),phone VARCHAR(100),is_active TINYINT NOT NULL DEFAULT 1,created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(admin_id) REFERENCES admins(id) ON DELETE CASCADE,UNIQUE(admin_id,name,area));
CREATE TABLE IF NOT EXISTS products(id BIGINT PRIMARY KEY AUTO_INCREMENT,admin_id BIGINT NOT NULL,product_id VARCHAR(255),code VARCHAR(255),name VARCHAR(255) NOT NULL,unit VARCHAR(100),mrp DECIMAL(12,2),formula VARCHAR(500),company VARCHAR(255),image TEXT,is_active TINYINT NOT NULL DEFAULT 1,created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(admin_id) REFERENCES admins(id) ON DELETE CASCADE,UNIQUE(admin_id,product_id));
CREATE TABLE IF NOT EXISTS orders(id BIGINT PRIMARY KEY AUTO_INCREMENT,admin_id BIGINT NOT NULL,medical_id BIGINT,created_by BIGINT,status VARCHAR(50) NOT NULL DEFAULT 'pending',created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(admin_id) REFERENCES admins(id) ON DELETE CASCADE,FOREIGN KEY(medical_id) REFERENCES medicals(id) ON DELETE SET NULL,FOREIGN KEY(created_by) REFERENCES users(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS order_items(id BIGINT PRIMARY KEY AUTO_INCREMENT,order_id BIGINT NOT NULL,product_id BIGINT NOT NULL,quantity INT NOT NULL CHECK(quantity > 0),price DECIMAL(12,2),created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE,FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE RESTRICT);
CREATE TABLE IF NOT EXISTS calling_logs(id BIGINT PRIMARY KEY AUTO_INCREMENT,admin_id BIGINT NOT NULL,medical_id BIGINT NOT NULL,employee_id BIGINT NOT NULL,called_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,is_call TINYINT NOT NULL DEFAULT 1,is_pick TINYINT,is_not_pick TINYINT,created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(admin_id) REFERENCES admins(id) ON DELETE CASCADE,FOREIGN KEY(medical_id) REFERENCES medicals(id) ON DELETE CASCADE,FOREIGN KEY(employee_id) REFERENCES users(id) ON DELETE CASCADE,CHECK((is_pick IS NULL AND is_not_pick IS NULL) OR ((is_pick IN(0,1)) AND (is_not_pick IN(0,1)) AND (is_pick+is_not_pick=1))));
CREATE TABLE IF NOT EXISTS audit_logs(id BIGINT PRIMARY KEY AUTO_INCREMENT,admin_id BIGINT,user_id BIGINT,actor_type VARCHAR(50) NOT NULL,action VARCHAR(255) NOT NULL,entity_type VARCHAR(100),entity_id VARCHAR(255),details TEXT,created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(admin_id) REFERENCES admins(id) ON DELETE SET NULL,FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE SET NULL);
"""
MYSQL_INDEXES = [
("idx_superAdminTenants_slug","superAdminTenants","slug"),("idx_superAdminApplications_status","superAdminApplications","application_status"),("idx_superAdminPayments_status","superAdminPayments","payment_status"),("idx_users_admin_id","users","admin_id"),("idx_medicals_admin_id","medicals","admin_id"),("idx_products_admin_id","products","admin_id"),("idx_products_name","products","name"),("idx_products_code","products","code"),("idx_orders_admin_id","orders","admin_id"),("idx_orders_created_by","orders","created_by"),("idx_calling_logs_admin_id","calling_logs","admin_id"),("idx_calling_logs_employee_id","calling_logs","employee_id"),("idx_calling_logs_medical_id","calling_logs","medical_id"),("idx_calling_logs_called_at","calling_logs","called_at"),("idx_audit_admin_id","audit_logs","admin_id"),("idx_audit_created_at","audit_logs","created_at")
]

def _ensure_mysql_indexes(connection):
    if DB_ENGINE != "mysql":
        return
    for index_name, table_name, column_name in MYSQL_INDEXES:
        try:
            connection.execute(f"CREATE INDEX {index_name} ON {table_name}({column_name})")
        except Exception as exc:
            if "Duplicate key name" not in str(exc) and "already exists" not in str(exc):
                raise

def _table_exists(connection, table_name):
    if DB_ENGINE == "mysql":
        return connection.execute(
            "SELECT 1 FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name=?",
            (table_name,),
        ).fetchone() is not None
    return connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table_name,)
    ).fetchone() is not None


def _table_columns(connection, table_name):
    if DB_ENGINE == "mysql":
        rows = connection.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name=?",
            (table_name,),
        ).fetchall()
        return {row["column_name"] for row in rows}
    return {row[1] for row in connection.execute(f"PRAGMA table_info({table_name})").fetchall()}


def _migrate_legacy_users_sqlite(connection):
    if not _table_exists(connection, "users"):
        return
    columns = _table_columns(connection, "users")
    sql = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", ("users",)
    ).fetchone()[0] or ""
    if "admin_id" in columns and "('manager','employee')" in sql.replace(" ", ""):
        return
    legacy_rows = connection.execute(
        "SELECT id,username,password_hash,role,is_active,created_at,updated_at FROM users"
    ).fetchall()
    connection.execute("PRAGMA foreign_keys=OFF")
    connection.execute("ALTER TABLE users RENAME TO users_legacy")
    connection.execute(
        """CREATE TABLE users(id INTEGER PRIMARY KEY AUTOINCREMENT,admin_id INTEGER NOT NULL,username TEXT NOT NULL UNIQUE,password_hash TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('manager','employee')),name TEXT,phone TEXT,is_active INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(admin_id) REFERENCES admins(id) ON DELETE CASCADE)"""
    )
    for row in legacy_rows:
        if str(row["role"]).lower() == "admin":
            continue
        role = "manager" if str(row["username"]).lower() == "hindpharma" else "employee"
        connection.execute(
            "INSERT OR IGNORE INTO users(id,admin_id,username,password_hash,role,name,is_active,created_at,updated_at) VALUES(?,1,?,?,?,?,?,?,?)",
            (row["id"], row["username"], hash_password(f"{row['username']}@123"), role, row["username"], row["is_active"], row["created_at"], row["updated_at"]),
        )
    connection.execute("DROP TABLE users_legacy")
    connection.execute("PRAGMA foreign_keys=ON")


def _create_schema(connection):
    connection.executescript(MYSQL_SCHEMA if DB_ENGINE == "mysql" else SQLITE_SCHEMA)


def _seed_accounts(connection):
    today = date.today()
    expiry = _next_year(today).isoformat()
    insert_ignore = "INSERT IGNORE" if DB_ENGINE == "mysql" else "INSERT OR IGNORE"
    if not connection.execute("SELECT 1 FROM admins WHERE username='Ayaz'").fetchone():
        connection.execute(
            "INSERT INTO admins(username,password_hash,name,business_name,subscription_plan,subscription_start,subscription_expiry) VALUES(?,?,?,?,?,?,?)",
            ("Ayaz", hash_password("Ayaz@123"), "Ayaz", "Hind Pharma", "YEARLY", today.isoformat(), expiry),
        )
    if not connection.execute("SELECT 1 FROM admins WHERE username='riyaz'").fetchone():
        connection.execute(
            "INSERT INTO admins(username,password_hash,name,business_name,subscription_plan,subscription_start,subscription_expiry) VALUES(?,?,?,?,?,?,?)",
            ("riyaz", hash_password("riyaz@123"), "Riyaz", "India Medical Agency", "YEARLY", today.isoformat(), expiry),
        )
    if not connection.execute("SELECT 1 FROM super_admins WHERE username='Muhammed'").fetchone():
        connection.execute(
            "INSERT INTO super_admins(username,password_hash,name) VALUES(?,?,?)",
            ("Muhammed", hash_password("Muhammed@123"), "Muhammed"),
        )


def _seed_tenants(connection):
    insert_ignore = "INSERT IGNORE" if DB_ENGINE == "mysql" else "INSERT OR IGNORE"
    tenants = [
        (1, "hind-pharma", "Hind Pharma", "Surgical and Generic Medicine Distributor", "Shop No. 2, Tipu Sultan Road, Quadri Colony, Nanded-431604.", "9028773301", "hindpharma07@gmail.com", "MH-NAN-20B-455829", "MH-NAN-21B-455830", "", "27BFSPA3240L1ZB", "../Assets/Images/hind-pharma-default.svg", "", "HINDPHARMA2022@SBI"),
        (2, "india-medical-agency", "India Medical Agency", "Pharmaceutical Distributor", "", "", "", "", "", "", "", "../Assets/Images/india-medical-agency-default.svg", "", ""),
    ]
    for row in tenants:
        connection.execute(
            f"{insert_ignore} INTO superAdminTenants(id,slug,business_name,subtitle,address,phone,email,dl_20b,dl_21b,fssai,gstin,logo,barcode,upi,is_active) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,1)",
            row,
        )
    connection.execute("UPDATE admins SET tenant_id=(SELECT id FROM superAdminTenants WHERE slug='hind-pharma') WHERE username='Ayaz' AND tenant_id IS NULL")
    connection.execute("UPDATE admins SET tenant_id=(SELECT id FROM superAdminTenants WHERE slug='india-medical-agency') WHERE username='riyaz' AND tenant_id IS NULL")
    for username, admin_name, slug in [("Ayaz","Ayaz","hind-pharma"),("riyaz","Riyaz","india-medical-agency")]:
        tenant = connection.execute("SELECT id FROM superAdminTenants WHERE slug=?", (slug,)).fetchone()
        if tenant and not connection.execute("SELECT 1 FROM superAdminApplications WHERE tenant_id=?", (tenant["id"],)).fetchone():
            app_id = connection.execute(
                "INSERT INTO superAdminApplications(tenant_id,admin_username,admin_name,application_status) VALUES(?,?,?,'active')",
                (tenant["id"], username, admin_name),
            ).lastrowid
            connection.execute(
                "INSERT INTO superAdminPayments(application_id,tenant_id,amount,payment_status,transaction_id,payment_method,paid_at) VALUES(?,?,0,'paid',?,'seed',CURRENT_TIMESTAMP)",
                (app_id, tenant["id"], "SEED-"+username),
            )


def _seed_hind_pharma_users(connection):
    admin = connection.execute("SELECT id FROM admins WHERE username='Ayaz'").fetchone()
    if not admin:
        return
    for username, name in [("aman", "Aman"), ("rafe", "Rafe"), ("furkhan", "Furkhan")]:
        connection.execute(
            f"{'INSERT IGNORE' if DB_ENGINE == 'mysql' else 'INSERT OR IGNORE'} INTO users(admin_id,username,password_hash,role,name) VALUES(?,?,?,?,?)",
            (admin["id"], username, hash_password(f"{username}@123"), "employee", name),
        )


def _migrate_existing_data_sqlite(connection):
    if _table_exists(connection, "admins") and "tenant_id" not in _table_columns(connection, "admins"):
        connection.execute("ALTER TABLE admins ADD COLUMN tenant_id INTEGER")
    if _table_exists(connection, "medicals") and "phone" not in _table_columns(connection, "medicals"):
        connection.execute("ALTER TABLE medicals ADD COLUMN phone TEXT")
    for table in ("medicals", "products", "orders"):
        if _table_exists(connection, table) and "admin_id" not in _table_columns(connection, table):
            connection.execute(f"ALTER TABLE {table} ADD COLUMN admin_id INTEGER")
    connection.execute("UPDATE medicals SET admin_id=1 WHERE admin_id IS NULL")
    connection.execute("UPDATE products SET admin_id=1 WHERE admin_id IS NULL")
    connection.execute("UPDATE orders SET admin_id=1 WHERE admin_id IS NULL")
    connection.execute("UPDATE users SET admin_id=1 WHERE admin_id IS NULL")
    connection.execute(
        "UPDATE users SET role='manager',name=COALESCE(name,username),password_hash=? WHERE lower(username)='hindpharma'",
        (hash_password("HindPharma@123"),),
    )


def _bootstrap_production_super_admin(connection):
    """Create the first HTG Super Admin from one-time cPanel environment values."""
    existing = connection.execute("SELECT 1 FROM super_admins LIMIT 1").fetchone()
    if existing:
        return
    username = os.getenv("PHARMAFLOW_BOOTSTRAP_SUPER_ADMIN_USERNAME", "").strip()
    password = os.getenv("PHARMAFLOW_BOOTSTRAP_SUPER_ADMIN_PASSWORD", "")
    name = os.getenv("PHARMAFLOW_BOOTSTRAP_SUPER_ADMIN_NAME", "").strip() or username
    if not username or len(password) < 16:
        raise RuntimeError(
            "First production startup requires PHARMAFLOW_BOOTSTRAP_SUPER_ADMIN_USERNAME "
            "and a PHARMAFLOW_BOOTSTRAP_SUPER_ADMIN_PASSWORD of at least 16 characters."
        )
    connection.execute(
        "INSERT INTO super_admins(username,password_hash,name) VALUES(?,?,?)",
        (username, hash_password(password), name),
    )


def initialize_database():
    environment = (os.getenv("PHARMAFLOW_ENV") or os.getenv("HIND_PHARMA_ENV") or "development").strip().lower()
    if environment == "production" and DB_ENGINE != "mysql":
        raise RuntimeError("Production requires MySQL. Configure DATABASE_URL with the MySQL connection string.")
    with get_connection() as connection:
        _create_schema(connection)
        if DB_ENGINE == "sqlite":
            _migrate_legacy_users_sqlite(connection)
            _create_schema(connection)
            _migrate_existing_data_sqlite(connection)
        seed_setting = os.getenv("PHARMAFLOW_SEED_DEMO_DATA", os.getenv("HIND_PHARMA_SEED_DEMO_DATA", "false"))
        seed_demo_data = seed_setting.strip().lower() in {"1", "true", "yes", "on"}
        environment = (os.getenv("PHARMAFLOW_ENV") or os.getenv("HIND_PHARMA_ENV") or "development").strip().lower()
        if environment == "production" and seed_demo_data:
            raise RuntimeError("Demo account seeding is disabled in production. Set PHARMAFLOW_SEED_DEMO_DATA=false.")
        if seed_demo_data:
            _seed_accounts(connection)
            _seed_tenants(connection)
            _seed_hind_pharma_users(connection)
        if environment == "production":
            _bootstrap_production_super_admin(connection)
        _ensure_mysql_indexes(connection)


if __name__ == "__main__":
    initialize_database()
    print(f"Database ready: engine={DB_ENGINE}")
