# Eval run 20261224-230250

- commit `c665337-dirty`, test set `bfba9152bcd3`
- judge: moonshotai.kimi-k2.5 — usage: {'moonshotai.kimi-k2.5': '11 (100%)'}
- models: {'router': "bedrock:openai.gpt-oss-20b → fallbacks ['bedrock:openai.gpt-oss-120b']", 'fast': "ollama:qwen3:8b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'generator': "bedrock:openai.gpt-oss-120b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'judge': 'bedrock:moonshotai.kimi-k2.5 [flex]'}
- Bedrock cost of this run (estimate): $0.0089
- answers re-used from run `20261223-234150` (commit `72fc563-dirty`); only the grading is new

## Final bar: **PARTIAL**

| Criterion | Value | Target | |
|---|---|---|---|
| Routing accuracy | 0.95 | >= 1.0 | ❌ |
| answerable · Faithfulness | not measured | >= 0.88 | – |
| answerable · Correctness | not measured | >= 0.85 | – |
| answerable · Contextual Recall | not measured | >= 0.9 | – |
| unanswerable · Abstention | 0.70 | >= 1.0 | ❌ |
| multidoc · Source Match | not measured | >= 0.9 | – |
| multidoc · Correctness | not measured | >= 0.8 | – |
| multidoc_unanswerable · Abstention | 0.00 | >= 1.0 | ❌ |
| followup · Correctness | not measured | >= 0.8 | – |
| Latency p95 (s) | 12.76 | <= 35.0 | ✅ |
| Pipeline errors | 0 | <= 0 | ✅ |

PASS = every criterion measured and met. Pass on two runs in a row before calling the system final. `--only rag` leaves routing unmeasured (INCOMPLETE).

## Routing accuracy: 95%  {'retrieve': '11/11', 'direct_answer': '5/5', 'verify_claim': '3/4'}

- ✗ r17 expected `verify_claim` got `retrieve` — Is it still true that BERT is state of the art on the GLUE benchmark?

## RAG metrics

| Metric | n | Mean | Pass rate | Errors |
|---|---|---|---|---|
| unanswerable · Abstention | 10 | 0.70 | 70% | 0 |
| multidoc_unanswerable · Abstention | 1 | 0.60 | 0% | 0 |

Routes taken: {'retrieve': 11} · latency p50 11.13s, p95 12.76s, max 12.76s

## Failing questions

- **u04** (unanswerable, route `retrieve`) Which languages other than English does the report say Moltbot's interface supports?
  - failed: Abstention 0.60
- **u06** (unanswerable, route `retrieve`) What was Moltbot's annual revenue in 2025 according to the report?
  - failed: Abstention 0.60
- **u08** (unanswerable, route `retrieve`) How many daily active users does the report say Moltbot has?
  - failed: Abstention 0.40
- **m05** (multidoc_unanswerable, route `retrieve`) How many GitHub stars does the Transformer paper report for its code repository?
  - failed: Abstention 0.60

## Change vs run `20261223-234150` (paired: same questions in both runs)

Same answers, graded again: every difference below comes from the judge, not from the chatbot (judge calibration, not a regression).


| Metric | n | Before | After | Δ | ↑ | ↓ | |
|---|---|---|---|---|---|---|---|
| multidoc_unanswerable · Abstention | 1 | 0.60 | 0.60 | +0.00 | 0 | 0 |  |
| unanswerable · Abstention | 10 | 0.72 | 0.70 | -0.02 | 2 | 3 |  |

Routing accuracy 0.95 → 0.95 (n=20) · latency p95 14.01s → 12.76s

**Regression gate: PASS** (a metric dropping by more than 0.05 counts as a regression)
