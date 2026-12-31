"""Check the comparison itself: the answers, the sandbox, the marking and the counting. No key or internet needed.

The AI here is a scripted stand-in, so this says nothing about which way is better.
"""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from google.genai import errors, types

import compare
from questions import ANSWERS, QUESTIONS

ALL_DEPOSITS = """total = 0
for branch in list_branches():
    for month in range(1, 13):
        total += get_branch_month(branch["branch_id"], month)["deposits"]
print(total)"""


def reply(*parts):
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=list(parts)))],
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=100, candidates_token_count=10, thoughts_token_count=5))


def use(name, **args):
    return types.Part(function_call=types.FunctionCall(name=name, args=args))


def pretend_ai(*replies):
    """Gives these replies in order, then repeats the last one. Remembers what it was sent."""
    ai = SimpleNamespace(sent=[])

    def generate_content(model, contents, config):
        ai.sent.append(list(contents))
        answer = replies[min(len(ai.sent), len(replies)) - 1]
        if isinstance(answer, Exception):
            raise answer
        return answer

    ai.models = SimpleNamespace(generate_content=generate_content)
    return ai


class Questions(unittest.TestCase):
    def test_every_answer_is_right(self):
        self.assertEqual(len(QUESTIONS), 20)
        self.assertEqual([q[0] for q in QUESTIONS], list(ANSWERS))
        for number, _, question, _, proof in QUESTIONS:
            with self.subTest(question):
                self.assertEqual(proof(), ANSWERS[number])


class Marking(unittest.TestCase):
    def test_right(self):
        for text, expected in [("It is 8.\nANSWER: 8", [8]), ("**ANSWER: RM 27,827,966.00**", [27827966]),
                               ("ANSWER: -RM1,669,778", [-1669778]), ("ANSWER: RM -1,669,778", [-1669778]),
                               ("ANSWER: Johor Bahru branch; 84.3%", ["Johor Bahru", 84.3]),
                               ("ANSWER: Not available.", ["not available"]), ("ANSWER: 1\nANSWER: 8", [8])]:
            self.assertTrue(compare.is_right(text, expected), text)

    def test_wrong(self):
        for text, expected in [("", [8]), ("The answer is 8", [8]), ("ANSWER: 18", [8]), ("ANSWER: 7 or 8", [8]),
                               ("ANSWER: Ipoh", ["Ipoh", 103]), ("ANSWER: Ipoh or Melaka; 103", ["Ipoh", 103]),
                               ("ANSWER: 1,669,778", [-1669778]), ("ANSWER: --8", [8]), ("ANSWER: 0", ["not available"]),
                               ("ANSWER: 84.2", [84.3])]:
            self.assertFalse(compare.is_right(text, expected), text)


class Sandbox(unittest.TestCase):
    def run_script(self, code):
        return compare.run_script(code, lambda: None)

    def test_it_can_use_the_bank(self):
        self.assertEqual(self.run_script(ALL_DEPOSITS)["printed"].strip(), str(ANSWERS["h2"][0]))

    def test_it_cannot_reach_this_computer(self):
        secret = Path(__file__).as_posix()
        for code in [f"print(open({secret!r}).read())", "import os\nprint(os.listdir('/'))",
                     "import os\nprint(os.environ['PATH'])", "import socket", "import subprocess",
                     "print(list_branches.__globals__)"]:
            with self.subTest(code):
                result = self.run_script(code)
                self.assertIn("error", result)
                self.assertEqual(result["printed"], "")

    def test_a_runaway_script_is_stopped(self):
        with mock.patch.dict(compare.SCRIPT_LIMITS, max_feed_duration_secs=0.3):
            self.assertIn("time limit", self.run_script("while True: pass")["error"])
        self.assertIn("error", self.run_script("x = 'a' * 10**10"))

    def test_too_much_output_is_cut(self):
        self.assertEqual(len(self.run_script("print('a' * 50000)")["printed"]), compare.MAX_OUTPUT)


class Asking(unittest.TestCase):
    def test_one_at_a_time(self):
        ai = pretend_ai(reply(use("get_branch_month", branch_id="B2", month=3), use("get_branch_month", branch_id="B9", month=3)),
                        reply(types.Part(text="ANSWER: 19")))
        out = compare.ask(ai, "one at a time", "?", "number")
        self.assertEqual((out["reply"], out["ai_calls"], out["lookups"], out["tokens_in"], out["tokens_out"]),
                         ("ANSWER: 19", 2, 2, 200, 30))
        good, bad = (p.function_response.response for p in ai.sent[1][-1].parts)
        self.assertEqual(good["result"]["complaints"], 19)
        self.assertIn("error", bad["result"])

    def test_one_script(self):
        ai = pretend_ai(reply(use("run_script", code=ALL_DEPOSITS)), reply(types.Part(text="ANSWER: 1")))
        out = compare.ask(ai, "one script", "?", "amount")
        self.assertEqual((out["ai_calls"], out["lookups"]), (2, 97))
        self.assertIn(str(ANSWERS["h2"][0]), ai.sent[1][-1].parts[0].function_response.response["printed"])

    def test_each_way_has_only_its_own_tools(self):
        for way, name in [("one at a time", "run_script"), ("one script", "list_branches")]:
            self.assertIn("error", compare.run_tool(way, name, {}, lambda: None))

    def test_wrong_inputs_go_back_to_the_ai(self):
        self.assertIn("error", compare.run_tool("one at a time", "get_branch_month", {"branch": "B1"}, lambda: None))
        self.assertIn("error", compare.run_tool("one script", "run_script", {}, lambda: None))

    def test_a_confused_ai_is_stopped(self):
        out = compare.ask(pretend_ai(reply(use("list_branches"))), "one at a time", "?", "number")
        self.assertEqual((out["ai_calls"], out["reply"]), (compare.MAX_AI_CALLS, ""))

    def test_waiting_for_a_busy_service_is_not_counted(self):
        busy = errors.APIError(429, {"error": {"message": "slow down"}})
        with mock.patch.object(compare.time, "sleep") as sleep:
            out = compare.ask(pretend_ai(busy, reply(types.Part(text="ANSWER: 8"))), "one script", "?", "number")
        sleep.assert_called_once_with(5)
        self.assertEqual(out["ai_calls"], 1)
        self.assertLess(out["seconds"], 1)

    def test_calls_are_spread_out_and_the_wait_is_not_counted(self):
        ai = pretend_ai(reply(use("list_branches")), reply(use("list_branches")), reply(types.Part(text="ANSWER: 8")))
        start = compare.time.monotonic()
        with mock.patch.multiple(compare.Pace, gap=0.2, next_turn=0.0):
            out = compare.ask(ai, "one at a time", "?", "number")
        self.assertGreaterEqual(compare.time.monotonic() - start, 0.39)
        self.assertLess(out["seconds"], 0.2)

    def test_a_bad_key_stops_at_once(self):
        with self.assertRaises(errors.APIError):
            compare.ask(pretend_ai(errors.APIError(400, {"error": {"message": "bad key"}})), "one script", "?", "number")


class Everything(unittest.TestCase):
    def test_a_stopped_run_carries_on_and_reports(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch("builtins.print"):
            saved = Path(folder) / "answers.jsonl"
            first = compare.run_all(pretend_ai(reply(types.Part(text="ANSWER: 8"))), saved, 1, 4)
            self.assertEqual(len(first), 40)
            ai = pretend_ai(reply(types.Part(text="ANSWER: 8")))
            rows = compare.run_all(ai, saved, 2, 4)
            self.assertEqual((len(rows), len(ai.sent)), (80, 40))
        text = compare.report(rows)
        self.assertIn("| all | one script | 2 of 40 | 115 |", text)
        self.assertIn("said `ANSWER: 8`, expected `Perak`", text)


if __name__ == "__main__":
    unittest.main()
