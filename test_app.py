"""Run the whole app with a scripted stand-in for the AI, so no key and no internet are needed.

This tests the wiring and the safety, not how good the real AI's answers are.
"""
import logging
import os
import unittest
from pathlib import Path
from unittest import mock

os.environ["GOOGLE_API_KEY"] = "not-a-real-key"

import google.adk.agents
from google.adk.models import BaseLlm, LlmResponse
from google.genai import types
from streamlit.testing.v1 import AppTest

import bank

logging.disable(logging.CRITICAL)  # one test breaks the connection on purpose
RealAgent = google.adk.agents.Agent
sent = []  # everything the "AI" was given


class PretendAI(BaseLlm):
    """Runs whatever SQL follows 'SQL:' in the question, then repeats the result."""

    async def generate_content_async(self, request, stream=False):
        sent.append(request.model_dump_json(include={"contents", "config"}))
        part = request.contents[-1].parts[0]
        if "loop" in str(request.contents[0]):
            reply = types.Part(function_call=types.FunctionCall(name="query", args={"sql": "oops"}))
        elif part.function_response:
            reply = types.Part(text=f"Result: {part.function_response.response}")
        elif "SQL:" in part.text:
            reply = types.Part(function_call=types.FunctionCall(name="query", args={"sql": part.text.split("SQL:")[1]}))
        elif part.text == "break":
            raise ConnectionError("no internet")
        else:
            reply = types.Part(text="Hello")
        yield LlmResponse(content=types.Content(role="model", parts=[reply]))


class App(unittest.TestCase):
    def setUp(self):
        sent.clear()
        pretend = lambda **k: RealAgent(**{**k, "model": PretendAI(model="pretend")})
        patch = mock.patch.object(google.adk.agents, "Agent", pretend)
        patch.start()
        self.addCleanup(patch.stop)
        secrets = mock.patch("streamlit.secrets", {})  # ignore a real key on this computer
        secrets.start()
        self.addCleanup(secrets.stop)
        self.app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=60).run()

    def ask(self, question):
        self.app.chat_input[0].set_value(question).run()
        self.assertFalse(self.app.exception)
        return self.app.session_state.messages[-1]

    def test_answers_and_shows_its_query(self):
        reply = self.ask("How many? SQL: SELECT count(*) FROM customers")
        self.assertIn("[[10]]", reply["text"])
        self.assertIn("SELECT count(*) FROM customers", self.app.code[0].value)

    def test_the_ai_never_receives_names_or_real_ids(self):
        self.ask("SQL: SELECT * FROM customers JOIN accounts USING (customer_id)")
        everything = "".join(sent)
        self.assertIn("cust_", everything)
        for value in [c[0] for c in bank.CUSTOMERS] + [c[2] for c in bank.CUSTOMERS] + [a[0] for a in bank.ACCOUNTS]:
            self.assertNotIn(value, everything)

    def test_changing_data_is_refused(self):
        self.assertIn("error", self.ask("SQL: DROP TABLE branches")["text"])
        self.assertIn("[[5]]", self.ask("SQL: SELECT count(*) FROM branches")["text"])

    def test_harmless_question_is_not_blocked(self):
        self.assertEqual(self.ask("How many accounts were deleted last year?")["text"], "Hello")

    def test_ai_service_down_does_not_crash(self):
        self.assertIn("couldn't get an answer", self.ask("break")["text"])

    def test_a_confused_ai_is_stopped(self):
        self.assertIn("couldn't get an answer", self.ask("loop")["text"])
        self.assertEqual(len(sent), 6)

    def test_example_button(self):
        self.app.sidebar.button[0].click().run()
        self.assertEqual(self.app.session_state.messages[-1]["text"], "Hello")

    def test_without_a_key_it_explains(self):
        with mock.patch.dict(os.environ):
            del os.environ["GOOGLE_API_KEY"]
            app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=60).run()
        self.assertIn("needs your own Gemini key", app.error[0].value)


if __name__ == "__main__":
    unittest.main()
