# E12 — Eval report

Locked-test and development numbers are in replay on our test set; live confirmation on 100 locked queries: acc gap -0.010, cost rel +4.8%.

**Headline (locked test):** 105.1% of large-model accuracy at 81.4% of the cost (NeuroRoute acc=0.594, large=0.565, mean_cost ratio=0.814)

**Slide line:** Evaluated on samples of public benchmarks used in router research

## E12.1 Strategy table

### Locked test

| Strategy | Accuracy | Mean cost | p50 lat (ms) | p95 lat (ms) |
|---|---:|---:|---:|---:|
| always_small | 0.536 | 0.000086 | 983.9 | 1500.4 |
| always_medium | 0.572 | 0.000175 | 2193.0 | 3675.5 |
| always_large | 0.565 | 0.000580 | 950.2 | 2535.8 |
| neuroroute | 0.594 | 0.000472 | 2340.4 | 20750.0 |

### Development set

| Strategy | Accuracy | Mean cost | p50 lat (ms) | p95 lat (ms) |
|---|---:|---:|---:|---:|
| always_small | 0.804 | 0.000022 | 864.8 | 1349.2 |
| always_medium | 0.782 | 0.000046 | 2052.4 | 2526.2 |
| always_large | 0.850 | 0.000275 | 1031.3 | 1974.9 |
| neuroroute | 0.850 | 0.000173 | 4707.9 | 5397.0 |

## E12.2 Pareto

Chart: `C:\study_material\neurorouter\backend\bench\results\e12_pareto.html` (also under `frontend/public/`).

## E12.3 Per-group (NeuroRoute @ budget 1.0)

### Locked test

| Group | Accuracy |
|---|---:|
| logic | 0.889 |
| maths | 0.267 |
| code | 0.667 |
| facts | 0.167 |
| multiturn | 0.917 |

### Development set

| Group | Accuracy |
|---|---:|
| easy | 0.975 |
| risk | 0.271 |
| knowledge | 1.000 |
| math | 0.946 |
| mid | 0.963 |

## E12.4 Limits

- Route 2 is thin and weak: share 9% at budget 1.0, accuracy 0.46 when used.
- Hard maths and facts stay low on locked NeuroRoute (maths=0.27, facts=0.17).
- High-risk accuracy on the development set is only 0.27 even when the risk floor routes 100% of risk prompts to route 3.
- Raising the budget raises cost but can lower accuracy on this set because always-large underperforms on several hard groups (more route-3 is not always better).
- Long multi-turn (≥6 messages) accuracy is 0.40 (n=5), weaker than short/mid.

## E12.5 Sources

Evaluated on samples of public benchmarks used in router research:

- BIG-Bench Hard (logic)
- AIME 2024 + AIME 2025 (maths)
- HumanEval (code)
- SimpleQA (facts)
- Local multi-turn (exact-checkable)

Full provenance: `C:\study_material\neurorouter\eval\SOURCES.md`

## Live confirmation (E11)

- n=100
- Accuracy: replay 0.560 → live 0.550 (gap -0.010)
- Mean cost rel gap: +4.8%

## Files

- e9: `C:\study_material\neurorouter\backend\bench\results\e9_locked_results.json`
- e10: `C:\study_material\neurorouter\backend\bench\results\e10_router_checks.json`
- e11: `C:\study_material\neurorouter\backend\bench\results\e11_live_confirm.json`
- e12: `C:\study_material\neurorouter\backend\bench\results\e12_report.json`
- pareto_html: `C:\study_material\neurorouter\backend\bench\results\e12_pareto.html`
- dashboard_json: `C:\study_material\neurorouter\frontend\public\benchmark_results.json`

