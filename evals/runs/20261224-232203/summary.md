# Eval run 20261224-232203

- commit `c665337-dirty`, test set `bfba9152bcd3`
- judge: moonshotai.kimi-k2.5 — usage: {'moonshotai.kimi-k2.5': '33 (100%)'}
- models: {'router': "bedrock:openai.gpt-oss-20b → fallbacks ['bedrock:openai.gpt-oss-120b']", 'fast': "ollama:qwen3:8b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'generator': "bedrock:openai.gpt-oss-120b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'judge': 'bedrock:moonshotai.kimi-k2.5 [flex]'}
- Bedrock cost of this run (estimate): $0.0559

## Final bar: **PARTIAL**

| Criterion | Value | Target | |
|---|---|---|---|
| Routing accuracy | not measured | >= 1.0 | – |
| answerable · Faithfulness | not measured | >= 0.88 | – |
| answerable · Correctness | not measured | >= 0.85 | – |
| answerable · Contextual Recall | not measured | >= 0.9 | – |
| unanswerable · Abstention | 0.60 | >= 1.0 | ❌ |
| multidoc · Source Match | not measured | >= 0.9 | – |
| multidoc · Correctness | not measured | >= 0.8 | – |
| multidoc_unanswerable · Abstention | 1.00 | >= 1.0 | ✅ |
| followup · Correctness | not measured | >= 0.8 | – |
| Latency p95 (s) | 23.67 | <= 35.0 | ✅ |
| Pipeline errors | 0 | <= 0 | ✅ |

PASS = every criterion measured and met. Pass on two runs in a row before calling the system final. `--only rag` leaves routing unmeasured (INCOMPLETE).

## RAG metrics

| Metric | n | Mean | Pass rate | Errors |
|---|---|---|---|---|
| unanswerable · Abstention | 10 | 0.73 | 60% | 0 |
| multidoc_unanswerable · Abstention | 1 | 0.90 | 100% | 0 |

Routes taken: {'retrieve': 11} · latency p50 16.96s, p95 23.67s, max 23.67s

## Failing questions

- **u01** (unanswerable, route `retrieve`) What score did Moltbot achieve on the SWE-bench coding benchmark according to the report?
  - failed: Abstention 0.60
- **u05** (unanswerable, route `retrieve`) Which SOC 2 or ISO 27001 certification does the report say Moltbot holds?
  - failed: Abstention 0.60
- **u06** (unanswerable, route `retrieve`) What was Moltbot's annual revenue in 2025 according to the report?
  - failed: Abstention 0.40
- **u08** (unanswerable, route `retrieve`) How many daily active users does the report say Moltbot has?
  - failed: Abstention 0.60

## Change vs run `20261224-232135` (paired: same questions in both runs)

| Metric | n | Before | After | Δ | ↑ | ↓ | |
|---|---|---|---|---|---|---|---|
| multidoc_unanswerable · Abstention | 1 | 0.60 | 0.90 | +0.30 | 1 | 0 | ✅ |
| unanswerable · Abstention | 10 | 0.71 | 0.73 | +0.02 | 4 | 3 |  |

Routing accuracy None → None (n=0) · latency p95 12.76s → 23.67s

**Regression gate: PASS** (a metric dropping by more than 0.05 counts as a regression)
