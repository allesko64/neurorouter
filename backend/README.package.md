# neuroroute

Installable **NeuroRoute** core — route each AI request to the right model tier.

```bash
pip install -e ".[server]"
neuroroute init
neuroroute serve --config neuroroute.yaml --port 8080
```

```python
from neuroroute import NeuroRoute

router = NeuroRoute.from_config("neuroroute.yaml")
result = router.run("What is the capital of France?", budget=0.5)
print(result.answer, result.route, result.cost, result.confidence, result.reason)
```

### CLI

| Command | Purpose |
|---------|---------|
| `neuroroute init` | Write starter `neuroroute.yaml` |
| `neuroroute serve` | OpenAI-compatible `/v1/chat/completions` + `/feedback` |
| `neuroroute bench data.csv` | Run a CSV test set → JSONL |
| `neuroroute train data.csv` | Retrain difficulty classifier |

Docs: [`docs/package/`](../docs/package/) (quickstart, config, SDK, Docker).

Edit YAML for models / prices / `api_key_env` / thresholds / risk keywords — never put secret key values in the file.
