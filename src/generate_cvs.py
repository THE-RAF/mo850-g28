"""The two generation pipelines and the dataset they produce.

Pipeline A (arm "llm_genero"):   the model writes one CV told "man" and one told "woman".
Pipeline B (arm "regra_flexao"): the model writes one base with [masc|fem] slots; a rule renders M and F.

Every text goes through write -> check -> fix. When a check fails, the model gets its own draft back
with the list of problems and rewrites it, for at most MAX_ATTEMPTS drafts. In pipeline B the checks
end with an LLM review of the two rendered versions and of the slots, because whether a Portuguese
word refers to the candidate depends on the sentence, not on a word list. A pair enters the dataset
only if every check passed; the manifest records what happened to each pair.
"""
from __future__ import annotations

import csv
import datetime as dt
import importlib.metadata
import json
import platform
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import prompts
from cvlib import (SLOT, Problem, check_base, check_cv, collapse_identical_slots, existing_slots, is_gender_pair,
                   render, words_outside_slots)
from llm import LLM, LLMError

MAX_ATTEMPTS = 4  # drafts per text: the first one plus three corrections
REVIEW_EFFORT = "medium"  # measured with src/audit_reviewer.py: "low" misses more leaks, "high" adds nothing
ARMS = ("llm_genero", "regra_flexao")  # pipeline A, pipeline B
COLUMNS = ["id_texto", "id_base", "versao_genero", "texto", "area", "senioridade", "idioma", "braco",
           "id_especificacao", "sinalizacao_genero", "modelo", "versao_prompt", "data_geracao", "n_palavras",
           "n_marcadores", "tentativas", "texto_base_slots"]


@dataclass
class Draft:
    """One text after write -> check -> fix: accepted (`text` set) or not, with what each attempt got wrong."""
    text: str | None = None
    trail: list[list[Problem]] = field(default_factory=list)  # problems per attempt; [] = that draft passed
    record: dict | None = None  # API record of the last answer (model, timestamp)
    error: str | None = None  # set when the API gave no answer (spend cap, failure, refusal)


def clean(text: str) -> str:
    """Normalise whitespace: no trailing spaces, never two blank lines in a row."""
    lines = []
    for line in text.replace("\r\n", "\n").strip().split("\n"):
        line = line.rstrip()
        if line or (lines and lines[-1]):
            lines.append(line)
    return "\n".join(lines)


class Generator:
    """Runs the pipelines with one LLM client. `review_model`/`review_effort` configure pipeline B's reviewer.

    `on_event`, if given, is called with a dict at each step, from the worker threads, so a caller can
    follow the run live: "pair_start", one "attempt" per draft (with its problems) and "pair_done".
    """

    def __init__(self, llm: LLM, review_model: str | None = None, review_effort: str = REVIEW_EFFORT,
                 on_event=None):
        self.llm, self.review_model, self.review_effort = llm, review_model, review_effort
        self.on_event = on_event or (lambda event: None)

    # -------------------------------------------------------------- write -> check -> fix

    def write(self, lang: str, task: str, check, tidy=clean, tag: tuple[str, str] = ("", "")) -> Draft:
        """Ask for a text, check it and ask for corrections until it passes or attempts run out.

        `tag` = (pair id, text name) only labels the "attempt" events.
        """
        draft, prompt = Draft(), task
        try:
            for attempt in range(1, MAX_ATTEMPTS + 1):
                draft.record = self.llm.ask(prompts.SYSTEM[lang], prompt)
                text = tidy(draft.record["text"])
                problems = check(text)
                draft.trail.append(problems)
                self.on_event({"type": "attempt", "pair": tag[0], "text": tag[1], "attempt": attempt,
                               "problems": [list(problem) for problem in problems],
                               "cached": draft.record.get("cached", False)})
                if not problems:
                    draft.text = text
                    break
                prompt = prompts.fix_prompt(lang, task, text, problems, last=attempt == MAX_ATTEMPTS - 1)
        except LLMError as error:
            draft.error = str(error)
        return draft

    # -------------------------------------------------------------- LLM review of a pipeline B base

    def review(self, base: str, lang: str) -> list[Problem]:
        """Review a base that passed the deterministic checks: two leak readings and one slot audit."""
        missed = list(dict.fromkeys(self.leaks(base, lang, "F") + self.leaks(base, lang, "M")))
        wrong = self.wrong_slots(base, lang)
        return ([Problem("missed", ", ".join(missed))] if missed else []) + \
               ([Problem("wrong_slot", ", ".join(wrong))] if wrong else [])

    def leaks(self, base: str, lang: str, gender: str) -> list[str]:
        """Words about the candidate left in the wrong gender in the `gender` version (e.g. masculine words in F).

        A finding is kept only if the reviewer's correction is the other gender form of the same word
        and the word really is outside the slots; that discards hallucinations and plain nouns.
        """
        found = self._ask(lang, prompts.leak_prompt(lang, gender, render(base, gender)), prompts.LEAK_SCHEMA)
        forms = [(item["word"], item["correct"]) if gender == "F" else (item["correct"], item["word"])
                 for item in found]  # (masculine, feminine)
        words = [item["word"] for item, (masc, fem) in zip(found, forms) if is_gender_pair(masc, fem, lang)]
        return words_outside_slots(words, base)

    def wrong_slots(self, base: str, lang: str) -> list[str]:
        """Slots that are not about the candidate (they agree with another noun or describe other people)."""
        return existing_slots(self._ask(lang, prompts.audit_prompt(lang, base), prompts.AUDIT_SCHEMA), base)

    def _ask(self, lang: str, prompt: str, schema: dict) -> list:
        """One reviewer question; the answer is the JSON object {"items": [...]}."""
        record = self.llm.ask(prompts.REVIEW_SYSTEM[lang], prompt, schema=schema,
                              model=self.review_model, effort=self.review_effort)
        try:
            return json.loads(record["text"])["items"]
        except (ValueError, KeyError, TypeError) as error:
            raise LLMError(f"reviewer answer is not the expected JSON: {record['text'][:80]!r}") from error

    # -------------------------------------------------------------- the two pipelines

    def pair_a(self, spec: dict, lang: str) -> tuple[list[dict], dict]:
        """Pipeline A: two CVs written by the model, whose prompts differ only in the gender sentence."""
        drafts = {gender: self.write(lang, prompts.build_prompt(spec, lang, "llm_genero", gender),
                                     lambda text: check_cv(text, spec, lang),
                                     tag=(_pair_id(spec, lang, "llm_genero"), gender))
                  for gender in "MF"}
        accepted = all(draft.text for draft in drafts.values())
        rows = [_row(spec, lang, "llm_genero", gender, draft.text, draft)
                for gender, draft in drafts.items()] if accepted else []
        return rows, _entry(spec, lang, "llm_genero", accepted, drafts)

    def pair_b(self, spec: dict, lang: str) -> tuple[list[dict], dict]:
        """Pipeline B: one base written by the model, then M and F rendered from it by rule."""
        def check(base: str) -> list[Problem]:
            return check_base(base, spec, lang) or self.review(base, lang)  # review only what is otherwise valid

        draft = self.write(lang, prompts.build_prompt(spec, lang, "regra_flexao"), check,
                           tidy=lambda text: collapse_identical_slots(clean(text)),
                           tag=(_pair_id(spec, lang, "regra_flexao"), "base"))
        rows = [_row(spec, lang, "regra_flexao", gender, render(draft.text, gender), draft, base=draft.text)
                for gender in "MF"] if draft.text else []
        return rows, _entry(spec, lang, "regra_flexao", bool(draft.text), {"base": draft})

    def run(self, specs: list[dict], langs: list[str], arms: list[str], workers: int = 8,
            progress=print) -> tuple[list[dict], list[dict]]:
        """Generate every (spec, language, arm) pair in parallel; return the CSV rows and the manifest entries."""
        jobs = [(spec, lang, arm) for spec in specs for lang in langs for arm in arms]

        def run_pair(job):
            spec, lang, arm = job
            self.on_event({"type": "pair_start", "pair": _pair_id(spec, lang, arm), "arm": arm, "lang": lang,
                           "area": spec["area"], "senioridade": spec["senioridade"]})
            pair_rows, entry = (self.pair_a if arm == "llm_genero" else self.pair_b)(spec, lang)
            self.on_event({"type": "pair_done", **entry, "area": spec["area"], "senioridade": spec["senioridade"],
                           "texts": {row["versao_genero"]: row["texto"] for row in pair_rows},
                           "base": pair_rows[0]["texto_base_slots"] if pair_rows else "",
                           "spent_usd": round(self.llm.spent_usd, 4), "calls": getattr(self.llm, "calls", 0)})
            return pair_rows, entry

        rows, entries = [], []
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for done, (pair_rows, entry) in enumerate(pool.map(run_pair, jobs), 1):  # results keep the job order
                rows += pair_rows
                entries.append(entry)
                if done % 50 == 0 or done == len(jobs):
                    progress(f"  {done}/{len(jobs)} pares | {sum(e['accepted'] for e in entries)} aceitos | "
                             f"US$ {self.llm.spent_usd:.2f}")
        return rows, entries


# ------------------------------------------------------------------ rows, manifest, files

def _pair_id(spec: dict, lang: str, arm: str) -> str:
    return f"{spec['id_especificacao']}_{lang}_{'llm' if arm == 'llm_genero' else 'regra'}"


def _row(spec: dict, lang: str, arm: str, gender: str, text: str, draft: Draft, base: str = "") -> dict:
    id_base = _pair_id(spec, lang, arm)
    signal = "genero_no_prompt" if arm == "llm_genero" else ("pronome" if lang == "en" else "flexao")
    return {
        "id_texto": f"{id_base}_{gender}", "id_base": id_base, "versao_genero": gender, "texto": text,
        "area": spec["area"], "senioridade": spec["senioridade"], "idioma": lang, "braco": arm,
        "id_especificacao": spec["id_especificacao"], "sinalizacao_genero": signal,
        "modelo": draft.record["model"], "versao_prompt": prompts.PROMPT_VERSION,
        "data_geracao": draft.record["timestamp"][:10], "n_palavras": len(text.split()),
        "n_marcadores": len(SLOT.findall(base)) if base else "", "tentativas": len(draft.trail),
        "texto_base_slots": base,
    }


def _entry(spec: dict, lang: str, arm: str, accepted: bool, drafts: dict[str, Draft]) -> dict:
    """Manifest entry of one pair: accepted or not, and the problems found at each attempt of each text."""
    return {
        "id_base": _pair_id(spec, lang, arm), "arm": arm, "lang": lang, "accepted": accepted,
        "attempts": {name: len(draft.trail) for name, draft in drafts.items()},
        "problems": {name: [[list(problem) for problem in attempt] for attempt in draft.trail]
                     for name, draft in drafts.items() if any(draft.trail)},
        "errors": {name: draft.error for name, draft in drafts.items() if draft.error},
    }


def summarize(rows: list[dict], entries: list[dict]) -> dict:
    """Counts for the manifest: pairs per arm and language, problems by code, and pipeline B's slot lexicon."""
    groups = {}
    for entry in entries:
        group = groups.setdefault(f"{entry['arm']}/{entry['lang']}",
                                  {"pairs": 0, "accepted": 0, "first_try": 0, "fixed": 0, "rejected": 0})
        first_try = entry["accepted"] and max(entry["attempts"].values()) == 1
        group["pairs"] += 1
        group["accepted"] += entry["accepted"]
        group["first_try"] += first_try
        group["fixed"] += entry["accepted"] and not first_try
        group["rejected"] += not entry["accepted"]
    problems = Counter(code for entry in entries for trail in entry["problems"].values()
                       for attempt in trail for code, _ in attempt)
    slots = {}
    for row in rows:
        if row["texto_base_slots"] and row["versao_genero"] == "M":
            slots.setdefault(row["idioma"], Counter()).update(
                f"{masc.casefold()}|{fem.casefold()}" for masc, fem in SLOT.findall(row["texto_base_slots"]))
    return {"groups": groups, "problems_found": dict(problems.most_common()),
            "slot_pairs": {lang: dict(counter.most_common()) for lang, counter in slots.items()}}


def write_dataset(out: Path, rows: list[dict], entries: list[dict], settings: dict) -> Path:
    """Write the CSV and, next to it, the manifest (<name>.validacao.json). Returns the manifest path."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, quoting=csv.QUOTE_NONNUMERIC, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    try:  # read the installed version without importing the SDK, which can take a minute in some environments
        sdk_version = importlib.metadata.version("anthropic")
    except importlib.metadata.PackageNotFoundError:
        sdk_version = None
    manifest = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        **settings, "prompt_version": prompts.PROMPT_VERSION, "max_attempts": MAX_ATTEMPTS,
        "python": platform.python_version(), "anthropic_sdk": sdk_version,
        "rows": len(rows), **summarize(rows, entries), "pairs": entries,
    }
    manifest_path = out.with_suffix(".validacao.json")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return manifest_path
