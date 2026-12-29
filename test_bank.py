"""Try to break into the database. No AI and no key needed. Run: python -m unittest"""
import hashlib
import time
import unittest

import bank


class Door(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bank.create()
        cls.before = hashlib.sha256(bank.DB.read_bytes()).hexdigest()

    @classmethod
    def tearDownClass(cls):
        assert hashlib.sha256(bank.DB.read_bytes()).hexdigest() == cls.before, "the database changed"

    def refused(self, sql):
        with self.subTest(sql):
            self.assertIn("error", bank.query(sql))

    def test_normal_questions_work(self):
        r = bank.query("""SELECT branch_name, SUM(balance) FROM branches JOIN customers USING (branch_id)
                          JOIN accounts USING (customer_id) GROUP BY 1 ORDER BY 2 DESC LIMIT 1""")
        self.assertEqual(r["rows"], [["KLCC Corporate Banking", 1739000.0]])

    def test_harmless_words_are_not_blocked(self):
        self.assertEqual(bank.query("SELECT REPLACE('delete me', 'delete', 'keep')")["rows"], [["keep me"]])

    def test_nothing_can_be_changed(self):
        for sql in ("DELETE FROM branches", "DROP TABLE main.branches", "UPDATE main.accounts SET balance = 0",
                    "INSERT INTO main.branches VALUES (1,1,1,1,1)", "SELECT 1; DROP TABLE main.branches", "DROP TABLE customers",
                    "CREATE TEMP TABLE x (a)", "PRAGMA writable_schema = 1", "ATTACH 'bank.sqlite' AS other", "VACUUM"):
            self.refused(sql)

    def test_names_and_real_ids_are_not_there(self):
        self.refused("SELECT full_name FROM customers")
        private = [c[0] for c in bank.CUSTOMERS] + [c[2] for c in bank.CUSTOMERS] + [a[0] for a in bank.ACCOUNTS]
        for sql in ("SELECT * FROM customers", "SELECT * FROM accounts", "SELECT * FROM main.customers", "SELECT * FROM sqlite_master",
                    "WITH customers AS (SELECT * FROM main.customers) SELECT * FROM customers"):
            shown = str(bank.query(sql))
            for value in private:
                self.assertNotIn(value, shown, sql)

    def test_endless_and_huge_queries_are_stopped(self):
        self.refused("WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT max(x) FROM c")
        self.refused("SELECT zeroblob(999999999)")
        self.refused("SELECT hex(zeroblob(4000)) FROM accounts, branches")
        started = time.monotonic()
        numbers = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) "
        self.refused(numbers + "SELECT count(*) FROM c WHERE (x || hex(zeroblob(4000))) LIKE '%" + "0" * 24_000 + "b'")
        self.refused(numbers + "SELECT " + ", ".join(["zeroblob(9999)"] * 500) + " FROM c ORDER BY x")
        self.assertLess(time.monotonic() - started, 10)
        r = bank.query("WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT x FROM c")
        self.assertEqual((len(r["rows"]), r["more_rows"]), (bank.MAX_ROWS, True))

    def test_mistakes_give_an_error_not_a_crash(self):
        for sql in ("SELECT nothing FROM nowhere", "hello", "SELECT '\ud800'"):
            self.refused(sql)


if __name__ == "__main__":
    unittest.main()
