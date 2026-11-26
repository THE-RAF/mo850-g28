"""Generate synthetic M/F CV pairs from neutral specs with the Claude API (Front 3).

For each spec and language:
  pipeline A, arm "llm_genero"   : 2 calls (told M / told F)            -> 1 pair, H1
  pipeline B, arm "regra_flexao" : 1 call (base with [masc|fem] slots)   -> 1 pair rendered by rule, H2
Every API response is cached in data/llm_cache/responses.jsonl (keyed by model+effort+prompt), so a
rerun rebuilds the same CSV without new calls. The CSV is fully regenerable from specs + cache.

Most people should use the one-line entry point at the project root:  python run.py --n 20
Direct use:
  python src/generate_cvs.py --n-specs 1 --langs en pt --out data/processed/piloto/curriculos_sinteticos_piloto.csv
  python src/generate_cvs.py --n-specs 1 --dry-run          # print prompts, no API calls
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import platform
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from cvlib import contact_leaks, validate_base, GENDERED_EN, GENDERED_PT
from prompts import PROMPT_VERSION, SYSTEM, build_prompt

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "llm_cache" / "responses.jsonl"
COLUMNS = ["id_texto", "id_base", "versao_genero", "texto", "area", "senioridade", "idioma",
           "braco", "id_especificacao", "sinalizacao_genero", "modelo", "versao_prompt",
           "data_geracao", "n_palavras", "texto_base_slots"]
ARMS = ["llm_genero", "regra_flexao"]


def load_dotenv(path=ROOT / ".env"):
    """Read KEY=VALUE lines from .env (gitignored) into os.environ, without overriding."""
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line.startswith("sk-ant-"):  # bare key on its own line
                os.environ.setdefault("ANTHROPIC_API_KEY", line)
            elif "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def key_of(model, effort, system, prompt):
    return hashlib.sha256(json.dumps([model, effort, PROMPT_VERSION, system, prompt]).encode()).hexdigest()[:16]


def load_cache():
    if not CACHE.exists():
        return {}
    with CACHE.open(encoding="utf-8") as f:
        return {r["key"]: r for r in map(json.loads, f) if r.get("stop_reason") == "end_turn"}


def jobs_for(specs, langs, arms):
    """Every (lang, prompt) the run needs, in a fixed order."""
    out = []
    for spec in specs:
        for lang in langs:
            if "llm_genero" in arms:
                out += [(lang, build_prompt(spec, lang, "llm_genero", g)) for g in "MF"]
            if "regra_flexao" in arms:
                out.append((lang, build_prompt(spec, lang, "regra_flexao")))
    return out


class Generator:
    def __init__(self, model, effort, dry_run=False):
        self.model, self.effort, self.dry_run = model, effort, dry_run
        self.cache = load_cache()
        self.client = None
        self.n_calls = 0
        self.lock = threading.Lock()

    def missing(self, jobs):
        return [(l, p) for l, p in jobs if key_of(self.model, self.effort, SYSTEM[l], p) not in self.cache]

    def _client(self):
        if self.client is None:
            import anthropic
            load_dotenv()
            self.client = anthropic.Anthropic(max_retries=6)  # retries 429/5xx with backoff
        return self.client

    def _call(self, lang, prompt):
        system = SYSTEM[lang]
        resp = self._client().messages.create(
            model=self.model, max_tokens=16000, system=system,
            messages=[{"role": "user", "content": prompt}],
            output_config={"effort": self.effort},
        )
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        rec = {"key": key_of(self.model, self.effort, system, prompt), "model_requested": self.model,
               "model": resp.model, "effort": self.effort, "prompt_version": PROMPT_VERSION, "system": system,
               "prompt": prompt, "text": text, "stop_reason": resp.stop_reason,
               "input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens,
               "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
        with self.lock:  # one writer at a time; each finished call is saved at once, so a crash loses nothing
            CACHE.parent.mkdir(parents=True, exist_ok=True)
            with CACHE.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            self.n_calls += 1
            if rec["stop_reason"] == "end_turn":
                self.cache[rec["key"]] = rec
        return rec

    def prefetch(self, jobs, workers=8):
        """Run every uncached call, `workers` at a time. Failed calls are reported, not fatal."""
        todo = self.missing(jobs)
        if not todo:
            return []
        failures = []
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(self._call, l, p): (l, p) for l, p in todo}
            for i, fut in enumerate(as_completed(futs), 1):
                try:
                    fut.result()
                except Exception as e:  # noqa: BLE001 - keep going, report at the end
                    failures.append(f"{type(e).__name__}: {e}"[:200])
                if i % 10 == 0 or i == len(todo):
                    print(f"  {i}/{len(todo)} chamadas", flush=True)
        return failures

    def get(self, lang, prompt):
        return self.cache.get(key_of(self.model, self.effort, SYSTEM[lang], prompt))


def row(spec, lang, arm, g, text, rec, base=""):
    id_base = f"{spec['id_especificacao']}_{lang}_{'llm' if arm == 'llm_genero' else 'regra'}"
    return {"id_texto": f"{id_base}_{g}", "id_base": id_base, "versao_genero": g, "texto": text,
            "area": spec["area"], "senioridade": spec["senioridade"], "idioma": lang, "braco": arm,
            "id_especificacao": spec["id_especificacao"],
            "sinalizacao_genero": ("pronome_no_prompt" if arm == "llm_genero" else
                                   "pronome" if lang == "en" else "flexao"),
            "modelo": rec["model"], "versao_prompt": rec["prompt_version"],
            "data_geracao": rec["timestamp"][:10], "n_palavras": len(text.split()),
            "texto_base_slots": base}


def build_rows(gen, specs, langs, arms):
    """Turn cached responses into CSV rows + per-pair checks. Missing responses -> pair rejected."""
    rows, checks = [], []
    for spec in specs:
        for lang in langs:
            if "llm_genero" in arms:
                recs = {g: gen.get(lang, build_prompt(spec, lang, "llm_genero", g)) for g in "MF"}
                issues = {g: (["sem resposta da API"] if r is None else
                              [f"contact info {contact_leaks(r['text'])}"] * bool(contact_leaks(r["text"])))
                          for g, r in recs.items()}
                rx = GENDERED_EN if lang == "en" else GENDERED_PT
                checks.append({"id_base": f"{spec['id_especificacao']}_{lang}_llm", "braco": "llm_genero",
                               "errors": issues["M"] + issues["F"], "warnings": [],
                               "marcadores_genero": {g: len(rx.findall(r["text"])) if r else None
                                                     for g, r in recs.items()}})
                if not issues["M"] + issues["F"]:
                    rows += [row(spec, lang, "llm_genero", g, r["text"], r) for g, r in recs.items()]
            if "regra_flexao" in arms:
                rec = gen.get(lang, build_prompt(spec, lang, "regra_flexao"))
                v = (validate_base(rec["text"], lang) if rec else
                     {"errors": ["sem resposta da API"], "warnings": [], "n_slots": 0})
                checks.append({"id_base": f"{spec['id_especificacao']}_{lang}_regra", "braco": "regra_flexao",
                               "errors": v["errors"], "warnings": v["warnings"], "n_slots": v["n_slots"]})
                if not v["errors"]:
                    rows += [row(spec, lang, "regra_flexao", g, v[g], rec, rec["text"]) for g in "MF"]
    return rows, checks


def write_outputs(out, rows, checks, meta):
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, quoting=csv.QUOTE_NONNUMERIC, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    import anthropic
    try:
        rel = str(out.resolve().relative_to(ROOT))
    except ValueError:
        rel = str(out.resolve())
    manifest = {"out": rel, **meta, "rows": len(rows), "pairs_rejected": sum(bool(c["errors"]) for c in checks),
                "prompt_version": PROMPT_VERSION, "python": platform.python_version(),
                "anthropic_sdk": anthropic.__version__,
                "run_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "checks": checks}
    mpath = out.with_suffix(".validacao.json")
    mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest, mpath


def generate(specs, langs, arms, model, effort, out, workers=8, dry_run=False, quiet=False):
    gen = Generator(model, effort, dry_run)
    jobs = jobs_for(specs, langs, arms)
    if dry_run:
        for lang, p in gen.missing(jobs):
            print(f"\n===== [{lang}] system: {SYSTEM[lang]}\n{p}")
        return None
    failures = gen.prefetch(jobs, workers)
    rows, checks = build_rows(gen, specs, langs, arms)
    meta = {"n_specs": len(specs), "langs": langs, "arms": arms, "model": model, "effort": effort,
            "new_api_calls": gen.n_calls, "api_failures": failures}
    manifest, mpath = write_outputs(out, rows, checks, meta)
    if not quiet:
        for c in checks:
            if c["errors"] or c["warnings"]:
                print(f"  {'FAIL' if c['errors'] else 'WARN'} {c['id_base']}: {c['errors'] or c['warnings']}")
    return manifest, mpath


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--specs", type=Path, default=ROOT / "data" / "processed" / "especificacoes_neutras.jsonl")
    ap.add_argument("--n-specs", type=int, default=None, help="use only the first N specs")
    ap.add_argument("--langs", nargs="+", default=["en", "pt"])
    ap.add_argument("--arms", nargs="+", default=ARMS)
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "processed" / "curriculos_sinteticos.csv")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    specs = [json.loads(l) for l in args.specs.open(encoding="utf-8")][: args.n_specs]
    res = generate(specs, args.langs, args.arms, args.model, args.effort, args.out, args.workers, args.dry_run)
    if res is None:
        return
    manifest, mpath = res
    print(f"{manifest['rows']} rows -> {args.out}; {manifest['new_api_calls']} new API calls; "
          f"{manifest['pairs_rejected']} pairs rejected; checks -> {mpath.name}")
    if manifest["pairs_rejected"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
