# Eval run 20261224-223102

- commit `f3717a4-dirty`, test set `bfba9152bcd3`
- judge: moonshotai.kimi-k2.5 — usage: -
- models: {'router': "bedrock:openai.gpt-oss-20b → fallbacks ['bedrock:openai.gpt-oss-120b']", 'fast': "ollama:qwen3:8b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'generator': "bedrock:openai.gpt-oss-120b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'judge': 'bedrock:moonshotai.kimi-k2.5 [flex]'}
- Bedrock cost of this run (estimate): $0.0015

## Final bar: **PARTIAL**

| Criterion | Value | Target | |
|---|---|---|---|
| Routing accuracy | 1.00 | >= 1.0 | ✅ |
| answerable · Faithfulness | not measured | >= 0.88 | – |
| answerable · Correctness | not measured | >= 0.85 | – |
| answerable · Contextual Recall | not measured | >= 0.9 | – |
| unanswerable · Abstention | not measured | >= 1.0 | – |
| multidoc · Source Match | not measured | >= 0.9 | – |
| multidoc · Correctness | not measured | >= 0.8 | – |
| multidoc_unanswerable · Abstention | not measured | >= 1.0 | – |
| followup · Correctness | not measured | >= 0.8 | – |
| Latency p95 (s) | not measured | <= 35.0 | – |
| Pipeline errors | 0 | <= 0 | ✅ |

PASS = every criterion measured and met. Pass on two runs in a row before calling the system final. `--only rag` leaves routing unmeasured (INCOMPLETE).

## Routing accuracy: 100%  {'retrieve': '11/11', 'direct_answer': '5/5', 'verify_claim': '4/4'}



## Change vs run `20261223-234150` (paired: same questions in both runs)

| Metric | n | Before | After | Δ | ↑ | ↓ | |
|---|---|---|---|---|---|---|---|

Routing accuracy 0.95 → 1.0 (n=20) · latency p95 14.01s → Nones

**Regression gate: PASS** (a metric dropping by more than 0.05 counts as a regression)
