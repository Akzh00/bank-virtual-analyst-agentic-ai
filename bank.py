"""The sample bank database, and the only way the AI can reach it.

The AI never touches the real database. Each question gets a fresh copy, in memory, that was
made without names and with stand-ins such as "cust_4f1a9c..." for the real ID numbers. There is
nothing private in that copy to leak, and nothing the AI does to it can reach the original.
"""
import hashlib
import hmac
import secrets
import sqlite3
import time
from pathlib import Path

DB = Path(__file__).with_name("bank.sqlite")
MAX_ROWS = 50
MAX_SECONDS = 2
MAX_RESULT = 20_000  # characters sent back to the AI
SECRET = secrets.token_bytes(16)  # new every time the app starts, so stand-ins can't be traced back

TABLES = """
CREATE TABLE branches (branch_id TEXT PRIMARY KEY, branch_name TEXT, city TEXT, state TEXT, region TEXT);
CREATE TABLE customers (customer_id TEXT PRIMARY KEY, branch_id TEXT REFERENCES branches,
                        full_name TEXT, customer_segment TEXT, join_date TEXT);
CREATE TABLE accounts (account_id TEXT PRIMARY KEY, customer_id TEXT REFERENCES customers,
                       account_type TEXT, balance REAL, currency TEXT);
"""
# Everything below is made up.
BRANCHES = [("BR_001", "Petaling Jaya Main", "Petaling Jaya", "Selangor", "Central"),
            ("BR_002", "Kepong Metro Prima", "Kuala Lumpur", "W.P. Kuala Lumpur", "Central"),
            ("BR_003", "KLCC Corporate Banking", "Kuala Lumpur", "W.P. Kuala Lumpur", "Central"),
            ("BR_004", "Georgetown Heritage", "George Town", "Penang", "Northern"),
            ("BR_005", "Johor Bahru City Square", "Johor Bahru", "Johor", "Southern")]
CUSTOMERS = [("CUST_901", "BR_001", "Sample Customer A", "Premier Banking", "2023-01-15"),
             ("CUST_902", "BR_001", "Sample Customer B", "Mass Affluent", "2023-03-22"),
             ("CUST_903", "BR_001", "Sample Customer C", "Mass Retail", "2024-06-10"),
             ("CUST_904", "BR_001", "Sample Customer D", "Premier Banking", "2024-08-01"),
             ("CUST_905", "BR_002", "Sample Customer E", "Mass Retail", "2022-11-05"),
             ("CUST_906", "BR_002", "Sample Customer F", "Mass Affluent", "2023-09-19"),
             ("CUST_907", "BR_002", "Sample Customer G", "Premier Banking", "2024-02-14"),
             ("CUST_908", "BR_003", "Sample Customer H", "Private Wealth", "2021-05-18"),
             ("CUST_909", "BR_003", "Sample Customer I", "Corporate Banking", "2022-04-30"),
             ("CUST_910", "BR_004", "Sample Customer J", "Mass Affluent", "2023-07-09")]
ACCOUNTS = [("ACC_1001", "CUST_901", "Savings", 45200.50), ("ACC_1002", "CUST_902", "Current", 12340.00),
            ("ACC_1003", "CUST_903", "Savings", 6800.75), ("ACC_1004", "CUST_904", "Fixed Deposit", 150000.00),
            ("ACC_1005", "CUST_905", "Savings", 3200.00), ("ACC_1006", "CUST_906", "Current", 28900.20),
            ("ACC_1007", "CUST_907", "Fixed Deposit", 300000.00), ("ACC_1008", "CUST_908", "Investment", 1250000.00),
            ("ACC_1009", "CUST_909", "Corporate Current", 489000.00), ("ACC_1010", "CUST_910", "Savings", 9800.00)]

# Everything the AI is allowed to see. Columns that are not listed here never reach it.
SAFE = {"branches": ("branch_id", "branch_name", "city", "state", "region"),
        "customers": ("customer_id", "branch_id", "customer_segment", "join_date"),
        "accounts": ("account_id", "customer_id", "account_type", "balance", "currency")}
STAND_INS = {"customer_id": "cust", "account_id": "acc"}
SCHEMA = "\n".join(f"{table}({', '.join(columns)})" for table, columns in SAFE.items())


def create(path=DB):
    """Write the sample database, replacing any older copy."""
    Path(path).unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.executescript(TABLES)
    con.executemany("INSERT INTO branches VALUES (?,?,?,?,?)", BRANCHES)
    con.executemany("INSERT INTO customers VALUES (?,?,?,?,?)", CUSTOMERS)
    con.executemany("INSERT INTO accounts VALUES (?,?,?,?,'MYR')", ACCOUNTS)
    con.commit()
    con.close()


def stand_in(kind, real):
    """The same ID always gets the same stand-in, so tables still join."""
    return f"{kind}_{hmac.new(SECRET, real.encode(), hashlib.sha256).hexdigest()[:16]}"


def reading_only(action, *_):
    """SQLite asks this before every step of a query. Anything that isn't plain reading is refused."""
    ok = (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE)
    return sqlite3.SQLITE_OK if action in ok else sqlite3.SQLITE_DENY


def safe_copy(path=DB):
    # Copies every row for each question. Fine for a sample; for a big database, build the copy once a day.
    real = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    copy = sqlite3.connect(":memory:")
    try:
        for table, columns in SAFE.items():
            rows = [[stand_in(STAND_INS[c], v) if c in STAND_INS else v for c, v in zip(columns, row)]
                    for row in real.execute(f"SELECT {', '.join(columns)} FROM {table}")]
            copy.execute(f"CREATE TABLE {table} ({', '.join(columns)})")
            copy.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' * len(columns))})", rows)
        copy.commit()
    finally:
        real.close()
    # SQLite can't be stopped in the middle of one step, so keep every step small.
    copy.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 10_000)
    copy.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 50)
    copy.setlimit(sqlite3.SQLITE_LIMIT_LIKE_PATTERN_LENGTH, 100)
    copy.set_authorizer(reading_only)
    return copy


def query(sql: str) -> dict:
    """Run one read-only SQL query on the bank database and return its columns and rows."""
    con = safe_copy()
    stop = time.monotonic() + MAX_SECONDS
    con.set_progress_handler(lambda: time.monotonic() > stop, 10_000)
    try:
        cursor = con.execute(sql)
        rows = cursor.fetchmany(MAX_ROWS + 1)
        result = {"columns": [c[0] for c in cursor.description or []],
                  "rows": [[str(v) if isinstance(v, bytes) else v for v in r] for r in rows[:MAX_ROWS]],
                  "more_rows": len(rows) > MAX_ROWS}
        return result if len(str(result)) <= MAX_RESULT else {"error": "That is too much data. Ask for less."}
    except (sqlite3.Error, UnicodeError) as e:
        return {"error": str(e)}
    finally:
        con.close()
