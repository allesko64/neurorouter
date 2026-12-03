# NeuroRoute quickstart

```bash
pip install -e "./backend[server]"
cd my-project
neuroroute init
# edit neuroroute.yaml — set api_key_env names; put secrets in env vars
export GROQ_API_KEY=...
export OPENAI_API_KEY=...
neuroroute serve --config neuroroute.yaml --port 8080
```

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:8080/v1", api_key="unused")
resp = client.chat.completions.create(
    model="neuroroute-budget-0.3",
    messages=[{"role": "user", "content": "What is the capital of France?"}],
)
print(resp.choices[0].message.content)
```

Or call the Python API directly:

```python
from neuroroute import NeuroRoute

router = NeuroRoute.from_config("neuroroute.yaml")
result = router.run("What is the capital of France?", budget=0.5)
print(result.answer, result.route, result.cost, result.reason)
```
