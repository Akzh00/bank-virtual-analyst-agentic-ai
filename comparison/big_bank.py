"""A bigger made-up bank: 8 branches, 12 months of 2025. Both versions of the AI get the same two functions."""
import random

NAMES = [("Petaling Jaya", "Selangor"), ("Kepong", "Kuala Lumpur"), ("Shah Alam", "Selangor"),
         ("Georgetown", "Penang"), ("Johor Bahru", "Johor"), ("Ipoh", "Perak"),
         ("Kuching", "Sarawak"), ("Melaka", "Melaka")]
BRANCHES = [{"branch_id": f"B{i}", "name": name, "state": state} for i, (name, state) in enumerate(NAMES, 1)]


def _make():
    rng = random.Random(2025)  # the same numbers every time
    months = {}
    for branch in BRANCHES:
        size, balance = rng.randint(400, 1200), rng.randint(20_000, 60_000) * 1000
        for month in range(1, 13):
            deposits = size * rng.randint(4000, 9000)
            withdrawals = size * rng.randint(3500, 8500)
            balance += deposits - withdrawals
            months[branch["branch_id"], month] = {
                "branch_id": branch["branch_id"], "month": month, "deposits": deposits, "withdrawals": withdrawals,
                "closing_balance": balance, "new_accounts": rng.randint(20, 140),
                "closed_accounts": rng.randint(5, 60), "complaints": rng.randint(0, 25)}
    return months


MONTHS = _make()


def list_branches():
    return BRANCHES


def get_branch_month(branch_id, month):
    found = MONTHS.get((branch_id, month))
    return found or {"error": "No such branch or month. Use a branch_id from list_branches and a month from 1 to 12."}
