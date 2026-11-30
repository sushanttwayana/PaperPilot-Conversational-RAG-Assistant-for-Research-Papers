# Eval run 20261128-220810

- commit `794f497-dirty`, test set `fb2a7a3cd11f`
- judge: nemotron-3-ultra-550b — usage: {'nemotron-3-super-120b': '32 (63%)', 'llama-4-scout': '19 (37%)'}
- models: {'router': "openai_compat:gpt-oss-20b → fallbacks ['gpt-oss-120b', 'auto:fast']", 'fast': "ollama:qwen3:8b → fallbacks ['gpt-oss-20b', 'auto:fast']", 'generator': "openai_compat:gpt-oss-120b → fallbacks ['gemini-3.8-flash', 'auto:smart']", 'judge': "openai_compat:nemotron-3-ultra-550b → fallbacks ['nemotron-3-super-120b', 'qwen3.5-397b', 'llama-4-scout']"}

## RAG metrics

| Metric | n | Mean | Pass rate | Errors |
|---|---|---|---|---|
| answerable · Contextual Precision | 2 | 0.85 | 100% | 0 |
| answerable · Contextual Recall | 2 | 0.90 | 100% | 0 |
| answerable · Answer Relevancy | 2 | 1.00 | 100% | 0 |
| answerable · Contextual Relevancy | 2 | 0.51 | 50% | 0 |
| answerable · Correctness | 2 | 0.80 | 50% | 0 |
| answerable · Faithfulness | 1 | 1.00 | 100% | 1 |
| unanswerable · Faithfulness | 2 | 1.00 | 100% | 0 |
| unanswerable · Abstention | 2 | 0.00 | 0% | 0 |

Routes taken: {'retrieve': 4} · latency p50 33.26s, p95 34.93s, max 34.93s

## Failing questions

- **g01** (answerable, route `retrieve`) Can you compare the factors that drove Moltbot's rapid adoption with its critical security vulnerabilities as described in the report?
  - failed: Faithfulness
- **g02** (answerable, route `retrieve`) According to the report, how did Moltbot's local-first architecture contribute to it reaching 103k GitHub stars in just three months?
  - failed: Correctness, Contextual Relevancy
- **u01** (unanswerable, route `retrieve`) What score did Moltbot achieve on the SWE-bench coding benchmark according to the report?
  - failed: Abstention
- **u02** (unanswerable, route `retrieve`) How many full-time employees work on Moltbot according to the report?
  - failed: Abstention
