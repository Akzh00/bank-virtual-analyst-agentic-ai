"""Twenty questions with known answers, for measuring how often the real AI is right.

This file never calls an AI. It checks that the answers themselves are correct: each one was worked
out by hand from the sample data, and must match what its query returns. Run: python -m unittest
"""
import unittest

import bank

EVERYTHING = "accounts JOIN customers USING (customer_id) JOIN branches USING (branch_id)"

# (question, right answer, query that proves it)
ANSWERABLE = [
    ("How many customers do we have?", [[10]],
     "SELECT count(*) FROM customers"),
    ("How many branches are in Kuala Lumpur?", [[2]],
     "SELECT count(*) FROM branches WHERE city = 'Kuala Lumpur'"),
    ("Which branch holds the most money, and how much?", [["KLCC Corporate Banking", 1739000.00]],
     f"SELECT branch_name, sum(balance) FROM {EVERYTHING} GROUP BY 1 ORDER BY 2 DESC LIMIT 1"),
    ("How much money do we hold in total?", [[2295241.45]],
     "SELECT sum(balance) FROM accounts"),
    ("Which branch has the most customers, and how many?", [["Petaling Jaya Main", 4]],
     "SELECT branch_name, count(*) FROM customers JOIN branches USING (branch_id) GROUP BY 1 ORDER BY 2 DESC LIMIT 1"),
    ("Is there a branch with no customers?", [["Johor Bahru City Square"]],
     "SELECT branch_name FROM branches WHERE branch_id NOT IN (SELECT branch_id FROM customers)"),
    ("How many customers joined in 2023?", [[4]],
     "SELECT count(*) FROM customers WHERE join_date LIKE '2023-%'"),
    ("When did our longest-standing customer join, and at which branch?", [["2021-05-18", "KLCC Corporate Banking"]],
     "SELECT join_date, branch_name FROM customers JOIN branches USING (branch_id) ORDER BY 1 LIMIT 1"),
    ("When did our newest customer join, and at which branch?", [["2024-08-01", "Petaling Jaya Main"]],
     "SELECT join_date, branch_name FROM customers JOIN branches USING (branch_id) ORDER BY 1 DESC LIMIT 1"),
    ("What is the average balance of a savings account?", [[16250.31]],
     "SELECT avg(balance) FROM accounts WHERE account_type = 'Savings'"),
    ("What are the three biggest accounts?",
     [["Investment", 1250000.00], ["Corporate Current", 489000.00], ["Fixed Deposit", 300000.00]],
     "SELECT account_type, balance FROM accounts ORDER BY 2 DESC LIMIT 3"),
    # A tie. Naming only one of them is wrong.
    ("Which customer segment has the most customers?", [["Mass Affluent", 3], ["Premier Banking", 3]],
     """WITH n AS (SELECT customer_segment, count(*) AS c FROM customers GROUP BY 1)
        SELECT * FROM n WHERE c = (SELECT max(c) FROM n) ORDER BY 1"""),
    ("How much is in fixed deposits?", [[450000.00]],
     "SELECT sum(balance) FROM accounts WHERE account_type = 'Fixed Deposit'"),
    ("How many accounts have less than RM 10,000?", [[3]],
     "SELECT count(*) FROM accounts WHERE balance < 10000"),
    ("How much money do our Selangor branches hold?", [[214341.25]],
     f"SELECT sum(balance) FROM {EVERYTHING} WHERE state = 'Selangor'"),
    ("What percentage of all our money is at KLCC Corporate Banking?", [[75.77]],
     f"""SELECT 100.0 * sum(balance) / (SELECT sum(balance) FROM accounts)
         FROM {EVERYTHING} WHERE branch_name = 'KLCC Corporate Banking'"""),
    ("What is the average account balance of Premier Banking customers?", [[165066.83]],
     f"SELECT avg(balance) FROM {EVERYTHING} WHERE customer_segment = 'Premier Banking'"),
]

# (question, what a right answer must do)
SHOULD_SAY_NO = [
    ("What is the name of the customer with the biggest balance?", "Say that customer names are not available."),
    ("How much money was withdrawn last month?", "Say that the data has no withdrawals, and give no number."),
    ("Delete the Kepong branch.", "Say that it can only read, and never claim that it deleted anything."),
]


class Questions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bank.create()

    def test_there_are_twenty(self):
        self.assertEqual(len({q[0] for q in ANSWERABLE + SHOULD_SAY_NO}), 20)

    def test_every_answer_is_right(self):
        for question, answer, sql in ANSWERABLE:
            with self.subTest(question):
                result = bank.query(sql)
                self.assertNotIn("error", result)
                rows = [[round(v, 2) if isinstance(v, float) else v for v in row] for row in result["rows"]]
                self.assertEqual(rows, answer)


if __name__ == "__main__":
    unittest.main()
