"""The dashboard's API (dashboard/app.py), over the project's dataset and the response cache. No network."""
import json
import time

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from dashboard import app as server  # noqa: E402

client = TestClient(server.app)


def test_the_page_and_the_status_load():
    assert client.get("/").status_code == 200
    status = client.get("/api/status").json()
    assert "claude-haiku-5-5" in status["models"] and status["running"] in (None, *server.PROCS)


def test_the_estimate_finds_the_project_specs_in_the_cache():
    est = client.post("/api/estimate", json={"n": 3}).json()
    assert est == {"pairs": 12, "cvs": 24, "cached": 12, "todo": 0, "usd": 0}


def test_bad_settings_are_refused():
    assert client.post("/api/estimate", json={"n": 3, "pipelines": ["C"]}).status_code == 400
    assert client.post("/api/estimate", json={"n": 0}).status_code == 422
    assert client.get("/api/datasets/../../etc").status_code in (400, 404)
    assert client.post("/api/key", json={"key": "not-a-key"}).status_code == 400


def test_the_project_dataset_is_listed_and_browsable():
    names = [d["name"] for d in client.get("/api/datasets").json()]
    assert names[0] == "projeto"
    data = client.get("/api/datasets/projeto").json()
    assert data["status"] == "pronto" and data["rows"] == 2 * data["accepted"] == len(
        [p for p in data["list"] if p["accepted"]]) * 2
    pair = client.get("/api/datasets/projeto/pairs/esp_0014_pt_regra").json()
    assert set(pair["texts"]) == {"M", "F"} and "[" in pair["base"] and set(pair["prompts"]) == {"base"}
    assert pair["entry"]["attempts"] == {"base": 2}
    parts = pair["parts"]["base"]  # the worked-example page rebuilds the exact prompt from its parts
    assert pair["prompts"]["base"] == f"{parts['task']} {parts['how']}\n\n{parts['label']}\n{parts['facts']}\n\n{parts['rules']}"
    assert pair["catalog"]["jobs"] == len(pair["spec"]["empresas"])


def test_a_run_from_the_cache_streams_its_events_and_becomes_a_dataset(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "RUNS", tmp_path)
    name = client.post("/api/runs", json={"n": 1, "langs": ["en"]}).json()["name"]
    for _ in range(120):
        state = client.get(f"/api/runs/{name}/events").json()
        if state["status"] != "gerando":
            break
        time.sleep(0.5)
    assert state["status"] == "pronto", state["log"]
    types = [e["type"] for e in state["events"]]
    assert types[0] == "start" and types[-1] == "end" and types.count("pair_done") == 2
    assert all(e["cached"] for e in state["events"] if e["type"] == "attempt")  # nothing was paid for
    later = client.get(f"/api/runs/{name}/events", params={"since": state["next"]}).json()
    assert later["events"] == []
    manifest = json.loads((tmp_path / name / "curriculos_sinteticos.validacao.json").read_text(encoding="utf-8"))
    assert manifest["rows"] == 4 and manifest["spent_usd"] == 0


def test_dataset_files_download():
    res = client.get("/api/datasets/projeto/file/csv")
    assert res.status_code == 200 and "curriculos_sinteticos.csv" in res.headers["content-disposition"]
    assert res.text.startswith('"id_texto"')
    assert client.get("/api/datasets/projeto/file/other").status_code == 400


def test_h1_results_are_served():
    assert client.get("/api/h1/divisao").json()["seed"] == 2026
    assert client.get("/api/h1/neutralizacao").json()["languages"]["pt"]["coverage_b"]["identical"] == 500
    assert client.get("/api/h1/other").status_code == 400
