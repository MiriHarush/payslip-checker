"""Tool calling, without the real LLM: a fake model that asks for a tool, then answers."""

from types import SimpleNamespace

import assistant
import llm


class FakeModels:
    """Plays the LLM: first response asks for a tool, second one answers in text."""

    def __init__(self, tool_name: str, args: dict):
        self.calls = 0
        self.tool_name = tool_name
        self.args = args

    def generate_content(self, model, contents, config):
        self.calls += 1
        if self.calls == 1:
            call = SimpleNamespace(name=self.tool_name, args=self.args)
            request = llm.types.Content(role="model", parts=[llm.types.Part.from_text(text="(tool request)")])
            return SimpleNamespace(function_calls=[call], candidates=[SimpleNamespace(content=request)])
        return SimpleNamespace(function_calls=None, text="תשובה סופית")


def test_tool_loop_runs_the_requested_tool(monkeypatch):
    fake = FakeModels("add_one", {"number": 41})
    monkeypatch.setattr(llm, "get_client", lambda: SimpleNamespace(models=fake))
    ran = []

    tool = llm.Tool(
        name="add_one",
        description="adds one",
        parameters={"type": "object", "properties": {"number": {"type": "integer"}}},
        run=lambda number: ran.append(number) or number + 1,
    )
    text, used = llm.chat_with_tools("שאלה", "system", [tool])

    assert text == "תשובה סופית"
    assert used == ["add_one"]
    assert ran == [41]  # our Python function ran, with the LLM's arguments
    assert fake.calls == 2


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
