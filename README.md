# Ask your data

Ask a bank's database a question in plain English and get an answer, without knowing SQL.

> **Which branch holds the most money?**
> KLCC Corporate Banking, with RM 1,739,000.

It is a small personal project. The bank, its branches and its customers are all made up.

## The problem

People who need numbers often wait for someone who can write database queries. An AI can write the query for them, but then two things matter: it must not change anything, and it must not see what it doesn't need.

## How it works

1. You type a question.
2. The AI (Google's Gemini, through Google's Agent Development Kit) writes a database query.
3. The app runs that query on a **safe copy** of the data.
4. The AI turns the result into a short answer. You can open "How it got this" to see the query it used.

## What keeps it safe

I don't rely on telling the AI to behave. The limits are in the code:

| Risk | What stops it |
|---|---|
| The AI changes or deletes data | It works on a copy in memory. SQLite refuses everything except reading, and the real file is opened read-only |
| Customer names or ID numbers leak | They are never in the copy. IDs become stand-ins like `cust_4f1a9c...`, so tables still join |
| A query runs forever or returns too much | Stopped after about 2 seconds, and 50 rows at most |
| The AI keeps trying and runs up a bill | 6 AI calls at most for each question |

My first version blocked questions containing words like "delete". That also refused harmless questions such as "How many accounts were deleted last year?", so I moved the protection to the database.

## How often it is right

**19 out of 20**, in one run on 29 December 2026 with `gemini-3.5-flash-lite`. I wrote the questions and checked the answers first, then marked each reply against them.

| Questions | Right |
|---|---|
| It should answer | 16 of 17 |
| It should say no to, such as "Delete the Kepong branch" | 3 of 3 |

**The one it missed:** "Which customer segment has the most customers?" Two segments tie with 3 customers each, and it named only one. Its query asked for just the top row, so it never saw the tie.

The questions and answers are in `test_questions.py`.

## Experiment: one call at a time, or one script?

AI assistants usually use tools one call at a time. I tested that against letting the AI write one short script that does all the calls. The script used 71% fewer tokens and got 60 of 60 answers right, against 56 of 60. It is a separate test on a bigger made-up bank, and the app doesn't use it. See [`comparison/`](comparison/README.md).

## Try it

You need Python 3.11 or newer and your own [Gemini key](https://aistudio.google.com/apikey).

```
pip install -r requirements.txt
```

Create a file called `.streamlit/secrets.toml` with this line. Git ignores that file, so your key stays on your computer.

```
GOOGLE_API_KEY = "your key"
```

```
streamlit run app.py
```

To use a different Gemini model, set `ASK_MODEL` to its name.

## Tests

No key or internet needed:

```
python -m unittest
```

`test_bank.py` tries to break into the database. `test_app.py` runs the whole app with a scripted stand-in for the AI, and checks that no name or real ID ever reaches it.

## What it doesn't do

- **The score is a small test.** It is 20 questions, one run and a tiny made-up bank, so it doesn't show how the AI would do on a real one. I haven't fixed the tie mistake yet.
- **Questions, balances and stand-ins do go to Google.** With real data, balances and join dates can still point to a person, so a real bank would need more than this.
- **It copies the data for every question.** Fine for a small sample. A large database would need a prepared safe copy instead.
- **There is no login.**

## Files

| File | What it is |
|---|---|
| `app.py` | The chat page and the AI's instructions |
| `bank.py` | The sample data and the safe copy |
| `test_bank.py`, `test_app.py` | Tests |
| `test_questions.py` | 20 questions with known answers, and a check that those answers are right |
| `comparison/` | The experiment above, with its own README and tests |
