# Eval run 20261225-probeB

- commit `ca89a3a-dirty`, test set `bfba9152bcd3`
- judge: moonshotai.kimi-k2.5 — usage: {'moonshotai.kimi-k2.5': '364 (100%)'}
- models: {'router': "bedrock:openai.gpt-oss-20b → fallbacks ['bedrock:openai.gpt-oss-120b']", 'fast': "ollama:qwen3:8b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'generator': "bedrock:openai.gpt-oss-120b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'judge': 'bedrock:moonshotai.kimi-k2.5 [flex]'}
- Bedrock cost of this run (estimate): $0.0489
- answers re-used from run `probe answers (B complete + report's point) on the chunks of 20261223-234150` (commit `72fc563-dirty`); only the grading is new
- re-graded metrics: Correctness, Faithfulness; the other grades are copied from the source run

## Final bar: **PARTIAL**

| Criterion | Value | Target | |
|---|---|---|---|
| Routing accuracy | 0.95 | >= 1.0 | ❌ |
| answerable · Faithfulness | 0.91 | >= 0.88 | ✅ |
| answerable · Correctness | 0.72 | >= 0.85 | ❌ |
| answerable · Contextual Recall | 0.95 | >= 0.9 | ✅ |
| unanswerable · Abstention | not measured | >= 1.0 | – |
| multidoc · Source Match | 1.00 | >= 0.9 | ✅ |
| multidoc · Correctness | 0.95 | >= 0.8 | ✅ |
| multidoc_unanswerable · Abstention | not measured | >= 1.0 | – |
| followup · Correctness | 0.60 | >= 0.8 | ❌ |
| Latency p95 (s) | 12.80 | <= 35.0 | ✅ |
| Pipeline errors | 0 | <= 0 | ✅ |

PASS = every criterion measured and met. Pass on two runs in a row before calling the system final. `--only rag` leaves routing unmeasured (INCOMPLETE).

## Routing accuracy: 95%  {'retrieve': '11/11', 'direct_answer': '5/5', 'verify_claim': '3/4'}

- ✗ r17 expected `verify_claim` got `retrieve` — Is it still true that BERT is state of the art on the GLUE benchmark?

## RAG metrics

| Metric | n | Mean | Pass rate | Errors |
|---|---|---|---|---|
| answerable · Contextual Recall | 20 | 0.95 | 90% | 0 |
| answerable · Contextual Precision | 20 | 0.86 | 85% | 0 |
| answerable · Contextual Relevancy | 20 | 0.39 | 10% | 0 |
| answerable · Correctness | 20 | 0.72 | 65% | 0 |
| answerable · Faithfulness | 20 | 0.91 | 85% | 0 |
| multidoc · Source Match | 2 | 1.00 | 100% | 0 |
| multidoc · Faithfulness | 2 | 1.00 | 100% | 0 |
| multidoc · Correctness | 2 | 0.95 | 100% | 0 |
| followup · Correctness | 1 | 0.60 | 0% | 0 |
| followup · Faithfulness | 1 | 1.00 | 100% | 0 |

Routes taken: {'retrieve': 23} · latency p50 9.48s, p95 12.8s, max 14.27s
Answers (answerable): median 979 chars, max 2793 · scopes {'broad': 20} · cut off by output limit: none

## Failing questions

- **g01** (answerable, route `retrieve`) Can you compare the factors that drove Moltbot's rapid adoption with its critical security vulnerabilities as described in the report?
  - failed: Correctness 0.60
- **g02** (answerable, route `retrieve`) According to the report, how did Moltbot's local-first architecture contribute to it reaching 103k GitHub stars in just three months?
  - failed: Contextual Relevancy 0.20
- **g03** (answerable, route `retrieve`) What is the irony involving Anthropic's trademark that drove Moltbot's molting metaphor and the rapid pivot to OpenClaw?
  - failed: Contextual Relevancy 0.42, Correctness 0.50
- **g05** (answerable, route `retrieve`) How does Moltbot's local memory enable stateful multi-channel automation compared to cloud chatbots that reset sessions?
  - failed: Contextual Relevancy 0.47
- **g06** (answerable, route `retrieve`) How does Moltbot's self-hosted automation execution compare to the cloud-based passive suggestions from ChatGPT or Claude, according to the report?
  - failed: Contextual Relevancy 0.42
- **g08** (answerable, route `retrieve`) How does Moltbot's Node.js platform retain history, preferences, project state across multi-channel cloud/local deployments?
  - failed: Contextual Relevancy 0.38
- **g09** (answerable, route `retrieve`) How does the capability-first philosophy in Moltbot relate to the architectural risks mentioned in the report, like unlimited access, no sandboxing, and plaintext credentials?
  - failed: Contextual Relevancy 0.43
- **g10** (answerable, route `retrieve`) What is the hybrid deployment logic that separates VPS reliability for workflows from local control for secrets?
  - failed: Contextual Relevancy 0.18
- **g13** (answerable, route `retrieve`) How does self-hosted architecture enable Moltbot's local action execution, data privacy, and multi-platform integration?
  - failed: Contextual Relevancy 0.43
- **g15** (answerable, route `retrieve`) What factors contributed to Moltbot's rapid growth and adoption on GitHub as a self-hosted AI agent?
  - failed: Correctness 0.40
- **g17** (answerable, route `retrieve`) What are the minimum hardware requirements for running Moltbot on a Raspberry Pi with 4GB RAM?
  - failed: Contextual Relevancy 0.24, Faithfulness 0.62
- **g18** (answerable, route `retrieve`) What criticism does the report describe about Moltbot's 'vibe-coded' implementation quality?
  - failed: Contextual Recall 0.67, Contextual Relevancy 0.26, Correctness 0.60
- **g19** (answerable, route `retrieve`) How do the WSL2 and Node.js 22+ requirements determine Moltbot's minimum hardware specifications?
  - failed: Contextual Precision 0.39, Contextual Relevancy 0.30, Correctness 0.60, Faithfulness 0.33
- **g20** (answerable, route `retrieve`) Imagine installing Moltbot on Windows without WSL2. What happens?
  - failed: Contextual Relevancy 0.28, Faithfulness 0.33
- **g21** (answerable, route `retrieve`) Which LLM backends can Moltbot use, and which one do users say works best as an assistant?
  - failed: Contextual Relevancy 0.34
- **g22** (answerable, route `retrieve`) What happened when security researchers uploaded a malicious skill to the ClawdHub marketplace?
  - failed: Contextual Relevancy 0.09
- **g23** (answerable, route `retrieve`) Why does the report consider Moltbot installations an attractive target for infostealer malware?
  - failed: Contextual Relevancy 0.33
- **g24** (answerable, route `retrieve`) What does the report say about the security of Moltbot's shell command execution?
  - failed: Contextual Relevancy 0.41
- **g25** (answerable, route `retrieve`) What critical feedback did long-term users give about setting up and using Moltbot day to day?
  - failed: Contextual Recall 0.50, Contextual Precision 0.52, Contextual Relevancy 0.41, Correctness 0.40
- **g26** (answerable, route `retrieve`) What steps does the report recommend for an organization that decides to deploy Moltbot?
  - failed: Contextual Precision 0.48, Contextual Relevancy 0.61, Correctness 0.50
- **f01** (followup, route `retrieve`) Why did it have to change that name?
  - failed: Correctness 0.60

## Change vs run `20261225-070941` (paired: same questions in both runs)

| Metric | n | Before | After | Δ | ↑ | ↓ | |
|---|---|---|---|---|---|---|---|
| answerable · Contextual Precision | 20 | 0.86 | 0.86 | +0.00 | 0 | 0 |  |
| answerable · Contextual Recall | 20 | 0.95 | 0.95 | +0.00 | 0 | 0 |  |
| answerable · Contextual Relevancy | 20 | 0.39 | 0.39 | +0.00 | 0 | 0 |  |
| answerable · Correctness | 20 | 0.71 | 0.72 | +0.01 | 7 | 5 |  |
| answerable · Faithfulness | 20 | 0.92 | 0.91 | -0.01 | 7 | 3 |  |
| followup · Correctness | 1 | 0.70 | 0.60 | -0.10 | 0 | 1 | ⚠️ regression |
| followup · Faithfulness | 1 | 1.00 | 1.00 | +0.00 | 0 | 0 |  |
| multidoc · Correctness | 2 | 1.00 | 0.95 | -0.05 | 0 | 1 |  |
| multidoc · Faithfulness | 2 | 1.00 | 1.00 | +0.00 | 0 | 0 |  |
| multidoc · Source Match | 2 | 1.00 | 1.00 | +0.00 | 0 | 0 |  |

Routing accuracy 0.95 → 0.95 (n=20) · latency p95 14.01s → 12.8s

**Regression gate: FAIL — followup · Correctness** (a metric dropping by more than 0.05 counts as a regression)
