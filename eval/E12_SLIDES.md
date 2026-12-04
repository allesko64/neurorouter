# E12 — Slide lines (numbers from bench/results)

> Evaluated on samples of public benchmarks used in router research

Sources: BIG-Bench Hard (logic); AIME 2024 + AIME 2025 (maths); HumanEval (code); SimpleQA (facts); Local multi-turn (exact-checkable)

## Headline

105.1% of large-model accuracy at 81.4% of the cost (NeuroRoute acc=0.594, large=0.565, mean_cost ratio=0.814)

## Locked test (replay)

| Strategy | Acc | Mean cost |
|---|---:|---:|
| always_small | 0.536 | 0.000086 |
| always_medium | 0.572 | 0.000175 |
| always_large | 0.565 | 0.000580 |
| neuroroute | 0.594 | 0.000472 |

## Live check

On 100 locked queries: live acc 0.550 vs replay 0.560 (gap -0.010); cost rel +4.8%.

## Limits (for slides)

- Route 2 is thin and weak: share 9% at budget 1.0, accuracy 0.46 when used.
- Hard maths and facts stay low on locked NeuroRoute (maths=0.27, facts=0.17).
- High-risk accuracy on the development set is only 0.27 even when the risk floor routes 100% of risk prompts to route 3.
- Raising the budget raises cost but can lower accuracy on this set because always-large underperforms on several hard groups (more route-3 is not always better).

## Provenance

Every number above is taken from `backend/bench/results/e12_report.json` (assembled from e9 / e10 / e11 JSON).

