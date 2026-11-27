"""Access to the Claude API with a response cache and a spend cap.

Every answer is appended to data/llm_cache/responses.jsonl, keyed by everything that defines the
request (model, effort, system prompt, user prompt, output schema). Asking the same question again
costs nothing, so a rerun rebuilds the same dataset and an interrupted run resumes where it stopped.
`LLM.ask` is thread-safe and refuses new calls once the run has spent `max_usd`.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "llm_cache" / "responses.jsonl"
MAX_TOKENS = 16000  # thinking counts as output and varies a lot (up to ~7,000 tokens seen for one CV)

# US$ per million tokens (input, output): Anthropic list prices, November 2026.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}


class LLMError(RuntimeError):
    """The model gave no usable answer; the text that needed it is skipped, not the whole run."""


class BudgetExceeded(LLMError):
    """The run reached its spend cap, so nothing more is sent to the API."""


def load_dotenv(path: Path = ROOT / ".env") -> None:
    """Read KEY=VALUE lines (or a bare `sk-ant-...` key) from .env into os.environ, without overriding."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line.startswith("sk-ant-"):
            os.environ.setdefault("ANTHROPIC_API_KEY", line)
        elif "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"'))


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = PRICES[model]
    return (input_tokens * price_in + output_tokens * price_out) / 1e6


def read_records(cache_path: Path = CACHE) -> list[dict]:
    """Every answer stored in the cache file. A line cut short by a crash is skipped."""
    if not cache_path.exists():
        return []
    records = []
    with cache_path.open(encoding="utf-8") as f:
        for line in f:
            try:
                records.append(json.loads(line))
            except ValueError:
                continue
    return records


def logged_spend(cache_path: Path = CACHE) -> float:
    """Total US$ of every call recorded in the cache file (all runs, all models)."""
    return sum(cost_usd(r["model_requested"], r["input_tokens"], r["output_tokens"])
               for r in read_records(cache_path) if r.get("model_requested") in PRICES)


class LLM:
    """Cached, budget-capped Claude client. `client` is injectable so tests need no network."""

    def __init__(self, model: str, effort: str = "low", max_usd: float | None = None,
                 cache_path: Path = CACHE, client=None):
        if model not in PRICES:
            raise ValueError(f"no price for model {model!r}: add it to PRICES in src/llm.py")
        self.model, self.effort, self.max_usd = model, effort, max_usd
        self.cache_path = cache_path
        self.spent_usd = 0.0  # paid in this run
        self.calls = 0  # API calls made in this run (cache hits are not calls)
        self.used_usd = 0.0  # price of every answer this run used, cached or new: the cost from scratch
        self._client = client
        self._lock = threading.Lock()
        self._cache = self._load()

    def _load(self) -> dict:
        if self.cache_path.exists() and not self.cache_path.read_bytes().endswith(b"\n"):
            with self.cache_path.open("a", encoding="utf-8", newline="\n") as f:
                f.write("\n")  # a crash left a partial line: keep the next answer on a line of its own
        return {r["key"]: r for r in read_records(self.cache_path) if r.get("stop_reason") == "end_turn"}

    @staticmethod
    def _key(model, effort, system, prompt, schema) -> str:
        blob = json.dumps([model, effort, system, prompt, schema], ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:20]

    def cached(self, system: str, prompt: str, schema: dict | None = None,
               model: str | None = None, effort: str | None = None) -> dict | None:
        """The stored answer to this exact request, or None if it was never asked."""
        return self._cache.get(self._key(model or self.model, effort or self.effort, system, prompt, schema))

    def ask(self, system: str, prompt: str, schema: dict | None = None,
            model: str | None = None, effort: str | None = None) -> dict:
        """Answer record for one request: {"text", "model", "timestamp", "cached", ...}; from the cache when possible.

        With `schema` (a JSON schema) the text is guaranteed to be JSON of that shape.
        Raises LLMError when there is no usable answer (spend cap, API failure, refusal, truncation).
        """
        model, effort = model or self.model, effort or self.effort
        key = self._key(model, effort, system, prompt, schema)
        record = self._cache.get(key)
        cached = record is not None
        if not cached:
            with self._lock:
                if self.max_usd is not None and self.spent_usd >= self.max_usd:
                    raise BudgetExceeded(f"spend cap of US$ {self.max_usd:.2f} reached")
            record = self._call(key, model, effort, system, prompt, schema)
            if record["stop_reason"] != "end_turn" or not record["text"]:
                raise LLMError(f"no complete answer (stop_reason={record['stop_reason']})")
        with self._lock:
            self.used_usd += cost_usd(record["model_requested"], record["input_tokens"], record["output_tokens"])
        return {**record, "cached": cached}

    def _call(self, key, model, effort, system, prompt, schema) -> dict:
        import anthropic  # imported here so the pure-text modules and the tests work without the SDK

        if self._client is None:
            load_dotenv()
            self._client = anthropic.Anthropic(max_retries=6)  # the SDK backs off on 429 and 5xx
        output_config = {"effort": effort}
        if schema is not None:
            output_config["format"] = {"type": "json_schema", "schema": schema}
        try:
            response = self._client.messages.create(
                model=model, max_tokens=MAX_TOKENS, system=system,
                messages=[{"role": "user", "content": prompt}], output_config=output_config)
        except anthropic.APIError as error:
            raise LLMError(f"API failure: {type(error).__name__}: {error}"[:300]) from error
        record = {
            "key": key, "model_requested": model, "model": response.model, "effort": effort,
            "system": system, "prompt": prompt, "schema": schema,
            "text": "".join(block.text for block in response.content if block.type == "text").strip(),
            "stop_reason": response.stop_reason,
            "input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens,
            "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        }
        with self._lock:  # one writer at a time; each answer is saved at once, so a crash loses nothing
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            with self.cache_path.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            self.calls += 1
            self.spent_usd += cost_usd(model, record["input_tokens"], record["output_tokens"])
            if record["stop_reason"] == "end_turn":
                self._cache[key] = record
        return record
