"""Cache and spend cap of the API client (src/llm.py), with a fake Anthropic client."""
from types import SimpleNamespace

import pytest

from llm import LLM, BudgetExceeded, LLMError, logged_spend


class FakeAnthropic:
    def __init__(self, stop_reason="end_turn"):
        self.calls, self.stop_reason = [], stop_reason
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **request):
        self.calls.append(request)
        return SimpleNamespace(
            model=request["model"], stop_reason=self.stop_reason,
            content=[SimpleNamespace(type="thinking"), SimpleNamespace(type="text", text=" answer ")],
            usage=SimpleNamespace(input_tokens=1_000_000, output_tokens=1_000_000))


def test_the_same_question_is_paid_once_even_across_runs(tmp_path):
    cache, client = tmp_path / "responses.jsonl", FakeAnthropic()
    llm = LLM("claude-haiku-5-5", cache_path=cache, client=client)
    first = llm.ask("system", "question")
    second = llm.ask("system", "question")
    assert first["text"] == second["text"] == "answer" and not first["cached"] and second["cached"]
    assert llm.calls == 1 and llm.spent_usd == pytest.approx(0.60)  # 1M tokens in + 1M out on Haiku
    assert llm.used_usd == pytest.approx(1.20)  # the answer was used twice, paid once
    again = LLM("claude-haiku-5-5", cache_path=cache, client=client)  # a new run reads the cache file
    assert again.ask("system", "question")["text"] == "answer" and again.calls == 0 and len(client.calls) == 1
    assert again.cached("system", "another question") is None
    assert logged_spend(cache) == pytest.approx(0.60)


def test_model_effort_and_schema_are_part_of_the_question(tmp_path):
    client = FakeAnthropic()
    llm = LLM("claude-haiku-5-5", cache_path=tmp_path / "c.jsonl", client=client)
    llm.ask("s", "q")
    llm.ask("s", "q", effort="medium")
    llm.ask("s", "q", model="claude-sonnet-5-5")
    llm.ask("s", "q", schema={"type": "object"})
    assert len(client.calls) == 4
    assert client.calls[3]["output_config"] == {"effort": "low", "format": {"type": "json_schema", "schema": {"type": "object"}}}


def test_spend_cap_stops_new_calls_but_not_cached_answers(tmp_path):
    llm = LLM("claude-haiku-5-5", max_usd=0.50, cache_path=tmp_path / "c.jsonl", client=FakeAnthropic())
    llm.ask("s", "first")  # allowed: nothing spent yet; it costs US$ 0.60
    with pytest.raises(BudgetExceeded):
        llm.ask("s", "second")
    assert llm.ask("s", "first")["text"] == "answer"


def test_an_incomplete_answer_is_an_error_and_is_not_reused(tmp_path):
    client = FakeAnthropic(stop_reason="max_tokens")
    llm = LLM("claude-haiku-5-5", cache_path=tmp_path / "c.jsonl", client=client)
    for _ in range(2):
        with pytest.raises(LLMError):
            llm.ask("s", "q")
    assert len(client.calls) == 2


def test_a_line_cut_short_by_a_crash_is_skipped(tmp_path):
    cache, client = tmp_path / "c.jsonl", FakeAnthropic()
    LLM("claude-haiku-5-5", cache_path=cache, client=client).ask("s", "q")
    with cache.open("a", encoding="utf-8") as f:
        f.write('{"key": "half a rec')  # the process died while writing
    llm = LLM("claude-haiku-5-5", cache_path=cache, client=client)
    assert llm.ask("s", "q")["text"] == "answer" and llm.calls == 0
    llm.ask("s", "new question")  # must land on a line of its own
    assert LLM("claude-haiku-5-5", cache_path=cache, client=client).cached("s", "new question")


def test_unknown_model_is_refused():
    with pytest.raises(ValueError):
        LLM("some-other-model")
