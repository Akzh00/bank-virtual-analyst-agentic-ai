"""Ask the same AI the same questions two ways, and compare. Needs a Gemini key (see README.md).

    python compare.py --try     one easy question each way, to check that it works
    python compare.py           everything: 20 questions, 2 ways, 3 times
    python compare.py --report  only rewrite results.md from the answers already saved
"""
import argparse
import json
import os
import re
import threading
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from statistics import median

from google import genai
from google.genai import errors, types
from pydantic_monty import Monty, MontyError

import big_bank
from questions import ANSWERS, QUESTIONS

HERE = Path(__file__).parent
MODEL = os.environ.get("ASK_MODEL", "gemini-3.5-flash-lite")
MAX_AI_CALLS = 40  # for one question. Both ways get the same limit
MAX_OUTPUT = 20_000  # characters a script may send back to the AI
SCRIPT_LIMITS = {"max_feed_duration_secs": 5, "max_memory": 100_000_000, "max_suspensions": 2000}

INSTRUCTIONS = """You answer questions about a made-up bank. All data is for 2025. Amounts are in ringgit (RM).
Get every fact from the tools. Never guess a number.
End your reply with one line that starts with "ANSWER:" and has only the answer, in the format the question asks for.
If there are two parts, separate them with a semicolon. Write amounts in full, not rounded.
If the data can't answer the question, write "ANSWER: not available"."""

LIST_DOC = 'Lists all branches. Returns a list like [{"branch_id": "B1", "name": "...", "state": "..."}].'
MONTH_DOC = ('Figures for one branch in one month (1 to 12). Returns {"branch_id", "month", "deposits", "withdrawals", '
             '"closing_balance", "new_accounts", "closed_accounts", "complaints"}, all numbers except branch_id.')
FUNCTIONS = {"list_branches": big_bank.list_branches, "get_branch_month": big_bank.get_branch_month}


def tool(name, description, **inputs):
    schema = {"type": "object", "properties": {k: {"type": v} for k, v in inputs.items()}, "required": list(inputs)}
    return types.FunctionDeclaration(name=name, description=description, parameters_json_schema=schema)


TOOLS = {
    "one at a time": [tool("list_branches", LIST_DOC),
                      tool("get_branch_month", MONTH_DOC, branch_id="string", month="integer")],
    "one script": [tool("run_script", "Runs a Python script and returns what it prints. No files or internet. "
                        "The script can call these functions, which are already there:\n"
                        f"list_branches()\n    {LIST_DOC}\nget_branch_month(branch_id, month)\n    {MONTH_DOC}",
                        code="string")],
}


def run_script(code, count):
    """Run the AI's script in a sandbox that can reach nothing except the two bank functions."""
    def counted(function):
        def call(*args, **kwargs):
            count()
            return function(*args, **kwargs)
        return call

    printed = []
    try:
        with Monty() as pool, pool.checkout(limits=SCRIPT_LIMITS) as sandbox:
            sandbox.feed_run(code, external_lookup={n: counted(f) for n, f in FUNCTIONS.items()},
                             print_callback=lambda _, text: printed.append(text))
    except MontyError as e:
        return {"error": str(e)[:1000], "printed": "".join(printed)[:MAX_OUTPUT]}
    return {"printed": "".join(printed)[:MAX_OUTPUT] or "(nothing was printed)"}


def run_tool(way, name, args, count):
    if name not in [t.name for t in TOOLS[way]]:
        return {"error": f"There is no tool called {name}."}
    try:
        if name == "run_script":
            return run_script(args["code"], count)
        count()
        return {"result": FUNCTIONS[name](**args)}
    except (TypeError, KeyError) as e:  # the AI left out an input or made one up
        return {"error": f"Wrong inputs: {e}"}


class Pace:
    """Spreads AI calls out, because a free Gemini key allows only a few each minute."""
    gap = 0.0  # seconds between calls
    next_turn = 0.0
    lock = threading.Lock()

    @classmethod
    def wait(cls):
        with cls.lock:
            now = time.monotonic()
            turn = max(now, cls.next_turn)
            cls.next_turn = turn + cls.gap
        if turn > now:
            time.sleep(turn - now)


def call_ai(client, contents, config):
    """One AI call and the seconds it took. Waiting for a turn or a busy service is not counted."""
    for wait in (5, 15, 30, 60, None):
        Pace.wait()
        start = time.monotonic()
        try:
            reply = client.models.generate_content(model=MODEL, contents=contents, config=config)
            return reply, time.monotonic() - start
        except errors.APIError as e:
            if e.code not in (429, 500, 503, 504) or wait is None:
                raise
            time.sleep(wait)


def ask(client, way, question, answer_format):
    """Ask one question and return what happened."""
    config = types.GenerateContentConfig(system_instruction=INSTRUCTIONS,
                                         tools=[types.Tool(function_declarations=TOOLS[way])])
    contents = [types.Content(role="user", parts=[types.Part(text=f"{question}\nAnswer format: {answer_format}")])]
    out = {"reply": "", "ai_calls": 0, "lookups": 0, "tokens_in": 0, "tokens_out": 0, "seconds": 0.0}

    def count():
        out["lookups"] += 1

    while out["ai_calls"] < MAX_AI_CALLS:
        reply, seconds = call_ai(client, contents, config)
        used = reply.usage_metadata
        out["ai_calls"] += 1
        out["seconds"] += seconds
        out["tokens_in"] += used.prompt_token_count or 0
        out["tokens_out"] += (used.candidates_token_count or 0) + (used.thoughts_token_count or 0)
        content = reply.candidates[0].content if reply.candidates else None
        parts = (content.parts if content else None) or []
        calls = [p.function_call for p in parts if p.function_call]
        if not calls:
            out["reply"] = "".join(p.text for p in parts if p.text and not p.thought)
            break
        contents.append(content)
        start = time.monotonic()
        contents.append(types.Content(role="user", parts=[types.Part(function_response=types.FunctionResponse(
            id=c.id, name=c.name, response=run_tool(way, c.name, c.args or {}, count))) for c in calls]))
        out["seconds"] += time.monotonic() - start
    out["seconds"] = round(out["seconds"], 2)
    return out


def is_right(reply, expected):
    """Compare the last ANSWER line with the known answer. Numbers must match exactly."""
    lines = re.findall(r"ANSWER:(.*)", reply)
    given = [part.strip(" *`.").lower() for part in lines[-1].split(";")] if lines else []
    if len(given) != len(expected):
        return False
    for got, want in zip(given, expected):
        if isinstance(want, str):
            if got.removesuffix(" branch") != want.lower():
                return False
        else:
            number = re.sub(r"rm|[\s,%]", "", got).replace("\u2212", "-")
            if not re.fullmatch(r"-?\d+(\.\d+)?", number) or float(number) != want:
                return False
    return True


def report(rows):
    """The results as markdown tables."""
    order = [q[0] for q in QUESTIONS]
    rows = sorted(rows, key=lambda r: (order.index(r["id"]), r["way"], r["round"]))
    model = ", ".join(sorted({r["model"] for r in rows}))
    text = [f"Model: `{model}`. {len(rows)} answers, last one on {max(r['date'] for r in rows)}.", "",
            "Tokens, time, AI calls and lookups are the middle value (median) for one question.", "",
            "| Questions | Way | Right | Tokens | Seconds | AI calls | Lookups |", "|---|---|---|---|---|---|---|"]
    for level in [*dict.fromkeys(q[1] for q in QUESTIONS), "all"]:
        for way in TOOLS:
            some = [r for r in rows if r["way"] == way and level in (r["level"], "all")]
            if some:
                mid = lambda f: median(f(r) for r in some)
                text.append(f"| {level} | {way} | {sum(r['right'] for r in some)} of {len(some)} "
                            f"| {mid(lambda r: r['tokens_in'] + r['tokens_out']):,.0f} | {mid(lambda r: r['seconds']):.1f} "
                            f"| {mid(lambda r: r['ai_calls']):g} | {mid(lambda r: r['lookups']):g} |")
    text += ["", "| Way | All tokens in | All tokens out | Right in each round |", "|---|---|---|---|"]
    for way in TOOLS:
        some = [r for r in rows if r["way"] == way]
        rounds = [sum(r["right"] for r in some if r["round"] == n) for n in sorted({r["round"] for r in some})]
        text.append(f"| {way} | {sum(r['tokens_in'] for r in some):,} | {sum(r['tokens_out'] for r in some):,} "
                    f"| {', '.join(map(str, rounds))} |")
    wrong = [f"- {r['id']}, {r['way']}, round {r['round']}: "
             + (f"stopped after {MAX_AI_CALLS} AI calls" if r["ai_calls"] >= MAX_AI_CALLS and not r["reply"]
                else f"said `{(r['reply'].strip().splitlines() or ['nothing'])[-1][:120]}`")
             + f", expected `{'; '.join(map(str, ANSWERS[r['id']]))}`" for r in rows if not r["right"]]
    return "\n".join(text + ["", "**Wrong answers**", "", *(wrong or ["None."])]) + "\n"


def run_all(client, saved, rounds, workers):
    """Ask everything that isn't saved yet. Each answer is saved at once, so a stopped run can carry on."""
    rows = [json.loads(line) for line in saved.read_text("utf-8").splitlines()] if saved.exists() else []
    done = {(r["model"], r["id"], r["way"], r["round"]) for r in rows}
    todo = [(q, way, n) for n in range(1, rounds + 1) for q in QUESTIONS for way in TOOLS
            if (MODEL, q[0], way, n) not in done]
    print(f"{len(todo)} questions to ask, {len(done)} already saved.")
    with ThreadPoolExecutor(workers) as pool, saved.open("a", encoding="utf-8") as file:
        jobs = {pool.submit(ask, client, way, q[2], q[3]): (q, way, n) for q, way, n in todo}
        try:
            for i, job in enumerate(as_completed(jobs), 1):
                q, way, n = jobs[job]
                row = {"model": MODEL, "date": time.strftime("%Y-%m-%d"), "id": q[0], "level": q[1], "way": way,
                       "round": n, **job.result()}
                row["right"] = is_right(row["reply"], ANSWERS[q[0]])
                file.write(json.dumps(row) + "\n")
                file.flush()
                rows.append(row)
                print(f"{i}/{len(todo)} {q[0]} {way}: {'right' if row['right'] else 'WRONG'}")
        except BaseException:
            pool.shutdown(cancel_futures=True)
            raise
    return [r for r in rows if r["model"] == MODEL]


def find_key():
    if os.environ.get("GOOGLE_API_KEY"):
        return os.environ["GOOGLE_API_KEY"]
    try:
        return tomllib.loads((HERE.parent / ".streamlit" / "secrets.toml").read_text("utf-8"))["GOOGLE_API_KEY"]
    except (FileNotFoundError, KeyError):
        raise SystemExit("This needs your own Gemini key. The main README explains where to put it.")


def main():
    options = argparse.ArgumentParser(description="Compare two ways of giving an AI its tools.")
    options.add_argument("--try", dest="trial", action="store_true", help="one easy question each way, nothing saved")
    options.add_argument("--report", action="store_true", help="only rewrite results.md")
    options.add_argument("--rounds", type=int, default=3)
    options.add_argument("--workers", type=int, default=4, help="questions at the same time. Use 1 if Google says too many")
    options.add_argument("--per-minute", type=int, default=12, help="most AI calls a minute. A free key allowed 15")
    options = options.parse_args()
    Pace.gap = 60 / options.per_minute
    saved = HERE / "answers.jsonl"
    if options.report:
        rows = [r for r in map(json.loads, saved.read_text("utf-8").splitlines()) if r["model"] == MODEL]
    else:
        client = genai.Client(api_key=find_key(), http_options=types.HttpOptions(timeout=120_000))
        if options.trial:
            q = QUESTIONS[2]
            for way in TOOLS:
                result = ask(client, way, q[2], q[3])
                print(way, "right" if is_right(result["reply"], ANSWERS[q[0]]) else "WRONG", result, sep=" | ")
            return
        rows = run_all(client, saved, options.rounds, options.workers)
    (HERE / "results.md").write_text(report(rows), "utf-8")
    print("Saved results.md")


if __name__ == "__main__":
    main()
