# Eval run 20261225-080628

- commit `9ca0a00-dirty`, test set `bfba9152bcd3`
- judge: moonshotai.kimi-k2.5 — usage: {'moonshotai.kimi-k2.5': '168 (100%)'}
- models: {'router': "bedrock:openai.gpt-oss-20b → fallbacks ['bedrock:openai.gpt-oss-120b']", 'fast': "ollama:qwen3:8b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'generator': "bedrock:openai.gpt-oss-120b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'judge': 'bedrock:moonshotai.kimi-k2.5 [flex]'}
- Bedrock cost of this run (estimate): $0.1567

## Final bar: **PARTIAL**

| Criterion | Value | Target | |
|---|---|---|---|
| Routing accuracy | not measured | >= 1.0 | – |
| answerable · Faithfulness | 0.95 | >= 0.88 | ✅ |
| answerable · Correctness | 0.73 | >= 0.85 | ❌ |
| answerable · Contextual Recall | not measured | >= 0.9 | – |
| unanswerable · Abstention | not measured | >= 1.0 | – |
| multidoc · Source Match | 1.00 | >= 0.9 | ✅ |
| multidoc · Correctness | 0.90 | >= 0.8 | ✅ |
| multidoc_unanswerable · Abstention | not measured | >= 1.0 | – |
| followup · Correctness | 0.77 | >= 0.8 | ❌ |
| Latency p95 (s) | 44.40 | <= 35.0 | ❌ |
| Pipeline errors | 1 | <= 0 | ❌ |

PASS = every criterion measured and met. Pass on two runs in a row before calling the system final. `--only rag` leaves routing unmeasured (INCOMPLETE).

## RAG metrics

| Metric | n | Mean | Pass rate | Errors |
|---|---|---|---|---|
| answerable · Correctness | 20 | 0.73 | 55% | 0 |
| answerable · Faithfulness | 20 | 0.95 | 95% | 0 |
| answerable · Answer Relevancy | 20 | 0.96 | 95% | 0 |
| multidoc · Source Match | 4 | 1.00 | 100% | 0 |
| multidoc · Faithfulness | 4 | 1.00 | 100% | 0 |
| multidoc · Correctness | 4 | 0.90 | 100% | 0 |
| followup · Faithfulness | 3 | 1.00 | 100% | 0 |
| followup · Correctness | 3 | 0.77 | 67% | 0 |

Routes taken: {'retrieve': 27} · latency p50 15.95s, p95 44.4s, max 124.14s
Pipeline errors: ['g21']
Answers (answerable): median 1151 chars, max 3113 · scopes {'broad': 19, 'specific': 1} · cut off by output limit: none

## Failing questions

- **g01** (answerable, route `retrieve`) Can you compare the factors that drove Moltbot's rapid adoption with its critical security vulnerabilities as described in the report?
  - failed: Correctness 0.50
- **g04** (answerable, route `retrieve`) What was Moltbot's GitHub star count after three months of viral growth?
  - failed: Correctness 0.50
- **g08** (answerable, route `retrieve`) How does Moltbot's Node.js platform retain history, preferences, project state across multi-channel cloud/local deployments?
  - failed: Correctness 0.60
- **g13** (answerable, route `retrieve`) How does self-hosted architecture enable Moltbot's local action execution, data privacy, and multi-platform integration?
  - failed: Correctness 0.60
- **g15** (answerable, route `retrieve`) What factors contributed to Moltbot's rapid growth and adoption on GitHub as a self-hosted AI agent?
  - failed: Correctness 0.50
- **g17** (answerable, route `retrieve`) What are the minimum hardware requirements for running Moltbot on a Raspberry Pi with 4GB RAM?
  - failed: Faithfulness 0.56
- **g18** (answerable, route `retrieve`) What criticism does the report describe about Moltbot's 'vibe-coded' implementation quality?
  - failed: Correctness 0.60
- **g19** (answerable, route `retrieve`) How do the WSL2 and Node.js 22+ requirements determine Moltbot's minimum hardware specifications?
  - failed: Correctness 0.60
- **g25** (answerable, route `retrieve`) What critical feedback did long-term users give about setting up and using Moltbot day to day?
  - failed: Correctness 0.40, Answer Relevancy 0.56
- **g26** (answerable, route `retrieve`) What steps does the report recommend for an organization that decides to deploy Moltbot?
  - failed: Correctness 0.60
- **f03** (followup, route `retrieve`) When exactly did that happen?
  - failed: Correctness 0.60

## Change vs run `20261225-070941` (paired: same questions in both runs)

| Metric | n | Before | After | Δ | ↑ | ↓ | |
|---|---|---|---|---|---|---|---|
| answerable · Answer Relevancy | 20 | 0.98 | 0.96 | -0.01 | 4 | 4 |  |
| answerable · Correctness | 20 | 0.69 | 0.73 | +0.04 | 7 | 4 |  |
| answerable · Faithfulness | 20 | 0.92 | 0.95 | +0.03 | 5 | 3 |  |
| followup · Correctness | 3 | 0.87 | 0.77 | -0.10 | 0 | 1 | ⚠️ regression |
| followup · Faithfulness | 3 | 1.00 | 1.00 | +0.00 | 0 | 0 |  |
| multidoc · Correctness | 4 | 0.88 | 0.90 | +0.03 | 1 | 0 |  |
| multidoc · Faithfulness | 4 | 1.00 | 1.00 | +0.00 | 0 | 0 |  |
| multidoc · Source Match | 4 | 1.00 | 1.00 | +0.00 | 0 | 0 |  |

Routing accuracy None → None (n=0) · latency p95 14.01s → 44.4s

**Regression gate: FAIL — followup · Correctness** (a metric dropping by more than 0.05 counts as a regression)
