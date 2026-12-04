# neuroroute.yaml reference

Never put API key **values** in YAML — only the **env var names**.

| Key | Meaning |
|-----|---------|
| `default_budget` | Budget in `[0, 1]` when model id is plain `neuroroute` |
| `log_path` | SQLite path for request + feedback logs |
| `classifier_path` | Optional joblib from `neuroroute train` |
| `tiers.<name>.model` | `provider/model-id` (groq / openai / mistral) |
| `tiers.<name>.api_key_env` | Env var holding that provider’s key |
| `tiers.<name>.price_per_1m_*` | USD prices for cost accounting |
| `thresholds` | Difficulty bands for the planner |
| `rules` | Route policy rules (risk floor, etc.) |
| `confidence` | Escalation threshold and weights |
| `bandit` | Stretch S3 learning router (`enabled`, `epsilon`, `cost_weight`, …). Only acts when rule is `uncertain`; off = exact table behaviour |
| `NEUROROUTE_BANDIT_ENABLED` | Env override for the demo/website API (`true`/`false`). Wins over YAML `bandit.enabled` |
| `risk_keywords` | Extra risk keywords (merged unless `risk_keywords_replace: true`) |

See the starter file written by `neuroroute init`.
