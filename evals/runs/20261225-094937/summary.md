# Eval run 20261225-094937

- commit `9ca0a00-dirty`, test set `bfba9152bcd3`
- judge: moonshotai.kimi-k2.5 — usage: {'moonshotai.kimi-k2.5': '175 (100%)'}
- models: {'router': "bedrock:openai.gpt-oss-20b → fallbacks ['bedrock:openai.gpt-oss-120b']", 'fast': "ollama:qwen3:8b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'generator': "bedrock:openai.gpt-oss-120b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'judge': 'bedrock:moonshotai.kimi-k2.5 [flex]'}
- Bedrock cost of this run (estimate): $0.1803

## Final bar: **PARTIAL**

| Criterion | Value | Target | |
|---|---|---|---|
| Routing accuracy | not measured | >= 1.0 | – |
| answerable · Faithfulness | 0.95 | >= 0.88 | ✅ |
| answerable · Correctness | 0.79 | >= 0.85 | ❌ |
| answerable · Contextual Recall | not measured | >= 0.9 | – |
| unanswerable · Abstention | not measured | >= 1.0 | – |
| multidoc · Source Match | 1.00 | >= 0.9 | ✅ |
| multidoc · Correctness | 0.75 | >= 0.8 | ❌ |
| multidoc_unanswerable · Abstention | not measured | >= 1.0 | – |
| followup · Correctness | 0.87 | >= 0.8 | ✅ |
| Latency p95 (s) | 24.88 | <= 35.0 | ✅ |
| Pipeline errors | 0 | <= 0 | ✅ |

PASS = every criterion measured and met. Pass on two runs in a row before calling the system final. `--only rag` leaves routing unmeasured (INCOMPLETE).

## RAG metrics

| Metric | n | Mean | Pass rate | Errors |
|---|---|---|---|---|
| answerable · Correctness | 21 | 0.79 | 67% | 0 |
| answerable · Faithfulness | 21 | 0.95 | 100% | 0 |
| answerable · Answer Relevancy | 21 | 0.98 | 100% | 0 |
| multidoc · Source Match | 4 | 1.00 | 100% | 0 |
| multidoc · Correctness | 4 | 0.75 | 75% | 0 |
| multidoc · Faithfulness | 4 | 1.00 | 100% | 0 |
| followup · Faithfulness | 3 | 1.00 | 100% | 0 |
| followup · Correctness | 3 | 0.87 | 67% | 0 |

Routes taken: {'retrieve': 28} · latency p50 18.15s, p95 24.88s, max 28.44s
Answers (answerable): median 1325 chars, max 2888 · scopes {'broad': 20, 'specific': 1} · cut off by output limit: none

## Failing questions

- **g01** (answerable, route `retrieve`) Can you compare the factors that drove Moltbot's rapid adoption with its critical security vulnerabilities as described in the report?
  - failed: Correctness 0.50
- **g03** (answerable, route `retrieve`) What is the irony involving Anthropic's trademark that drove Moltbot's molting metaphor and the rapid pivot to OpenClaw?
  - failed: Correctness 0.60
- **g04** (answerable, route `retrieve`) What was Moltbot's GitHub star count after three months of viral growth?
  - failed: Correctness 0.60
- **g08** (answerable, route `retrieve`) How does Moltbot's Node.js platform retain history, preferences, project state across multi-channel cloud/local deployments?
  - failed: Correctness 0.40
- **g18** (answerable, route `retrieve`) What criticism does the report describe about Moltbot's 'vibe-coded' implementation quality?
  - failed: Correctness 0.60
- **g25** (answerable, route `retrieve`) What critical feedback did long-term users give about setting up and using Moltbot day to day?
  - failed: Correctness 0.40
- **g26** (answerable, route `retrieve`) What steps does the report recommend for an organization that decides to deploy Moltbot?
  - failed: Correctness 0.60
- **m04** (multidoc, route `retrieve`) Why was Clawdbot renamed to Moltbot?
  - failed: Correctness 0.40
- **f01** (followup, route `retrieve`) Why did it have to change that name?
  - failed: Correctness 0.60

## Change vs run `20261225-070941` (paired: same questions in both runs)

| Metric | n | Before | After | Δ | ↑ | ↓ | |
|---|---|---|---|---|---|---|---|
| answerable · Answer Relevancy | 21 | 0.98 | 0.98 | +0.01 | 4 | 4 |  |
| answerable · Correctness | 21 | 0.70 | 0.79 | +0.08 | 10 | 3 | ✅ |
| answerable · Faithfulness | 21 | 0.92 | 0.95 | +0.03 | 7 | 2 |  |
| followup · Correctness | 3 | 0.87 | 0.87 | +0.00 | 1 | 1 |  |
| followup · Faithfulness | 3 | 1.00 | 1.00 | +0.00 | 0 | 0 |  |
| multidoc · Correctness | 4 | 0.88 | 0.75 | -0.12 | 1 | 1 | ⚠️ regression |
| multidoc · Faithfulness | 4 | 1.00 | 1.00 | +0.00 | 0 | 0 |  |
| multidoc · Source Match | 4 | 1.00 | 1.00 | +0.00 | 0 | 0 |  |

Routing accuracy None → None (n=0) · latency p95 14.01s → 24.88s

**Regression gate: FAIL — multidoc · Correctness** (a metric dropping by more than 0.05 counts as a regression)
