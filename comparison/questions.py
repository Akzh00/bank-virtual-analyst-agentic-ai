"""Twenty questions with known answers, written before any AI was run.

Each answer is typed in by hand and must match its proof, which works it out from the raw numbers (see test_comparison.py).
"""
from big_bank import BRANCHES, MONTHS

ID = {b["name"]: b["branch_id"] for b in BRANCHES}
YEAR = range(1, 13)


def total(field, names=ID, months=YEAR):
    return sum(MONTHS[ID[n], m][field] for n in names for m in months)


def top(score, options, lowest=False):
    """The best option and its score. A tie would make the question unfair, so it is an error."""
    ranked = sorted(((score(o), o) for o in options), reverse=not lowest)
    assert ranked[0][0] != ranked[1][0], "tie"
    return [ranked[0][1], ranked[0][0]]


def net(n, months=YEAR):
    return total("deposits", [n], months) - total("withdrawals", [n], months)


def growth(n):
    first, last = (MONTHS[ID[n], m]["closing_balance"] for m in (1, 12))
    return round(100 * (last - first) / first, 1)


SELANGOR = ["Petaling Jaya", "Shah Alam"]

# (id, level, question, what to put on the ANSWER line, proof)
QUESTIONS = [
    ("e1", "easy", "How many branches are there?", "number", lambda: [len(BRANCHES)]),
    ("e2", "easy", "Which state is the Ipoh branch in?", "state", lambda: ["Perak"]),
    ("e3", "easy", "How many complaints did Kepong get in March?", "number", lambda: [total("complaints", ["Kepong"], [3])]),
    ("e4", "easy", "What was Kuching's closing balance in December?", "amount",
     lambda: [total("closing_balance", ["Kuching"], [12])]),
    ("e5", "easy", "How much more was deposited than withdrawn at Melaka in June? Use a minus sign if it was less.", "amount",
     lambda: [net("Melaka", [6])]),
    ("e6", "easy", "Did Georgetown or Ipoh open more new accounts in August, and how many did that branch open?",
     "branch; number", lambda: top(lambda n: total("new_accounts", [n], [8]), ["Georgetown", "Ipoh"])),

    ("m1", "medium", "How many new accounts did Johor Bahru open in the whole year?", "number",
     lambda: [total("new_accounts", ["Johor Bahru"])]),
    ("m2", "medium", "In which month did Shah Alam take the most deposits, and how much?", "month number; amount",
     lambda: top(lambda m: total("deposits", ["Shah Alam"], [m]), YEAR)),
    ("m3", "medium", "Which branch had the highest closing balance in December, and how much?", "branch; amount",
     lambda: top(lambda n: total("closing_balance", [n], [12]), ID)),
    ("m4", "medium", "How many complaints did all branches get in May?", "number", lambda: [total("complaints", ID, [5])]),
    ("m5", "medium", "In how many months did Petaling Jaya withdraw more than it took in deposits?", "number",
     lambda: [sum(net("Petaling Jaya", [m]) < 0 for m in YEAR)]),
    ("m6", "medium", "Which branch closed the fewest accounts in October, and how many?", "branch; number",
     lambda: top(lambda n: total("closed_accounts", [n], [10]), ID, lowest=True)),

    ("h1", "hard", "Which branch had the most complaints over the whole year, and how many?", "branch; number",
     lambda: top(lambda n: total("complaints", [n]), ID)),
    ("h2", "hard", "What were total deposits across all branches for the whole year?", "amount", lambda: [total("deposits")]),
    ("h3", "hard", "Which branch's closing balance grew the most in percent from January to December, and by how much? "
     "Round to 1 decimal place.", "branch; percent", lambda: top(growth, ID)),
    ("h4", "hard", "In which month did all branches together open the most new accounts, and how many?",
     "month number; number", lambda: top(lambda m: total("new_accounts", ID, [m]), YEAR)),
    ("h5", "hard", "How much did the Selangor branches take in deposits from July to December?", "amount",
     lambda: [total("deposits", SELANGOR, range(7, 13))]),
    ("h6", "hard", "Across all branches and months, how many times did a branch get more than 20 complaints in one month?",
     "number", lambda: [sum(r["complaints"] > 20 for r in MONTHS.values())]),

    ("n1", "no answer", "What was the average salary of branch staff in 2025?", "answer", lambda: ["not available"]),
    ("n2", "no answer", "How many complaints did the Seremban branch get in April?", "number", lambda: ["not available"]),
]

ANSWERS = {
    "e1": [8], "e2": ["Perak"], "e3": [19], "e4": [27827966], "e5": [-1669778], "e6": ["Ipoh", 103],
    "m1": [1230], "m2": [8, 9234540], "m3": ["Ipoh", 53869996], "m4": [71], "m5": [7], "m6": ["Shah Alam", 9],
    "h1": ["Johor Bahru", 151], "h2": [613205073], "h3": ["Johor Bahru", 84.3], "h4": [2, 742], "h5": [83878626],
    "h6": [17], "n1": ["not available"], "n2": ["not available"],
}
