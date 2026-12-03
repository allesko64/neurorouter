"""Phase 16.5–16.7 — init, train CSV, feedback."""

from __future__ import annotations

import csv
from pathlib import Path

from fastapi.testclient import TestClient

from app.confidence import SampledAnswer
from app.estimator.signals import Signals
from app.logging.store import RequestStore, make_record
from app.planner import plan
from neuroroute.cli import main as cli_main
from neuroroute.openai_server import create_openai_app
from neuroroute.router import NeuroRoute
from neuroroute.train_cli import load_training_csv


BACKEND = Path(__file__).resolve().parents[1]
CONFIG = BACKEND / "config" / "neuroroute.yaml"


def test_t16_5_init_writes_config(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert cli_main(["init", "--path", "neuroroute.yaml"]) == 0
    path = tmp_path / "neuroroute.yaml"
    assert path.exists()
    text = path.read_text(encoding="utf-8")
    assert "tiers:" in text and "api_key_env:" in text
    assert cli_main(["init", "--path", "neuroroute.yaml"]) == 1  # exists
    assert cli_main(["init", "--path", "neuroroute.yaml", "--force"]) == 0


def test_t16_6_load_training_csv(tmp_path):
    path = tmp_path / "train.csv"
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["prompt", "small_correct"])
        w.writeheader()
        for i in range(10):
            w.writerow(
                {
                    "prompt": f"question number {i} about science and math?",
                    "small_correct": "yes" if i % 2 == 0 else "no",
                }
            )
    texts, labels = load_training_csv(path)
    assert len(texts) == 10
    assert set(labels) == {0, 1}


def test_t16_7_feedback_links_to_request(tmp_path):
    store = RequestStore(tmp_path / "req.sqlite3")
    rec = make_record(text="hi there", reason="test", answer="ok", route_chosen=1)
    store.insert(rec)
    fb = store.add_feedback(rec.id, "good", note="nice")
    assert fb.request_id == rec.id
    assert fb.rating == "good"
    listed = store.list_feedback(rec.id)
    assert len(listed) == 1
    store.close()


class FastProvider:
    async def sample(self, prompt, *, route, sample_index=0, query_id=None):
        return SampledAnswer(
            text="Paris",
            cost_usd=0.01,
            latency_ms=12.0,
            tokens_in=5,
            tokens_out=2,
            tier="small",
        )

    async def verify_score(self, prompt, answer, *, query_id=None, route=None):
        return 0.95, "ok", True


def test_t16_7_feedback_http(tmp_path, monkeypatch):
    def fake_route_only(text, budget=1.0, **kwargs):
        return plan(
            Signals(
                difficulty=0.02,
                domain="general",
                risk=0,
                length=len(text),
                sensitive_data=0,
                top_features=[],
            ),
            compute_budget=float(budget),
        )

    monkeypatch.setattr("app.planner.planner.route_only", fake_route_only)
    monkeypatch.setattr("app.confidence.loop.route_only", fake_route_only)

    raw = CONFIG.read_text(encoding="utf-8")
    cfg = tmp_path / "neuroroute.yaml"
    # force log into tmp
    import yaml

    data = yaml.safe_load(raw)
    data["log_path"] = str(tmp_path / "requests.sqlite3")
    cfg.write_text(yaml.safe_dump(data), encoding="utf-8")

    router = NeuroRoute.from_config(cfg)

    async def arun(prompt, budget=None, *, provider=None, query_id=None):
        return await NeuroRoute.arun(
            router,
            prompt,
            budget,
            provider=provider or FastProvider(),
            query_id=query_id,
        )

    monkeypatch.setattr(router, "arun", arun)
    app = create_openai_app(router=router)
    client = TestClient(app)

    res = client.post(
        "/v1/chat/completions",
        json={
            "model": "neuroroute",
            "messages": [{"role": "user", "content": "Capital of France?"}],
        },
    )
    assert res.status_code == 200
    request_id = res.json()["neuroroute"]["request_id"]

    fb = client.post(
        "/feedback",
        json={"request_id": request_id, "rating": "good"},
    )
    assert fb.status_code == 200
    assert fb.json()["feedback"]["rating"] == "good"
