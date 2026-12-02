"""E12 — final report, Pareto, slides, dashboard feed (no new API calls)."""

from __future__ import annotations

import asyncio
import json
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
BACKEND = REPO / "backend"
RESULTS = BACKEND / "bench" / "results"
FRONTEND_PUBLIC = REPO / "frontend" / "public"

for p in (str(REPO), str(BACKEND)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.confidence.bank import RecordedBank  # noqa: E402
from bench.phase11 import render_pareto_html  # noqa: E402
from bench.replay import replay_rows, run_to_trial  # noqa: E402
from bench.runner import summarize  # noqa: E402
from eval.e9_locked_replay import apply_frozen, eval_to_query_rows, load_frozen  # noqa: E402
from eval.split import load_rows  # noqa: E402

E9 = RESULTS / "e9_locked_results.json"
E10 = RESULTS / "e10_router_checks.json"
E11 = RESULTS / "e11_live_confirm.json"
OUT_JSON = RESULTS / "e12_report.json"
OUT_PARETO = RESULTS / "e12_pareto.html"
OUT_REPORT = ROOT / "E12_REPORT.md"
OUT_SLIDES = ROOT / "E12_SLIDES.md"
DASH_JSON = FRONTEND_PUBLIC / "benchmark_results.json"
DASH_HTML = FRONTEND_PUBLIC / "index.html"
SOURCES = ROOT / "SOURCES.md"


def _round_table(t: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in t.items():
        if isinstance(v, float):
            out[k] = v
        elif isinstance(v, dict):
            out[k] = _round_table(v)
        else:
            out[k] = v
    return out


async def locked_neuro_per_group() -> dict[str, float]:
    conf = apply_frozen(load_frozen())
    split = json.loads((ROOT / "split.json").read_text(encoding="utf-8"))
    locked = set(split["locked_test_ids"])
    eval_rows = [r for r in load_rows() if r.query_id in locked]
    qrows = eval_to_query_rows(eval_rows)
    bank = RecordedBank.load(
        BACKEND / "bench" / "recorded" / "eval_tiers.jsonl",
        BACKEND / "bench" / "recorded" / "eval_extras.jsonl",
    )
    replayed = await replay_rows(
        qrows,
        bank=bank,
        budget=1.0,
        threshold=conf.threshold,
        config=conf,
        strategy_name="neuroroute_e12_groups",
    )
    rows_by_id = {r.id: r for r in qrows}
    eval_by = {r.query_id: r for r in eval_rows}
    trials = []
    for run in replayed.runs:
        t = run_to_trial(run, rows_by_id[str(run.query_id)], bank)
        t.group = eval_by[str(run.query_id)].group
        trials.append(t)
    return summarize("nr", trials, rows_by_id).per_group_accuracy


def build_payload(
    e9: dict[str, Any],
    e10: dict[str, Any],
    e11: dict[str, Any],
    locked_groups: dict[str, float],
) -> dict[str, Any]:
    locked = e9["locked_test"]
    dev = e9["development_set"]
    dev_neuro_g = next(
        d["summary"]["per_group_accuracy"]
        for d in dev["neuroroute_details"]
        if d["budget"] == 1.0
    )

    main_table = {
        "locked_test": locked["table"],
        "development_set": dev["table"],
    }

    per_group = {
        "locked_test_neuroroute": {
            "logic": locked_groups.get("logic"),
            "maths": locked_groups.get("maths"),
            "code": locked_groups.get("code"),
            "facts": locked_groups.get("facts"),
            "multiturn": locked_groups.get("multiturn"),
        },
        "development_set_neuroroute": {
            "easy": dev_neuro_g.get("easy"),
            "risk": dev_neuro_g.get("high_risk"),
            "knowledge": dev_neuro_g.get("knowledge"),
            "math": dev_neuro_g.get("math"),
            "mid": dev_neuro_g.get("mid"),
        },
        "baselines_locked": {
            name: e9["locked_test"]["baselines"][name]["per_group_accuracy"]
            for name in ("always_small", "always_medium", "always_large")
        },
    }

    limits = [
        {
            "id": "route2_thin",
            "text": (
                f"Route 2 is thin and weak: share "
                f"{e10['routes']['route_share_budget_1']['2']:.0%} at budget 1.0, "
                f"accuracy {e10['routes']['accuracy_per_route']['2']:.2f} when used."
            ),
        },
        {
            "id": "hard_maths_facts",
            "text": (
                f"Hard maths and facts stay low on locked NeuroRoute "
                f"(maths={locked_groups.get('maths', 0):.2f}, "
                f"facts={locked_groups.get('facts', 0):.2f})."
            ),
        },
        {
            "id": "high_risk",
            "text": (
                f"High-risk accuracy on the development set is only "
                f"{dev_neuro_g.get('high_risk', 0):.2f} even when the risk floor "
                f"routes 100% of risk prompts to route 3."
            ),
        },
        {
            "id": "budget_vs_accuracy",
            "text": (
                "Raising the budget raises cost but can lower accuracy on this set "
                "because always-large underperforms on several hard groups "
                "(more route-3 is not always better)."
            ),
        },
        {
            "id": "long_multiturn",
            "text": (
                f"Long multi-turn (≥6 messages) accuracy is "
                f"{e10['multiturn']['long_>=6']['accuracy']:.2f} "
                f"(n={e10['multiturn']['long_>=6']['n']}), weaker than short/mid."
            ),
        },
    ]

    slide_line = (
        "Evaluated on samples of public benchmarks used in router research"
    )
    sources = [
        "BIG-Bench Hard (logic)",
        "AIME 2024 + AIME 2025 (maths)",
        "HumanEval (code)",
        "SimpleQA (facts)",
        "Local multi-turn (exact-checkable)",
    ]

    live = {
        "n": e11["sample"]["n"],
        "replay_accuracy": e11["compare"]["accuracy"]["replay"],
        "live_accuracy": e11["compare"]["accuracy"]["live"],
        "accuracy_gap": e11["compare"]["accuracy"]["gap"],
        "replay_mean_cost": e11["compare"]["mean_cost"]["replay"],
        "live_mean_cost": e11["compare"]["mean_cost"]["live"],
        "cost_rel_gap": e11["compare"]["mean_cost"]["rel_gap"],
        "te11_1": e11["compare"]["pass_te11_1"],
        "te11_2": e11["compare"]["pass_te11_2"],
    }

    headline = locked["headline"]
    pareto = locked["pareto"]

    return {
        "frozen_version": e9["frozen_version"],
        "disclaimer": (
            "Locked-test and development numbers are in replay on our test set; "
            f"live confirmation on {live['n']} locked queries: "
            f"acc gap {live['accuracy_gap']:+.3f}, cost rel {live['cost_rel_gap']:+.1%}."
        ),
        "slide_line": slide_line,
        "sources": sources,
        "sources_file": str(SOURCES),
        "headline": headline,
        "main_table": main_table,
        "per_group": per_group,
        "pareto": pareto,
        "pareto_dominance": locked["pareto_dominance"],
        "budget_curve": e10["budget_dial"]["budgets"],
        "routes": e10["routes"],
        "optimality": e10["optimality"],
        "multiturn": e10["multiturn"],
        "risk_floor": {
            "risk_route_rate": e10["risk_floor"]["risk_route_rate"],
            "false_alarm_rate": e10["risk_floor"]["false_alarm_rate"],
        },
        "live_confirmation": live,
        "limits": limits,
        "result_files": {
            "e9": str(E9),
            "e10": str(E10),
            "e11": str(E11),
            "e12": str(OUT_JSON),
            "pareto_html": str(OUT_PARETO),
            "dashboard_json": str(DASH_JSON),
        },
    }


def write_report(payload: dict[str, Any]) -> None:
    mt = payload["main_table"]
    lines = [
        "# E12 — Eval report",
        "",
        payload["disclaimer"],
        "",
        f"**Headline (locked test):** {payload['headline']}",
        "",
        f"**Slide line:** {payload['slide_line']}",
        "",
        "## E12.1 Strategy table",
        "",
    ]
    for split_name, label in (
        ("locked_test", "Locked test"),
        ("development_set", "Development set"),
    ):
        lines += [
            f"### {label}",
            "",
            "| Strategy | Accuracy | Mean cost | p50 lat (ms) | p95 lat (ms) |",
            "|---|---:|---:|---:|---:|",
        ]
        for key in ("always_small", "always_medium", "always_large", "neuroroute"):
            t = mt[split_name][key]
            lines.append(
                f"| {key} | {t['accuracy']:.3f} | {t['mean_cost']:.6f} | "
                f"{t['p50_latency_ms']:.1f} | {t['p95_latency_ms']:.1f} |"
            )
        lines.append("")

    lines += [
        "## E12.2 Pareto",
        "",
        f"Chart: `{OUT_PARETO}` (also under `frontend/public/`).",
        "",
        "## E12.3 Per-group (NeuroRoute @ budget 1.0)",
        "",
        "### Locked test",
        "",
        "| Group | Accuracy |",
        "|---|---:|",
    ]
    for g, v in payload["per_group"]["locked_test_neuroroute"].items():
        lines.append(f"| {g} | {float(v):.3f} |")
    lines += [
        "",
        "### Development set",
        "",
        "| Group | Accuracy |",
        "|---|---:|",
    ]
    for g, v in payload["per_group"]["development_set_neuroroute"].items():
        if v is None:
            continue
        lines.append(f"| {g} | {float(v):.3f} |")

    lines += ["", "## E12.4 Limits", ""]
    for lim in payload["limits"]:
        lines.append(f"- {lim['text']}")

    lines += [
        "",
        "## E12.5 Sources",
        "",
        f"{payload['slide_line']}:",
        "",
    ]
    for s in payload["sources"]:
        lines.append(f"- {s}")
    lines += [
        "",
        f"Full provenance: `{SOURCES}`",
        "",
        "## Live confirmation (E11)",
        "",
        f"- n={payload['live_confirmation']['n']}",
        f"- Accuracy: replay {payload['live_confirmation']['replay_accuracy']:.3f} → "
        f"live {payload['live_confirmation']['live_accuracy']:.3f} "
        f"(gap {payload['live_confirmation']['accuracy_gap']:+.3f})",
        f"- Mean cost rel gap: {payload['live_confirmation']['cost_rel_gap']:+.1%}",
        "",
        "## Files",
        "",
    ]
    for k, v in payload["result_files"].items():
        lines.append(f"- {k}: `{v}`")
    lines.append("")
    OUT_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_slides(payload: dict[str, Any]) -> None:
    lt = payload["main_table"]["locked_test"]
    live = payload["live_confirmation"]
    lines = [
        "# E12 — Slide lines (numbers from bench/results)",
        "",
        f"> {payload['slide_line']}",
        "",
        "Sources: " + "; ".join(payload["sources"]),
        "",
        "## Headline",
        "",
        payload["headline"],
        "",
        "## Locked test (replay)",
        "",
        "| Strategy | Acc | Mean cost |",
        "|---|---:|---:|",
    ]
    for key in ("always_small", "always_medium", "always_large", "neuroroute"):
        t = lt[key]
        lines.append(f"| {key} | {t['accuracy']:.3f} | {t['mean_cost']:.6f} |")
    lines += [
        "",
        "## Live check",
        "",
        f"On {live['n']} locked queries: live acc {live['live_accuracy']:.3f} "
        f"vs replay {live['replay_accuracy']:.3f} "
        f"(gap {live['accuracy_gap']:+.3f}); cost rel {live['cost_rel_gap']:+.1%}.",
        "",
        "## Limits (for slides)",
        "",
    ]
    for lim in payload["limits"][:4]:
        lines.append(f"- {lim['text']}")
    lines += [
        "",
        "## Provenance",
        "",
        "Every number above is taken from `backend/bench/results/e12_report.json` "
        "(assembled from e9 / e10 / e11 JSON).",
        "",
    ]
    OUT_SLIDES.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_dashboard(payload: dict[str, Any]) -> None:
    """Static feed: JSON + HTML that loads it with fetch (no model APIs)."""
    FRONTEND_PUBLIC.mkdir(parents=True, exist_ok=True)
    dash = {
        "title": "NeuroRoute eval dashboard",
        "frozen_version": payload["frozen_version"],
        "disclaimer": payload["disclaimer"],
        "slide_line": payload["slide_line"],
        "sources": payload["sources"],
        "headline": payload["headline"],
        "n_locked": 138,
        "n_live": payload["live_confirmation"]["n"],
        "strategies": {
            "locked_test": payload["main_table"]["locked_test"],
            "development_set": payload["main_table"]["development_set"],
        },
        "pareto": payload["pareto"],
        "pareto_dominance": payload["pareto_dominance"],
        "per_group": payload["per_group"],
        "budget_curve": payload["budget_curve"],
        "routes": {
            "share": payload["routes"]["route_share_budget_1"],
            "accuracy_per_route": payload["routes"]["accuracy_per_route"],
            "overhead_ms": payload["routes"]["overhead_ms"],
        },
        "optimality": payload["optimality"],
        "multiturn": payload["multiturn"],
        "risk_floor": payload["risk_floor"],
        "live_confirmation": payload["live_confirmation"],
        "limits": [x["text"] for x in payload["limits"]],
        "api_calls_required": False,
    }
    DASH_JSON.write_text(json.dumps(dash, indent=2) + "\n", encoding="utf-8")

    html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>NeuroRoute eval dashboard</title>
  <style>
    :root { --ink:#15202b; --muted:#52606d; --line:#d9e2ec; --bg:#f7fafc; --card:#fff; --accent:#0b6e4f; }
    body { margin:0; font-family:"IBM Plex Sans",Segoe UI,sans-serif; color:var(--ink); background:
      radial-gradient(circle at 10% 0%, #e6fffa 0, transparent 40%),
      radial-gradient(circle at 90% 10%, #ebf8ff 0, transparent 35%),
      var(--bg); }
    main { max-width:960px; margin:0 auto; padding:32px 20px 64px; }
    h1 { font-size:1.75rem; margin:0 0 8px; letter-spacing:-0.02em; }
    h2 { font-size:1.1rem; margin:28px 0 10px; }
    .sub { color:var(--muted); max-width:42rem; line-height:1.45; }
    .badge { display:inline-block; font-size:0.75rem; border:1px solid var(--line); padding:2px 8px; margin-bottom:12px; }
    table { width:100%; border-collapse:collapse; background:var(--card); }
    th, td { border-bottom:1px solid var(--line); padding:8px 10px; text-align:left; font-size:0.92rem; }
    th { color:var(--muted); font-weight:600; }
    td.num, th.num { text-align:right; font-variant-numeric:tabular-nums; }
    ul { margin:0; padding-left:1.1rem; }
    li { margin:6px 0; color:var(--ink); }
    .grid { display:grid; grid-template-columns:1fr 1fr; gap:16px; }
    @media (max-width:720px){ .grid { grid-template-columns:1fr; } }
    .panel { background:var(--card); border:1px solid var(--line); padding:14px 16px; }
    .err { color:#9b2c2c; }
    iframe { width:100%; height:400px; border:1px solid var(--line); background:#fff; }
  </style>
</head>
<body>
<main>
  <div class="badge" id="badge">loading…</div>
  <h1>NeuroRoute</h1>
  <p class="sub" id="headline"></p>
  <p class="sub" id="disclaimer"></p>

  <h2>Locked test</h2>
  <table id="locked-table"><thead></thead><tbody></tbody></table>

  <h2>Development set</h2>
  <table id="dev-table"><thead></thead><tbody></tbody></table>

  <h2>Pareto</h2>
  <iframe src="e12_pareto.html" title="Pareto chart"></iframe>

  <div class="grid">
    <div class="panel">
      <h2 style="margin-top:0">Per-group (locked)</h2>
      <table id="group-table"><thead></thead><tbody></tbody></table>
    </div>
    <div class="panel">
      <h2 style="margin-top:0">Live confirmation</h2>
      <div id="live"></div>
    </div>
  </div>

  <h2>Limits</h2>
  <ul id="limits"></ul>

  <h2>Sources</h2>
  <p class="sub" id="slide-line"></p>
  <ul id="sources"></ul>
</main>
<script>
async function load() {
  const badge = document.getElementById('badge');
  try {
    const res = await fetch('benchmark_results.json', { cache: 'no-store' });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const d = await res.json();
    badge.textContent = (d.api_calls_required === false ? 'offline · no model APIs' : 'check feed')
      + ' · ' + (d.frozen_version || '');
    document.getElementById('headline').textContent = d.headline || '';
    document.getElementById('disclaimer').textContent = d.disclaimer || '';
    document.getElementById('slide-line').textContent = d.slide_line || '';
    fillStrategy('locked-table', d.strategies && d.strategies.locked_test);
    fillStrategy('dev-table', d.strategies && d.strategies.development_set);
    fillGroups(d.per_group && d.per_group.locked_test_neuroroute);
    const live = d.live_confirmation || {};
    document.getElementById('live').innerHTML =
      '<p>n=' + (live.n||'') + '</p>' +
      '<p>acc replay ' + fmt(live.replay_accuracy) + ' → live ' + fmt(live.live_accuracy) +
      ' (gap ' + signed(live.accuracy_gap) + ')</p>' +
      '<p>cost rel gap ' + pct(live.cost_rel_gap) + '</p>';
    const lim = document.getElementById('limits');
    lim.innerHTML = '';
    (d.limits || []).forEach(t => {
      const li = document.createElement('li');
      li.textContent = t;
      lim.appendChild(li);
    });
    const src = document.getElementById('sources');
    src.innerHTML = '';
    (d.sources || []).forEach(t => {
      const li = document.createElement('li');
      li.textContent = t;
      src.appendChild(li);
    });
  } catch (e) {
    badge.className = 'badge err';
    badge.textContent = 'failed to load local JSON: ' + e;
  }
}
function fmt(x){ return (x==null||x!==x) ? '—' : Number(x).toFixed(3); }
function signed(x){ return (x==null||x!==x) ? '—' : ((x>=0?'+':'')+Number(x).toFixed(3)); }
function pct(x){ return (x==null||x!==x) ? '—' : ((x>=0?'+':'')+(100*Number(x)).toFixed(1)+'%'); }
function fillStrategy(id, table) {
  const el = document.getElementById(id);
  const head = el.querySelector('thead');
  const body = el.querySelector('tbody');
  head.innerHTML = '<tr><th>Strategy</th><th class="num">Acc</th><th class="num">Mean cost</th><th class="num">p50 ms</th><th class="num">p95 ms</th></tr>';
  body.innerHTML = '';
  const order = ['always_small','always_medium','always_large','neuroroute'];
  order.forEach(k => {
    const t = (table||{})[k]; if (!t) return;
    const tr = document.createElement('tr');
    tr.innerHTML = '<td>'+k+'</td>' +
      '<td class="num">'+fmt(t.accuracy)+'</td>' +
      '<td class="num">'+Number(t.mean_cost).toExponential(2)+'</td>' +
      '<td class="num">'+Number(t.p50_latency_ms).toFixed(1)+'</td>' +
      '<td class="num">'+Number(t.p95_latency_ms).toFixed(1)+'</td>';
    body.appendChild(tr);
  });
}
function fillGroups(g) {
  const el = document.getElementById('group-table');
  el.querySelector('thead').innerHTML = '<tr><th>Group</th><th class="num">Acc</th></tr>';
  const body = el.querySelector('tbody');
  body.innerHTML = '';
  Object.keys(g||{}).forEach(k => {
    const tr = document.createElement('tr');
    tr.innerHTML = '<td>'+k+'</td><td class="num">'+fmt(g[k])+'</td>';
    body.appendChild(tr);
  });
}
load();
</script>
</body>
</html>
"""
    DASH_HTML.write_text(html, encoding="utf-8")


def write_tests_note(payload: dict[str, Any]) -> None:
    # Ensure slides numbers ⊆ e12 json (TE12.1 checked in pytest)
    pass


async def amain() -> int:
    e9 = json.loads(E9.read_text(encoding="utf-8"))
    e10 = json.loads(E10.read_text(encoding="utf-8"))
    e11 = json.loads(E11.read_text(encoding="utf-8"))
    locked_groups = await locked_neuro_per_group()
    payload = build_payload(e9, e10, e11, locked_groups)

    RESULTS.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    render_pareto_html(payload["pareto"], OUT_PARETO)
    # include medium in chart already via e9 pareto
    write_report(payload)
    write_slides(payload)
    write_dashboard(payload)
    # copy pareto next to dashboard
    shutil.copy2(OUT_PARETO, FRONTEND_PUBLIC / "e12_pareto.html")
    # also keep a results copy of dashboard json
    shutil.copy2(DASH_JSON, RESULTS / "benchmark_results.json")

    print("wrote", OUT_JSON)
    print("wrote", OUT_REPORT)
    print("wrote", OUT_SLIDES)
    print("wrote", DASH_JSON)
    print("wrote", DASH_HTML)
    print("limits", len(payload["limits"]))
    return 0


def main() -> int:
    return asyncio.run(amain())


if __name__ == "__main__":
    raise SystemExit(main())
