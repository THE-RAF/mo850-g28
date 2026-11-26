"""Shared fixtures. The tests need no network: the model is replaced by FakeLLM."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import cvlib  # noqa: E402
from make_specs import make_specs  # noqa: E402


@pytest.fixture
def specs():
    return {spec["id_especificacao"]: spec for spec in make_specs(24)}


@pytest.fixture
def any_length(monkeypatch):
    """Lift the length check so short hand-written texts can exercise the other checks."""
    monkeypatch.setattr(cvlib, "LENGTH_TOLERANCE", (0.0, 100.0))


def cv_text(spec: dict, lang: str, summary: str) -> str:
    """A minimal CV that states the spec's facts the way the checks expect."""
    unit = (lambda n: f"{n} year{'s' if n > 1 else ''}") if lang == "en" else (lambda n: f"{n} ano{'s' if n > 1 else ''}")
    head = {"en": ("Summary", "Experience", "Education", "Skills"),
            "pt": ("Resumo", "Experiência", "Formação", "Habilidades")}[lang]
    jobs = "\n".join(f"{company}, {unit(years)}\n- Work done." for company, years in zip(spec["empresas"], spec["anos_por_emprego"]))
    cert = f"\n- {spec['certificacao']}" if spec["certificacao"] else ""
    return (f"{head[0]}\n{summary}\n\n{head[1]}\n{jobs}\n\n{head[2]}\nDegree, {spec['ano_formatura']}{cert}\n\n"
            f"{head[3]}\n- " + "\n- ".join(spec["habilidades"]))


class FakeLLM:
    """Stands in for llm.LLM: `answer(prompt, schema)` returns the text; every prompt is recorded."""

    def __init__(self, answer):
        self.answer, self.prompts, self.spent_usd, self.used_usd = answer, [], 0.0, 0.0

    def ask(self, system, prompt, schema=None, model=None, effort=None):
        self.prompts.append(prompt)
        return {"text": self.answer(prompt, schema), "model": "fake-model", "timestamp": "2026-11-26T00:00:00+00:00"}
