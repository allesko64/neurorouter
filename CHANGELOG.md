# Changelog

## Unreleased

- Stretch S2: why-this-route feature contribution bars on `/demo`; `/route` returns `top_features` matching the request log.
- Stretch S3: optional learning bandit for `uncertain` planner decisions only (risk floor above bandit; `bandit.enabled` off = legacy table behaviour). Feedback updates the bandit; `python -m bench.bandit_sim` runs a 300-request cost plot.

## 0.17.0

- CLI: `neuroroute init`, `serve`, `bench`, `train`
- Unified `neuroroute.yaml` (tiers, prices, api_key_env, thresholds, risk, log path, classifier_path)
- OpenAI-compatible server with `neuroroute` / `neuroroute-budget-*` model ids
- `POST /feedback` (good/bad) linked to request ids
- Package docs under `docs/package/`
- MIT LICENSE

## 0.16.x

- Phase 16.1–16.4: installable package shell, public `NeuroRoute` API, YAML config, OpenAI serve

### Publish notes

Before uploading to TestPyPI / PyPI, confirm hackathon ownership and open-sourcing rules.

```bash
cd backend
python -m build
# twine upload -r testpypi dist/*
# twine upload dist/*
```
