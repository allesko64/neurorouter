# OpenAI SDK base URL swap

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://127.0.0.1:8080/v1",  # neuroroute serve
    api_key="unused",  # NeuroRoute uses provider keys from env
)

completion = client.chat.completions.create(
    model="neuroroute",  # or neuroroute-budget-0.5
    messages=[{"role": "user", "content": "Explain gravity simply."}],
)

print(completion.choices[0].message.content)

# Routing metadata (OpenAI Python SDK 1.x):
meta = completion.model_extra.get("neuroroute") if completion.model_extra else None
# Or: completion.to_dict()["neuroroute"]
print(meta)
```

### Feedback

```bash
curl -s -X POST http://127.0.0.1:8080/feedback \
  -H 'content-type: application/json' \
  -d '{"request_id":"<id from neuroroute.request_id>","rating":"good"}'
```
