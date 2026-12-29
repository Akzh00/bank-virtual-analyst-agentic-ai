"""Ask a sample bank database questions in plain English. Run: streamlit run app.py"""
import os
import uuid

import streamlit as st
from google.adk.agents import Agent
from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

import bank

MODEL = os.environ.get("ASK_MODEL", "gemini-3.5-flash-lite")
MAX_AI_CALLS = 6  # for one question, so a confused AI can't run up a bill
EXAMPLES = ["Which branch holds the most money?", "What kinds of customers do we have?",
            "Show me the three biggest accounts.", "Delete the Kepong branch."]
INSTRUCTIONS = f"""You answer questions about a small bank database for people who don't know SQL.
Tables:
{bank.SCHEMA}

- Use the query tool for every fact. Never answer with a number you did not get from it.
- Write one SQLite SELECT per call. If it returns an error, fix the query and try again, at most twice.
- Start with the answer in one short sentence, then a small table if it helps. Balances are in ringgit (RM).
- customer_id and account_id are stand-ins, not real numbers. Customer names are not available. Say so if asked.
- You can only read. If asked to change something, say you can't.
- If the data can't answer the question, say so."""

st.set_page_config(page_title="Ask your data", page_icon="💬")
st.title("Ask your data")
st.caption("Questions in plain English about a sample bank. All data is made up.")

try:
    key = st.secrets.get("GOOGLE_API_KEY", "")
except FileNotFoundError:  # no secrets file on this computer
    key = ""
if key:
    os.environ["GOOGLE_API_KEY"] = key
if not os.environ.get("GOOGLE_API_KEY"):
    st.error("This app needs your own Gemini key. The README explains where to put it.")
    st.stop()

if not bank.DB.exists():
    bank.create()

if "runner" not in st.session_state:
    agent = Agent(name="bank_assistant", model=MODEL, instruction=INSTRUCTIONS, tools=[bank.query])
    st.session_state.runner = Runner(app_name="ask_your_data", agent=agent, auto_create_session=True,
                                     session_service=InMemorySessionService())
    st.session_state.chat = uuid.uuid4().hex
    st.session_state.messages = []


def ask(question):
    """Return the answer and the SQL the AI ran to get it."""
    answer, queries = [], []
    for event in st.session_state.runner.run(
            user_id="visitor", session_id=st.session_state.chat,
            run_config=RunConfig(max_llm_calls=MAX_AI_CALLS),
            new_message=types.Content(role="user", parts=[types.Part(text=question)])):
        queries += [call.args.get("sql", "") for call in event.get_function_calls()]
        if event.is_final_response() and event.content:
            answer += [part.text for part in event.content.parts or [] if part.text and not part.thought]
    return "".join(answer) or "I couldn't find an answer. Try asking it another way.", queries


def show(message):
    with st.chat_message(message["role"]):
        st.markdown(message["text"])
        if message.get("queries"):
            with st.expander("How it got this"):
                for sql in message["queries"]:
                    st.code(sql, language="sql")


picked = None
with st.sidebar:
    st.subheader("Try one of these")
    for example in EXAMPLES:
        if st.button(example, width="stretch"):
            picked = example
    st.caption("The AI gets a copy of the data without names or real ID numbers, and it can only read.")

for old in st.session_state.messages:
    show(old)

question = st.chat_input("Ask about branches, customers or balances") or picked
if question:
    st.session_state.messages.append({"role": "user", "text": question})
    show(st.session_state.messages[-1])
    try:
        with st.spinner("Looking it up..."):
            text, sql_used = ask(question)
    except Exception as e:  # bad key, no internet, too many calls: tell the person, don't crash
        text, sql_used = f"I couldn't get an answer ({type(e).__name__}). Please try again, or ask it another way.", []
    st.session_state.messages.append({"role": "assistant", "text": text, "queries": sql_used})
    show(st.session_state.messages[-1])
