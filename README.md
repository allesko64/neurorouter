# NEURO · NeuroRoute

**The right model. Every request.**

NeuroRoute is an intelligent **LLM traffic controller**. For every prompt it estimates difficulty and risk, picks a route (small · medium+RAG · large+verifier), checks confidence, escalates only when needed, and returns a full explanation of *why* that route won — with cost and latency logged on every hop.

> **Pitch:** Close to big-model accuracy at a fraction of the cost — and it **never under-routes a risky question**.

SNH'26 · AI Track · Challenge AI-02 · Solo entry

---

## Use as a Python package

> **For judges:** the PyPI project [`neuroroute`](https://pypi.org/project/neuroroute/) is **this** NEURO / NeuroRoute codebase (SNH'26 · AI Track · Challenge AI-02 · solo entry). It is **not** an unrelated third-party package — I built and published it from this repo (`pip install "neuroroute[server]"` installs *this* router). Source: [github.com/allesko64/neurorouter](https://github.com/allesko64/neurorouter).

Install it, use **your** API keys (never ours), and route locally or via an OpenAI-compatible server.

```bash
pip install "neuroroute[server]"
neuroroute init
# edit neuroroute.yaml → set models / prices / api_key_env names
# put secrets in env vars, e.g. GROQ_API_KEY, OPENAI_API_KEY
neuroroute serve --config neuroroute.yaml --port 8080
```

```python
from neuroroute import NeuroRoute

router = NeuroRoute.from_config("neuroroute.yaml")
result = router.run("What is the capital of France?", budget=0.5)
print(result.answer, result.route, result.cost, result.reason)
```

Or point the official OpenAI SDK at the server (only change the base URL):

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:8080/v1", api_key="unused")
client.chat.completions.create(
    model="neuroroute-budget-0.3",
    messages=[{"role": "user", "content": "Explain gravity simply."}],
)
```

| CLI | What it does |
|---|---|
| `neuroroute init` | Starter `neuroroute.yaml` |
| `neuroroute serve` | OpenAI-compatible `/v1/chat/completions` + `/feedback` |
| `neuroroute bench data.csv` | Run your own test set |
| `neuroroute train data.csv` | Retrain the difficulty classifier |

### Learning bandit (stretch S3)

The YAML decision table stays primary. An optional **epsilon-greedy bandit** only runs when the planner matches rule **`uncertain`** (difficulty in the unsure band). It picks between the base route and one step up using reward ≈ quality − cost. **Risk floor stays above the bandit** — risk-flagged prompts always stay on Route 3. Turn it on in config:

```yaml
bandit:
  enabled: true
  cost_weight: 0.5
  epsilon: 0.12
```

`bandit.enabled: false` (or omit) = exact legacy table behaviour. Feedback via `POST /feedback` updates the bandit when the original rule was `uncertain`. Sim + cost plot: `python -m bench.bandit_sim`.

**Embeddings:** the router uses a lightweight **fastembed** ONNX build of MiniLM (`all-MiniLM-L6-v2`), not full PyTorch `sentence-transformers`. Chat models (small / medium / large) are whatever you set in YAML.

**PyPI (this project):** https://pypi.org/project/neuroroute/ · Full docs: [`docs/package/QUICKSTART.md`](docs/package/QUICKSTART.md) · [config](docs/package/CONFIG.md) · [OpenAI SDK](docs/package/OPENAI_SDK.md) · [Docker](docs/package/DOCKER.md)

---

## Numbers that matter

Locked evaluation on public-benchmark samples (BBH · AIME · HumanEval · SimpleQA) plus local multi-turn. Same models for every strategy — NeuroRoute only chooses the route.

| Metric | Result |
|---|---|
| **Accuracy vs always-large** | **105.1%** (0.594 vs 0.565) |
| **Cost vs always-large** | **81.4%** of the spend |
| **Risk floor** | **100%** of risk-flagged prompts stay on Route 3 at budgets 0.0 / 0.5 / 1.0 |
| **Router overhead** | **p50 ≈ 19 ms · p99 ≈ 42 ms** |
| **Live confirmation** | 100 locked queries: accuracy within **1 pt** of replay; cost within **~5%** |
| **Route mix** | ~43% Route 1 · ~9% Route 2 · ~48% Route 3 |
| **Oracle-tier match** | ~63% locked · ~86% development set |

Dev-set soft accuracy matches always-large (**85%**) at **~63%** of large cost. Logic/math hard accuracy: NeuroRoute **88.9%** vs always-large **69.4%**.

Frozen results: `frontend/public/benchmark_results.json` (also under `backend/bench/results/`).

---

## Why this exists

Always calling the largest model is wasteful. Always calling the smallest model is unsafe. Commercial routers optimize for cost; few put a **hard risk floor** and **per-request explainability** in the product story.

NeuroRoute is built for:

- **Safe routing** — medical / legal / finance language cannot be under-routed by a budget slider
- **Explainable decisions** — matched YAML rule + signals on every response
- **Learning when unsure** — optional bandit only adjusts `uncertain` decisions; risk floor never yields
- **Measurable tradeoffs** — replayable benchmarks, Pareto curve, live confirmation
- **Demo-ready UX** — landing + interactive `/demo` with live DAG executor
- **Installable package** — published by this solo entry as [`neuroroute` on PyPI](https://pypi.org/project/neuroroute/)

---

## System architecture

```mermaid
flowchart TB
  subgraph Client
    UI["Next.js · NEURO landing + /demo"]
  end

  subgraph API["FastAPI"]
    Route["POST /route"]
    Stream["WS · SSE /route/stream"]
    Metrics["GET /metrics"]
    Bench["GET /benchmark/results"]
  end

  subgraph Core["Router core · no web imports"]
    Est["Complexity estimator\nembeddings + logistic regression\n+ risk / sensitive patterns"]
    Plan["Decision table · YAML\npriority rules · fail-safe up"]
    DAG["Async DAG executor\nsmall · retrieve · medium · large · verifier"]
    Conf["Confidence\nself-consistency + verifier"]
    Esc["Escalation · max 2 · early stop"]
  end

  subgraph Models["Model tiers · LiteLLM"]
    S["Small · Groq"]
    M["Medium · Mistral"]
    L["Large · OpenAI"]
    V["Verifier · Mistral"]
  end

  subgraph Data
    RAG["RAG · Neon pgvector / in-memory"]
    Log["SQLite request log"]
    Rec["Recorded tiers · JSONL replay"]
  end

  UI --> Route
  UI --> Stream
  UI --> Metrics
  UI --> Bench
  Route --> Est --> Plan --> DAG
  DAG --> Conf --> Esc
  Esc -.->|up one route| DAG
  DAG --> S & M & L & V
  DAG --> RAG
  Route --> Log
  Bench --> Rec
```

### Request path

```mermaid
sequenceDiagram
  participant U as User / Demo
  participant A as FastAPI
  participant E as Estimator
  participant P as Planner
  participant D as DAG
  participant C as Confidence

  U->>A: text + compute_budget
  A->>E: extract signals
  E-->>A: difficulty · risk · domain · …
  A->>P: signals + budget
  P-->>A: route · rule · reason · graph
  A->>D: execute nodes
  D-->>A: answer + node events
  A->>C: agreement + verifier
  alt confidence low
    C-->>D: escalate one tier
  else confidence high
    C-->>A: early stop
  end
  A-->>U: answer · route · cost · latency · why
```

### Three routes

| Route | When | Pipeline |
|---|---|---|
| **1 · Small** | Easy, low risk | Small model (+ self-consistency samples) |
| **2 · Medium** | Mid difficulty / knowledge | Retrieve (RAG) → medium model |
| **3 · Large** | Hard **or risk-flagged** | Large model → verifier |

**Risk floor:** the risk rule has top priority in the decision table. Budget can never pull a risk-flagged prompt below Route 3. **Fail-safe:** classifier errors, missing signals, or uncertain difficulty → route **up**, never down.

---

## Product surface

| Surface | What you get |
|---|---|
| **Landing** | Hero film, locked eval charts, how-it-works pipeline, capabilities, CTA |
| **`/demo`** | Animated request box, budget slider, presets, live DAG rail, answer + why panels |
| **API** | Sync route, streaming node events, metrics, frozen benchmark JSON |
| **Replay lab** | Record tiers once → tune thresholds and draw Pareto with **zero** extra API spend |

---

## Tech stack

| Layer | Choices |
|---|---|
| **Frontend** | Next.js 16 · React 19 · TypeScript · Tailwind CSS 4 · Motion · Three.js (hero) · @xyflow · custom chart kit · shadcn/Base UI |
| **Backend** | Python 3.11 · FastAPI · Uvicorn · Pydantic · asyncio · WebSockets / SSE |
| **Routing brain** | sentence-transformers · scikit-learn · YAML decision table · joblib artifacts |
| **Models** | LiteLLM → Groq (small) · Mistral (medium / verifier) · OpenAI (large) |
| **RAG** | Neon Postgres + pgvector · in-memory backend for local/tests |
| **Persistence** | SQLite request store · JSONL tier recordings · frozen benchmark JSON |
| **Ops** | Docker · docker compose · CORS for local Next |

Core estimator / planner / executor / confidence stay free of FastAPI imports so the brain can ship later as a plain package.

---

## Quick start

### 1. Environment

```bash
cp .env.example .env
# GROQ_API_KEY, MISTRAL_API_KEY, OPENAI_API_KEY
# optional: DATABASE_URL + RAG_BACKEND=pgvector
```

### 2. Backend

```bash
cd backend
python -m venv .venv
# Windows Git Bash: source .venv/Scripts/activate
# macOS/Linux:     source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.api.main:app --reload --port 8000
```

Or:

```bash
docker compose up --build
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
# http://localhost:3000        landing
# http://localhost:3000/demo   interactive demo
```

### Smoke the API

```bash
curl -s localhost:8000/health
curl -s -X POST localhost:8000/route \
  -H 'content-type: application/json' \
  -d '{"text":"What is the capital of France?","budget":1.0}'
curl -s localhost:8000/benchmark/results | head
```

---

## API map

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness |
| `POST` | `/route` | Sync route + answer (`text`, `budget`) |
| `POST` | `/feedback` | Rate a prior request (`request_id`, `good`/`bad`) |
| `WS` / `POST` | `/route/stream` | Live node events for the DAG UI |
| `GET` | `/metrics` | Aggregate cost / latency / route share |
| `GET` | `/benchmark/results` | Frozen eval dashboard JSON |
| `POST` | `/benchmark/run` | Small live demo benchmark stream |

Typical `/route` payload fields: `answer`, `route`, `cost`, `latency`, `confidence`, `rule`, `reason`, `escalations`, `nodes`, `edges`, `overhead_ms`.

---

## Benchmark & reproducibility

Philosophy: **record once, replay many.**

1. Call small / medium / large (and extras) once per query → `bench/recorded/`
2. Train the difficulty classifier on the **train split only**
3. Replay for thresholds, budget curves, Pareto — no API calls
4. Live-confirm a sample of the locked set

```bash
cd backend && source .venv/Scripts/activate
python -m app.estimator.train
python -m bench.risk_floor
python -m bench.phase11
```

Sources (samples): BIG-Bench Hard · AIME 2024/25 · HumanEval · SimpleQA · local multi-turn.

---

## Repo layout

```
neurorouter/
├── Plan.md                 # full build plan & phase checklist
├── README.md
├── docker-compose.yml
├── backend/                # FastAPI + router core + bench
│   ├── app/                # estimator · planner · dag · confidence · rag · api
│   ├── bench/              # recording · replay · risk floor · phase runners
│   ├── config/             # tiers · decision table YAML
│   └── tests/
└── frontend/               # Next.js NEURO site
    ├── src/app/            # / and /demo
    ├── src/components/     # hero · evaluations · pipeline · demo workbench
    └── public/             # frozen benchmark_results.json
```

---

## Differentiators (vs “just another cost router”)

1. **Risk floor with proof** — 100% risk→Route 3 across budgets, measured not claimed  
2. **Explainability by default** — rule name + signals + overhead on every response  
3. **Fail-safe up** — uncertainty and failures escalate, never silently cheapen  
4. **Replay science** — locked numbers you can regenerate without burning quota  
5. **Judge-facing UX** — live DAG, why-panel, and marketing page that show the system, not JSON dumps  
