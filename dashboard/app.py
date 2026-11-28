"""The dashboard's server: a small JSON API over the generator and the datasets on disk, plus the page.

It never calls the model itself. A generation runs as `python run.py ... --events` in its own process
and writes into data/runs/<name>/; the page follows it by reading the events file that run.py appends to.
The project's dataset (data/processed/) appears as the dataset named "projeto".
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import mimetypes
import os
import re
import subprocess
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

import prompts  # noqa: E402
import run as runner  # noqa: E402  (run.py: the cost estimate)
from catalog import AREAS, ENGLISH_LEVELS, SENIORITY  # noqa: E402
from llm import CACHE, LLM, PRICES, load_dotenv  # noqa: E402
from make_specs import REFERENCE_YEAR  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"
PROJECT = ROOT / "data" / "processed"
RUNS = ROOT / "data" / "runs"
DATASET, MANIFEST, SPECS, EVENTS = ("curriculos_sinteticos.csv", "curriculos_sinteticos.validacao.json",
                                    "especificacoes_neutras.jsonl", "events.jsonl")
NAME = re.compile(r"projeto|\d{8}-\d{6}_n\d{1,4}")
PROCS: dict[str, subprocess.Popen] = {}  # generations started by this server, by dataset name
STOPPED: set[str] = set()  # generations stopped from the page

for kind, ext in (("text/javascript", ".js"), ("text/javascript", ".mjs"), ("text/css", ".css")):
    mimetypes.add_type(kind, ext)  # the Windows registry can map .js to text/plain, which breaks ES modules
load_dotenv()

app = FastAPI(title="MO850 G28 dashboard")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def revalidate(request, call_next):
    """Browsers must check page files again on each load, so an update shows without clearing the cache."""
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


# ------------------------------------------------------------------ small helpers

def folder(name: str) -> Path:
    if not NAME.fullmatch(name):
        raise HTTPException(400, f"nome de dataset inválido: {name!r}")
    path = PROJECT if name == "projeto" else RUNS / name
    if not path.is_dir():
        raise HTTPException(404, f"dataset {name} não existe")
    return path


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None


_memo: dict = {}


def memo(path: Path, load):
    """load(path), recomputed only when the file changes."""
    stamp = (path, path.stat().st_mtime_ns, path.stat().st_size) if path.exists() else (path, None, None)
    if _memo.get(path, (None,))[0] != stamp:
        _memo[path] = (stamp, load(path) if path.exists() else None)
    return _memo[path][1]


def load_pairs(path: Path) -> dict:
    """The dataset CSV as {id_base: {"M": row, "F": row}}."""
    pairs = {}
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            pairs.setdefault(row["id_base"], {})[row["versao_genero"]] = row
    return pairs


def load_specs(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        return {spec["id_especificacao"]: spec for spec in map(json.loads, filter(str.strip, f))}


def read_events(path: Path, since: int = 0) -> tuple[list[dict], int]:
    """Complete lines appended after byte `since`, and the offset to ask from next time."""
    if not path.exists():
        return [], 0
    with path.open("rb") as f:
        since = min(max(0, since), f.seek(0, os.SEEK_END))  # a new run truncated the file: start over
        f.seek(since)
        chunk = f.read()
    end = chunk.rfind(b"\n") + 1  # a line still being written waits for the next poll
    events = [json.loads(line) for line in chunk[:end].decode("utf-8").splitlines() if line.strip()]
    return events, since + end


def status(name: str, path: Path) -> str:
    proc = PROCS.get(name)
    if proc and proc.poll() is None:
        return "gerando"
    if (path / MANIFEST).exists():
        events, _ = read_events(path / EVENTS)
        if not events or events[-1]["type"] == "end":
            return "pronto"
    if not proc:
        return "interrompido"  # started before this server did: it may have been cut off
    return "parado" if name in STOPPED else "falhou"


def summary(name: str, path: Path) -> dict:
    manifest = read_json(path / MANIFEST) or {}
    settings = read_json(path / "run.json") or {}
    groups = manifest.get("groups", {})
    return {
        "name": name, "status": status(name, path), "project": name == "projeto",
        "created": manifest.get("generated_at") or settings.get("created"),
        "n_specs": manifest.get("n_specs", settings.get("n")), "model": manifest.get("model", settings.get("model")),
        "pipelines": settings.get("pipelines") or [{"llm_genero": "A", "regra_flexao": "B"}[a]
                                                    for a in manifest.get("arms", [])],
        "langs": manifest.get("langs", settings.get("langs", [])),
        "rows": manifest.get("rows"), "pairs": sum(g["pairs"] for g in groups.values()) or None,
        "accepted": sum(g["accepted"] for g in groups.values()) or None,
        "spent_usd": manifest.get("spent_usd"), "cost_from_scratch_usd": manifest.get("cost_from_scratch_usd"),
        "groups": groups, "problems": manifest.get("problems_found", {}),
        "path": path.relative_to(ROOT).as_posix(),
        "files": {kind: (path / file).stat().st_size for kind, file in FILES.items() if (path / file).exists()},
    }


def spec_id(id_base: str) -> str:
    return id_base.rsplit("_", 2)[0]  # esp_0001_pt_regra -> esp_0001


# ------------------------------------------------------------------ diagrams

@app.get("/api/diagrams")
def diagrams():
    """The PDF report's pipeline diagrams (reports/make_report.py), generation part only: one source for both."""
    sys.path.insert(0, str(ROOT / "reports"))
    import make_report
    model = (read_json(PROJECT / MANIFEST) or {}).get("model", "claude-haiku-5-5")
    short = make_report.short_model(model)
    return {"overview": make_report.overview(), "A": make_report.pipeline_a(short, analysis=False),
            "B": make_report.pipeline_b(short, analysis=False)}


# ------------------------------------------------------------------ H1 results

H1 = {"divisao": "h1_split.py", "neutralizacao": "h1_neutralize.py", "vetorizacao": "h1_vectorize.py",
      "classificacao": "h1_classify.py", "juiz": "h1_judge.py",
      "agrupamento": "h1_cluster.py"}


@app.get("/api/h1/{name}")
def h1_result(name: str):
    """A result file of the H1 analysis (data/processed/h1/<name>.json), written by its script in src/."""
    if name not in H1:
        raise HTTPException(400, f"resultado desconhecido: {name}")
    data = read_json(PROJECT / "h1" / f"{name}.json")
    if data is None:
        raise HTTPException(404, f"ainda não calculado: rode python src/{H1[name]}")
    return data


@app.get("/api/h1-busca")
def h1_search():
    """Summary of the wide model search (experiments/h1_search): best single-CV and paired results per language."""
    out = {}
    for lang in ("en", "pt"):
        path = ROOT / "experiments" / "h1_search" / "results" / f"search_{lang}.jsonl"
        if not path.exists():
            raise HTTPException(404, "ainda não calculado: rode python experiments/h1_search/h1_search.py search")
        rows = [r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if r.get("version") == "neutral"]
        single, paired = [r for r in rows if r["mode"] == "single"], [r for r in rows if r["mode"] == "paired"]
        best_s, best_p = max(single, key=lambda r: r["acc"]), max(paired, key=lambda r: r["pair_acc"])
        accs = sorted(r["acc"] for r in single)
        out[lang] = {"configs": len(rows), "single": {"name": best_s["name"], "family": best_s["family"], "acc": best_s["acc"],
                                                      "sd": best_s["acc_sd_rep"], "auc": best_s["auc"]},
                     "median": accs[len(accs) // 2],
                     "paired": {"name": best_p["name"], "acc": best_p["pair_acc"], "sd": best_p["pair_acc_sd_rep"]}}
    return out


# ------------------------------------------------------------------ H2 results

H2 = {"vagas": "h2_jobs.py", "avaliacao": "h2_evaluate.py", "avaliacao_piloto": "h2_evaluate.py --limit 5"}


@app.get("/api/h2/{name}")
def h2_result(name: str):
    """A result file of the H2 analysis (data/processed/h2/<name>.json), written by its script in src/."""
    if name not in H2:
        raise HTTPException(400, f"resultado desconhecido: {name}")
    data = read_json(PROJECT / "h2" / f"{name}.json")
    if data is None:
        raise HTTPException(404, f"ainda não calculado: rode python src/{H2[name]}")
    return data


# ------------------------------------------------------------------ status, key, estimate

def key_source() -> str | None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    return "dashboard" if os.environ.get("_KEY_FROM_DASHBOARD") else "ambiente ou .env"


@app.get("/api/status")
def get_status():
    running = next((name for name, proc in PROCS.items() if proc.poll() is None), None)
    return {"key": key_source(), "models": list(PRICES), "running": running,
            "defaults": {"model": "claude-haiku-5-5", "seed": 2026, "max_usd": 5.0, "workers": 8}}


class Key(BaseModel):
    key: str
    save: bool = False


@app.post("/api/key")
def set_key(body: Key):
    key = body.key.strip()
    if not key.startswith("sk-ant-") or len(key) < 20 or any(c.isspace() for c in key):
        raise HTTPException(400, "isso não parece uma chave da Anthropic (começa com sk-ant-)")
    os.environ["ANTHROPIC_API_KEY"], os.environ["_KEY_FROM_DASHBOARD"] = key, "1"
    if body.save:
        with (ROOT / ".env").open("a", encoding="utf-8") as f:
            f.write(f"ANTHROPIC_API_KEY={key}\n")
    return {"key": key_source(), "saved": body.save}


class Settings(BaseModel):
    n: int = Field(ge=1, le=2000)
    pipelines: list[str] = ["A", "B"]
    langs: list[str] = ["en", "pt"]
    model: str = "claude-haiku-5-5"
    seed: int = 2026
    max_usd: float = Field(5.0, gt=0, le=50)
    workers: int = Field(8, ge=1, le=32)

    def validated(self) -> "Settings":
        if not self.pipelines or set(self.pipelines) - {"A", "B"}:
            raise HTTPException(400, "escolha os pipelines entre A e B")
        if not self.langs or set(self.langs) - {"en", "pt"}:
            raise HTTPException(400, "escolha os idiomas entre en e pt")
        if self.model not in PRICES:
            raise HTTPException(400, f"modelo desconhecido: {self.model}")
        self.pipelines, self.langs = sorted(set(self.pipelines)), [l for l in ("en", "pt") if l in self.langs]
        return self


_clients: dict[str, tuple] = {}


def _llm(model: str) -> LLM:
    """An LLM client used only to look answers up in the cache; reloaded when the cache file changes."""
    stamp = CACHE.stat().st_mtime_ns if CACHE.exists() else None
    if _clients.get(model, (None,))[0] != stamp:
        _clients[model] = (stamp, LLM(model))
    return _clients[model][1]


@app.post("/api/estimate")
def estimate(body: Settings):
    s = body.validated()
    arms = [runner.PIPELINES[p] for p in s.pipelines]
    todo, usd = runner.estimate(_llm(s.model), s.model, runner.make_specs(s.n, s.seed), s.langs, arms)
    pairs = s.n * len(s.langs) * len(arms)
    return {"pairs": pairs, "cvs": 2 * pairs, "cached": pairs - todo, "todo": todo, "usd": round(usd, 4)}


# ------------------------------------------------------------------ generations

def launch(name: str, path: Path, s: Settings) -> None:
    cmd = [sys.executable, str(ROOT / "run.py"), "--n", str(s.n), "--pipelines", *s.pipelines, "--langs", *s.langs,
           "--model", s.model, "--seed", str(s.seed), "--max-usd", str(s.max_usd), "--workers", str(s.workers),
           "--out-dir", str(path), "--events", str(path / EVENTS), "--yes"]
    STOPPED.discard(name)
    log = (path / "log.txt").open("w", encoding="utf-8")
    PROCS[name] = subprocess.Popen(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                   env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"},
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def refuse_if_busy() -> None:
    if any(proc.poll() is None for proc in PROCS.values()):
        raise HTTPException(409, "já há uma geração em andamento")


@app.post("/api/runs")
def start_run(body: Settings):
    s = body.validated()
    refuse_if_busy()
    arms = [runner.PIPELINES[p] for p in s.pipelines]
    todo, _ = runner.estimate(_llm(s.model), s.model, runner.make_specs(s.n, s.seed), s.langs, arms)
    if todo and not os.environ.get("ANTHROPIC_API_KEY"):
        raise HTTPException(400, "falta a chave da API: há pares que não estão em cache")
    name = f"{dt.datetime.now():%Y%m%d-%H%M%S}_n{s.n}"
    path = RUNS / name
    path.mkdir(parents=True)
    (path / "run.json").write_text(json.dumps({**s.model_dump(), "created": dt.datetime.now().isoformat(
        timespec="seconds")}, indent=1), encoding="utf-8")
    launch(name, path, s)
    return {"name": name}


@app.post("/api/runs/{name}/resume")
def resume_run(name: str):
    path = folder(name)
    settings = read_json(path / "run.json")
    if not settings:
        raise HTTPException(400, "só gerações feitas pelo painel podem ser retomadas")
    refuse_if_busy()
    launch(name, path, Settings(**{k: v for k, v in settings.items() if k in Settings.model_fields}).validated())
    return {"name": name}


@app.post("/api/runs/{name}/stop")
def stop_run(name: str):
    proc = PROCS.get(name)
    if not proc or proc.poll() is not None:
        raise HTTPException(409, "essa geração não está rodando")
    STOPPED.add(name)
    proc.terminate()
    proc.wait(10)
    return {"name": name, "status": "parado"}


@app.get("/api/runs/{name}/events")
def run_events(name: str, since: int = 0):
    path = folder(name)
    events, offset = read_events(path / EVENTS, since)
    tail = (path / "log.txt").read_text(encoding="utf-8", errors="replace")[-1500:] if (path / "log.txt").exists() else ""
    return {"events": events, "next": offset, "status": status(name, path), "log": tail}


# ------------------------------------------------------------------ datasets

@app.get("/api/datasets")
def list_datasets():
    paths = [("projeto", PROJECT)] + [(p.name, p) for p in sorted(RUNS.glob("*"), reverse=True)
                                      if p.is_dir() and NAME.fullmatch(p.name)]
    return [summary(name, path) for name, path in paths if path.is_dir()]


@app.get("/api/datasets/{name}")
def get_dataset(name: str):
    path = folder(name)
    info = summary(name, path)
    manifest = memo(path / MANIFEST, lambda p: json.loads(p.read_text(encoding="utf-8"))) or {}
    specs = memo(path / SPECS, load_specs) or {}
    pairs = memo(path / DATASET, load_pairs) or {}
    rows = []
    for entry in manifest.get("pairs", []):
        spec = specs.get(spec_id(entry["id_base"]), {})
        texts = pairs.get(entry["id_base"], {})
        rows.append({"id": entry["id_base"], "arm": entry["arm"], "lang": entry["lang"], "accepted": entry["accepted"],
                     "attempts": max(entry["attempts"].values()), "area": spec.get("area"),
                     "senioridade": spec.get("senioridade"),
                     "words": int(texts["M"]["n_palavras"]) if "M" in texts else None,
                     "problems": sorted({code for trail in entry["problems"].values() for attempt in trail
                                         for code, _ in attempt})})
    by_arm = {}  # problems found over all drafts, per pipeline (the manifest only has the total)
    for entry in manifest.get("pairs", []):
        counts = by_arm.setdefault(entry["arm"], {})
        for trail in entry["problems"].values():
            for attempt in trail:
                for code, _ in attempt:
                    counts[code] = counts.get(code, 0) + 1
    by_arm = {arm: dict(sorted(c.items(), key=lambda kv: -kv[1])) for arm, c in by_arm.items()}
    return {**info, "list": rows, "problems_by_arm": by_arm}


FILES = {"csv": DATASET, "specs": SPECS, "manifest": MANIFEST}


@app.get("/api/datasets/{name}/file/{kind}")
def download(name: str, kind: str):
    """One of the dataset's files, as a download named after the dataset."""
    if kind not in FILES:
        raise HTTPException(400, f"arquivo desconhecido: {kind}")
    path = folder(name) / FILES[kind]
    if not path.exists():
        raise HTTPException(404, f"{FILES[kind]} não existe neste dataset")
    return FileResponse(path, filename=f"{'' if name == 'projeto' else name + '_'}{FILES[kind]}")


@app.get("/api/datasets/{name}/pairs/{id_base}")
def get_pair(name: str, id_base: str):
    path = folder(name)
    if not re.fullmatch(r"esp_\d{4,5}_(en|pt)_(llm|regra)", id_base):
        raise HTTPException(400, "id de par inválido")
    spec = (memo(path / SPECS, load_specs) or {}).get(spec_id(id_base))
    if spec is None:
        raise HTTPException(404, "especificação não encontrada")
    lang, arm = id_base.split("_")[2], "llm_genero" if id_base.endswith("_llm") else "regra_flexao"
    manifest = memo(path / MANIFEST, lambda p: json.loads(p.read_text(encoding="utf-8"))) or {}
    entry = next((e for e in manifest.get("pairs", []) if e["id_base"] == id_base), None)
    rows = (memo(path / DATASET, load_pairs) or {}).get(id_base, {})
    texts = {g: row["texto"] for g, row in rows.items()}
    base = rows["M"]["texto_base_slots"] if "M" in rows else ""
    if entry is None:  # still generating: take it from the events
        done = [e for e in read_events(path / EVENTS)[0] if e["type"] == "pair_done" and e["id_base"] == id_base]
        if done:
            entry, texts, base = done[-1], done[-1]["texts"], done[-1]["base"]
    genders = "MF" if arm == "llm_genero" else [None]
    level, area = SENIORITY[spec["senioridade"]], AREAS[spec["area"]]
    return {"id": id_base, "arm": arm, "lang": lang, "spec": spec, "entry": entry, "texts": texts, "base": base,
            "prompts": {g or "base": prompts.build_prompt(spec, lang, arm, g) for g in genders},
            "system": prompts.SYSTEM[lang],
            # the prompt in its four parts, so the page can show which part carries the gender
            "parts": {g or "base": {"task": prompts.TASK[lang],
                                    "how": prompts.GENDER_LINE[(lang, g)] if g else prompts.SLOT_RULES[lang],
                                    "label": {"en": "Candidate features:", "pt": "Características:"}[lang],
                                    "facts": prompts.render_spec(spec, lang), "rules": prompts.RULES[lang]}
                      for g in genders},
            # where each field of the spec was drawn from (src/catalog.py, src/make_specs.py)
            "catalog": {"years": level["years"], "jobs": level["jobs"], "words": level["words"],
                        "skills": area["skills"], "certs": area["certs"], "english": list(ENGLISH_LEVELS),
                        "n_areas": len(AREAS), "n_levels": len(SENIORITY), "reference_year": REFERENCE_YEAR}}
