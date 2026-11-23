"""Tool calling, without the real LLM: a fake model that asks for a tool, then answers."""

import json
from types import SimpleNamespace

from google.genai import types

import assistant
from llm.base import Tool
from llm.gemini import GeminiProvider
from llm.openai_compatible import OpenAICompatibleProvider


def add_one_tool(ran: list) -> Tool:
    return Tool(
        name="add_one",
        description="adds one",
        parameters={"type": "object", "properties": {"number": {"type": "integer"}}},
        run=lambda number: ran.append(number) or number + 1,
    )


class FakeGeminiModels:
    """Plays Gemini: first response asks for a tool, second one answers in text."""

    def __init__(self):
        self.calls = 0

    def generate_content(self, model, contents, config):
        self.calls += 1
        if self.calls == 1:
            call = SimpleNamespace(name="add_one", args={"number": 41})
            request = types.Content(role="model", parts=[types.Part.from_text(text="(tool request)")])
            return SimpleNamespace(function_calls=[call], candidates=[SimpleNamespace(content=request)])
        return SimpleNamespace(function_calls=None, text="תשובה סופית")


def test_gemini_tool_loop_runs_the_requested_tool():
    provider = GeminiProvider(model="fake", embedding_model="fake")
    fake = FakeGeminiModels()
    provider._client = SimpleNamespace(models=fake)
    ran = []

    text, used = provider.chat_with_tools("שאלה", "system", [add_one_tool(ran)])

    assert text == "תשובה סופית"
    assert used == ["add_one"]
    assert ran == [41]  # our Python function ran, with the LLM's arguments
    assert fake.calls == 2


class FakeOpenAICompletions:
    """Plays an OpenAI-compatible model: asks for a tool, then answers. Records what it was sent."""

    def __init__(self):
        self.sent = []

    def create(self, model, messages, tools, temperature):
        self.sent.append([dict(m) for m in messages])
        if len(self.sent) == 1:
            call = SimpleNamespace(id="call_1", function=SimpleNamespace(name="add_one", arguments='{"number": 41}'))
            message = SimpleNamespace(
                tool_calls=[call],
                content=None,
                model_dump=lambda exclude_none: {"role": "assistant", "tool_calls": [{"id": "call_1"}]},
            )
        else:
            message = SimpleNamespace(tool_calls=None, content="תשובה סופית")
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def test_openai_tool_loop_runs_the_requested_tool():
    provider = OpenAICompatibleProvider(model="fake", embedding_model="fake", base_url="http://fake/v1")
    fake = FakeOpenAICompletions()
    provider.client = SimpleNamespace(chat=SimpleNamespace(completions=fake))
    ran = []

    text, used = provider.chat_with_tools("שאלה", "system", [add_one_tool(ran)])

    assert text == "תשובה סופית"
    assert used == ["add_one"]
    assert ran == [41]
    # The tool's result went back to the model as a "tool" message
    tool_message = fake.sent[1][-1]
    assert tool_message["role"] == "tool"
    assert json.loads(tool_message["content"]) == 42


def test_findings_tool_runs_analysis_only_when_asked(monkeypatch):
    """The slow payslip analysis must not run for questions that don't need it."""
    analysis_runs = []

    def get_analysis():
        analysis_runs.append(1)
        return None

    def fake_chat(question, system_prompt, tools):
        return "תשובה בלי כלים", []

    monkeypatch.setattr(assistant, "chat_with_tools", fake_chat)
    response = assistant.answer(conn=None, question="שלום", document="contract_001", get_analysis=get_analysis)

    assert response.answer == "תשובה בלי כלים"
    assert analysis_runs == []


def test_question_is_redacted_before_the_llm(monkeypatch):
    seen = []

    def fake_chat(question, system_prompt, tools):
        seen.append(question)
        return "ok", []

    monkeypatch.setattr(assistant, "chat_with_tools", fake_chat)
    assistant.answer(conn=None, question="הת״ז שלי 123456782, שילמו לי הכל?", document="contract_001",
                     get_analysis=lambda: None)

    assert "123456782" not in seen[0]
    assert "[ID_1]" in seen[0]


def test_plain_numbers():
    from decimal import Decimal

    assert assistant.plain(Decimal("9.0")) == "9"
    assert assistant.plain(Decimal("1875.00")) == "1875"
    assert assistant.plain(Decimal("1.50")) == "1.5"
    assert assistant.plain(Decimal("30")) == "30"
