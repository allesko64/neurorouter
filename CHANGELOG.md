# Changelog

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
