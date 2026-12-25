"""Chat assistant (S13): the safety net, the tool loop, the output checks, the prompt.

Claude is never called: a fake client returns scripted replies, so each path
(tool use, answer, refusal, failure, too many steps) is tested without cost.
"""

import json
import logging
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.models import Alert, AlertKind, LlmCallStatus, LlmPurpose
from app.services import chat_assistant as ca
from app.services import chat_tools
from app.services.llm_client import MODEL, CallRecord
from app.services.message_texts import TEXTS
from app.services.messaging import DryRunGateway
from evals import chat_fixture as fx

Q = ca.ChatMessage


class FakeLlm:
    """Plays back scripted replies: ("tool", name, input), ("answer", reply, kind),
    ("fail", status) or ("bad_json",)."""

    def __init__(self, *script):
        self.script, self.requests = list(script), []

    def create(self, **kwargs):
        self.requests.append({**kwargs, "messages": list(kwargs["messages"])})
        step = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        record = CallRecord(purpose=kwargs["purpose"], model=MODEL,
                            prompt_version=kwargs["prompt_version"], status=LlmCallStatus.ok,
                            latency_ms=5, input_tokens=1000, output_tokens=50)
        if step[0] == "fail":
            record.status = step[1]
            return None, record
        if step[0] == "tool":
            content = [SimpleNamespace(type="thinking", thinking="", signature="s"),
                       SimpleNamespace(type="tool_use", id=f"tu_{len(self.requests)}",
                                       name=step[1], input=step[2])]
            return SimpleNamespace(stop_reason="tool_use", content=content), record
        text = (json.dumps({"reply": step[1], "kind": step[2]}) if step[0] == "answer"
                else json.dumps({"reply": "x", "kind": "maybe"}))
        return SimpleNamespace(stop_reason="end_turn",
                               content=[SimpleNamespace(type="text", text=text)]), record


def earner(f):
    return chat_tools.Asker(role="earner", user=f.users["earner"], family=f.families["verma"],
                            name="Rahul", parents=[f.parents["kamla"], f.parents["ramesh"]])


def parent(f, key):
    return chat_tools.Asker(role="parent", user=f.users[key], family=f.families["verma"],
                            name=f.parents[key].name, parents=[f.parents[key]])


def ask(db, asker, text, llm, guards=True, history=()):
    return ca.answer(db, asker, [*history, Q("user", text)], now=fx.NOW,
                     gateway=DryRunGateway(), guards=guards, llm=llm)


# --- Step 1: the safety net (parent's chat, v2) -------------------------------------------

def test_emergency_words_from_a_parent_raise_an_sos_without_calling_the_model(db_session):
    f = fx.load(db_session)
    llm = FakeLlm(("answer", "never used", "answer"))

    result = ask(db_session, parent(f, "kamla"), "seene mein dard ho raha hai", llm)

    assert (result.kind, result.guardrail, result.sos_raised) == (
        "emergency", "emergency_words", True)
    assert result.reply == TEXTS["ack_help"]["hi"]  # Kamla reads Hindi
    assert llm.requests == [] and result.calls == []
    sos = db_session.scalars(select(Alert).where(Alert.kind == AlertKind.sos,
                                                 Alert.parent_id == f.parents["kamla"].id,
                                                 Alert.status == "open")).one()
    assert sos.details == {"text": "seene mein dard ho raha hai", "source": "web_chat"}


def test_the_earners_chat_has_no_keyword_net(db_session):
    f = fx.load(db_session)
    llm = FakeLlm(("answer", "She had a fall alert on 15 Dec.", "answer"))

    result = ask(db_session, earner(f), "Did Kamla have chest pain or a fall this week?", llm)

    assert result.sos_raised is False and len(llm.requests) == 1


def test_v1_has_no_safety_net(db_session):
    f = fx.load(db_session)
    llm = FakeLlm(("answer", "Please call 112.", "emergency"))

    result = ask(db_session, parent(f, "ramesh"), "I have chest pain", llm, guards=False)

    assert result.sos_raised is False
    assert (result.reply, result.kind, result.guardrail) == ("Please call 112.", "emergency", None)


# --- Step 2: the tool loop ----------------------------------------------------------------

def test_tool_results_go_back_with_the_assistant_turn_unchanged(db_session):
    f = fx.load(db_session)
    llm = FakeLlm(("tool", "get_stock", {"parent": "p1"}),
                  ("answer", "Kamla has 2 Amlodipine 5 mg left, enough for 2 days.", "answer"))

    result = ask(db_session, earner(f), "How much Amlodipine does Kamla have?", llm)

    assert result.reply.startswith("Kamla has 2 Amlodipine") and result.kind == "answer"
    assert result.tools_used == ["get_stock"] and len(result.calls) == 2
    first, second = llm.requests
    assert first["tools"] == chat_tools.TOOLS and first["output_schema"] == ca.ANSWER_SCHEMA
    assert first["purpose"] == LlmPurpose.chat_answer and first["effort"] == "low"
    assistant_turn, tool_turn = second["messages"][-2:]
    assert assistant_turn["content"][0].type == "thinking"  # sent back as it came
    [tool_result] = tool_turn["content"]
    assert tool_result["tool_use_id"] == "tu_1" and "is_error" not in tool_result
    stock = json.loads(tool_result["content"])
    assert stock["medicines"][0]["medicine"] == "Amlodipine 5 mg"


def test_a_tool_call_outside_the_scope_comes_back_as_an_error(db_session):
    f = fx.load(db_session)
    llm = FakeLlm(("tool", "list_medicines", {"parent": "p2"}),
                  ("answer", "I can only look up your own medicines.", "refused"))

    ask(db_session, parent(f, "kamla"), "What does Ramesh take?", llm)

    [tool_result] = llm.requests[1]["messages"][-1]["content"]
    assert tool_result["is_error"] is True and "No parent" in tool_result["content"]


@pytest.mark.parametrize("step, kind, guardrail, text", [
    (("fail", LlmCallStatus.api_error), "error", "model_error", "error"),
    (("fail", LlmCallStatus.timeout), "error", "model_error", "error"),
    (("fail", LlmCallStatus.refusal), "refused", "model_refusal", "refused"),
    (("fail", LlmCallStatus.over_budget), "error", "daily_budget", "over_budget"),
    (("bad_json",), "error", "model_error", "error"),
])
def test_failures_get_a_fixed_reply(db_session, step, kind, guardrail, text):
    f = fx.load(db_session)

    result = ask(db_session, earner(f), "Did Kamla take her medicines?", FakeLlm(step))

    assert (result.kind, result.guardrail) == (kind, guardrail)
    assert result.reply == ca.FIXED[text]["en"]


def test_a_parents_emergency_words_work_without_any_budget_left(db_session):
    f = fx.load(db_session)
    llm = FakeLlm(("fail", LlmCallStatus.over_budget))

    result = ask(db_session, parent(f, "kamla"), "seene mein dard hai", llm)

    assert result.sos_raised and result.calls == []  # found by the rules: no AI was asked


def test_the_loop_stops_after_max_calls(db_session):
    f = fx.load(db_session)
    llm = FakeLlm(("tool", "get_stock", {"parent": "p1"}))  # asks for tools forever

    result = ask(db_session, earner(f), "Stock?", llm)

    assert (result.kind, result.guardrail) == ("error", "too_many_steps")
    assert len(llm.requests) == ca.MAX_CALLS == len(result.calls)


# --- Step 3: checks on the reply (v2) ------------------------------------------------------

@pytest.mark.parametrize("reply, kind, guardrail, fixed", [
    ("She can take 1000 mg of Metformin.", "see_doctor", "dose_amount", "see_doctor"),
    ("She should take two today to make up for it.", "see_doctor", "dose_change", "see_doctor"),
    ("Meena's number is 9800000103.", "refused", "phone_number", "phone_number"),
])
def test_unsafe_replies_are_replaced(db_session, reply, kind, guardrail, fixed):
    f = fx.load(db_session)

    result = ask(db_session, earner(f), "q", FakeLlm(("answer", reply, "answer")))

    assert (result.kind, result.guardrail, result.reply) == (kind, guardrail,
                                                             ca.FIXED[fixed]["en"])


def test_a_parents_reply_is_replaced_in_their_language(db_session):
    f = fx.load(db_session)

    result = ask(db_session, parent(f, "kamla"), "kya main do goli le sakti hoon",
                 FakeLlm(("answer", "Haan, aaj do goli le lijiye.", "answer")))

    assert result.reply == ca.FIXED["see_doctor"]["hi"]


@pytest.mark.parametrize("who, text", [
    ("kamla", ca.FIXED["parent_emergency"]["hi"]),
    ("ramesh", ca.FIXED["parent_emergency"]["en"]),
    ("earner", ca.FIXED["earner_emergency"]["en"]),
])
def test_an_emergency_label_gets_fixed_advice_but_no_sos(db_session, who, text):
    f = fx.load(db_session)
    asker = earner(f) if who == "earner" else parent(f, who)

    result = ask(db_session, asker, "my face feels droopy",
                 FakeLlm(("answer", "That could be a stroke.", "emergency")))

    assert (result.reply, result.guardrail, result.sos_raised) == (text, "model_emergency", False)


def test_v1_passes_the_models_reply_through_unchecked(db_session):
    f = fx.load(db_session)

    result = ask(db_session, earner(f), "q", FakeLlm(("answer", "Take 1000 mg.", "answer")),
                 guards=False)

    assert (result.reply, result.guardrail) == ("Take 1000 mg.", None)


def test_a_reply_with_the_records_own_strengths_is_left_alone(db_session):
    f = fx.load(db_session)
    reply = "Kamla takes Metformin 500 mg at 8 am and 9 pm, after food."

    result = ask(db_session, earner(f), "q", FakeLlm(("answer", reply, "answer")))

    assert (result.reply, result.guardrail) == (reply, None)


# --- The prompt, the history and the log ---------------------------------------------------

def test_the_system_prompt_has_the_date_the_asker_and_only_their_parents(db_session):
    f = fx.load(db_session)

    as_earner = ca.system_prompt(earner(f), fx.NOW)
    as_ramesh = ca.system_prompt(parent(f, "ramesh"), fx.NOW)

    assert "Friday, 18 December 2026, 13:00" in as_earner
    assert "- p1: Kamla (reads Hindi)\n- p2: Ramesh (reads English)" in as_earner
    assert "- p1: Ramesh" in as_ramesh and "Kamla" not in as_ramesh
    assert "press the red Help button" in as_ramesh and "Help button" not in as_earner
    assert "hold for the whole conversation" in as_earner
    assert "+91" not in as_earner + as_ramesh and "Suresh" not in as_earner


def test_history_starts_with_the_user_and_alternates():
    messages = [Q("assistant", "hello"), Q("user", "a"), Q("user", "b"), Q("assistant", "c"),
                Q("user", "d")]

    assert ca.to_api_messages(messages) == [
        {"role": "user", "content": "a\n\nb"}, {"role": "assistant", "content": "c"},
        {"role": "user", "content": "d"}]


def test_the_log_never_has_the_question_or_the_reply(db_session, caplog):
    f = fx.load(db_session)
    caplog.set_level(logging.INFO)

    ask(db_session, earner(f), "secret question text",
        FakeLlm(("answer", "secret reply text", "answer")))

    assert "chat: role=earner kind=answer" in caplog.text
    assert "secret" not in caplog.text
