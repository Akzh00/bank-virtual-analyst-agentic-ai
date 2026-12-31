# One call at a time, or one script?

An experiment beside [Ask your data](../README.md). The app itself doesn't use any of this.

AI assistants usually use tools one call at a time: ask for something, read the result, ask for the next thing. Cloudflare suggested another way, called [Code Mode](https://blog.cloudflare.com/code-mode/): let the AI write a short script that makes all the calls, and only read what the script prints.

I wanted to see what difference that makes, so I asked the same AI the same questions both ways.

## Results

**One script used 71% fewer tokens and got every answer right.** This is 20 questions, asked 3 times each way, on 31 December 2026 with `gemini-3.5-flash-lite`.

| | One at a time | One script |
|---|---|---|
| Right answers | 56 of 60 | 60 of 60 |
| All tokens | 322,959 | 94,790 |
| AI calls | 177 | 149 |

The harder the question, the bigger the gap. These are the middle values (median) for one question:

| Questions | One at a time | One script |
|---|---|---|
| Easy | 1,448 tokens | 1,169 tokens |
| Medium | 2,748 tokens | 1,031 tokens |
| Hard | 13,973 tokens | 1,060 tokens |
| No answer | 1,471 tokens | 4,452 tokens |

**Where one at a time went wrong:** all 4 mistakes were on two hard questions that need totals from 96 results. Once, the AI added up every branch correctly, showed that Johor Bahru had the most complaints with 151, and then answered Georgetown with 146.

**Where one script did worse:** when the data didn't have the answer, it kept writing more scripts to look for it and used about 3 times the tokens.

Every table and wrong answer is in [`results.md`](results.md), and every reply is in `answers.jsonl`.

## What is compared

| | One at a time | One script |
|---|---|---|
| **Tools the AI gets** | `list_branches`, `get_branch_month` | `run_script`, which can call the same two functions |
| **What it reads** | Every result | Only what its script prints |

Everything else is the same: the model, the instructions, the data, the questions and the limit of 40 AI calls for each question. The AI may ask for many lookups in one go in both.

**The data** is a made-up bank with 8 branches and 12 months, made by `big_bank.py`. It is not the small bank the app uses, so don't compare these scores with the app's 19 out of 20.

**The 20 questions** were written, with their answers, before any AI was run:

| Level | Questions | Lookups needed |
|---|---|---|
| Easy | 6 | 1 to 3 |
| Medium | 6 | 9 to 13 |
| Hard | 6 | 13 to 97 |
| No answer | 2 | The AI should say the data doesn't have it |

Each question is asked 3 times each way, because AI answers vary. A program marks them, and numbers must match exactly.

## Is it safe to run a script an AI wrote?

Not directly. Here it runs in [Monty](https://github.com/pydantic/monty), a small Python made for this. The script can call the two bank functions and nothing else: no files, no internet, 5 seconds and 100 MB at most. The tests try to break out.

## Run it

You need Python 3.11 or newer and your own Gemini key, set up as in the [main README](../README.md#try-it). From this folder:

```
pip install -r requirements.txt
python compare.py --try
python compare.py
```

`--try` asks one easy question each way. The full run asks 120 and uses your Gemini allowance. If it stops, run it again and it carries on. It saves every answer in `answers.jsonl` and the tables in `results.md`.

The tests need no key or internet: `python -m unittest`

## What this doesn't show

- **The tools decide a lot.** `get_branch_month` gives one branch and one month. A tool that adds up a whole year would help the first way a lot, and is often the simpler fix.
- **The app already does something close to this.** It lets the AI write one database query. This experiment is for tools that aren't a database.
- It is one model, 20 questions and made-up data.
- Token counts are what Google reports. Time depends on how busy the service is, so I wouldn't read much into it. The first 16 answers ran before I slowed the calls down to fit the free limit.
