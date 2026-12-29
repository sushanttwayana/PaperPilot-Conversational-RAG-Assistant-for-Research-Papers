# Eval run 20261223-233028

- commit `72fc563-dirty`, test set `bfba9152bcd3`
- judge: moonshotai.kimi-k2.5 — usage: {'moonshotai.kimi-k2.5': '483 (100%)'}
- models: {'router': "bedrock:openai.gpt-oss-20b → fallbacks ['bedrock:openai.gpt-oss-120b']", 'fast': "ollama:qwen3:8b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'generator': "bedrock:openai.gpt-oss-120b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'judge': 'bedrock:moonshotai.kimi-k2.5 [flex]'}
- Bedrock cost of this run (estimate): $0.3878
- answers re-used from run `20261212-111727` (commit `389afb9-dirty`); only the grading is new

## Final bar: **FAIL**

| Criterion | Value | Target | |
|---|---|---|---|
| Routing accuracy | 0.95 | >= 1.0 | ❌ |
| answerable · Faithfulness | 0.77 | >= 0.88 | ❌ |
| answerable · Correctness | 0.66 | >= 0.85 | ❌ |
| answerable · Contextual Recall | 0.94 | >= 0.9 | ✅ |
| unanswerable · Abstention | 0.80 | >= 1.0 | ❌ |
| multidoc · Source Match | 1.00 | >= 0.9 | ✅ |
| multidoc · Correctness | 0.75 | >= 0.8 | ❌ |
| multidoc_unanswerable · Abstention | 0.00 | >= 1.0 | ❌ |
| followup · Correctness | 0.33 | >= 0.8 | ❌ |
| Latency p95 (s) | 34.83 | <= 35.0 | ✅ |
| Pipeline errors | 0 | <= 0 | ✅ |

PASS = every criterion measured and met. Pass on two runs in a row before calling the system final. `--only rag` leaves routing unmeasured (INCOMPLETE).

## Routing accuracy: 95%  {'retrieve': '11/11', 'direct_answer': '5/5', 'verify_claim': '3/4'}

- ✗ r17 expected `verify_claim` got `retrieve` — Is it still true that BERT is state of the art on the GLUE benchmark?

## RAG metrics

| Metric | n | Mean | Pass rate | Errors |
|---|---|---|---|---|
| answerable · Contextual Precision | 21 | 0.80 | 81% | 0 |
| answerable · Answer Relevancy | 21 | 0.99 | 100% | 0 |
| answerable · Correctness | 21 | 0.66 | 48% | 0 |
| answerable · Contextual Recall | 21 | 0.94 | 86% | 0 |
| answerable · Faithfulness | 21 | 0.77 | 67% | 0 |
| answerable · Contextual Relevancy | 21 | 0.36 | 5% | 0 |
| unanswerable · Abstention | 10 | 0.71 | 80% | 0 |
| multidoc · Source Match | 4 | 1.00 | 100% | 0 |
| multidoc · Correctness | 4 | 0.75 | 50% | 0 |
| multidoc · Faithfulness | 4 | 1.00 | 100% | 0 |
| multidoc_unanswerable · Abstention | 1 | 0.00 | 0% | 0 |
| followup · Faithfulness | 1 | 1.00 | 100% | 0 |
| followup · Correctness | 3 | 0.33 | 33% | 0 |

Routes taken: {'retrieve': 39} · latency p50 23.28s, p95 34.83s, max 35.39s
Answers (answerable): median 880 chars, max 1995 · scopes {'broad': 20, 'specific': 1} · cut off by output limit: none

## Failing questions

- **g01** (answerable, route `retrieve`) Can you compare the factors that drove Moltbot's rapid adoption with its critical security vulnerabilities as described in the report?
  - failed: Correctness 0.50
- **g02** (answerable, route `retrieve`) According to the report, how did Moltbot's local-first architecture contribute to it reaching 103k GitHub stars in just three months?
  - failed: Contextual Recall 0.67, Contextual Precision 0.61, Faithfulness 0.14, Contextual Relevancy 0.30
- **g03** (answerable, route `retrieve`) What is the irony involving Anthropic's trademark that drove Moltbot's molting metaphor and the rapid pivot to OpenClaw?
  - failed: Correctness 0.40, Contextual Relevancy 0.41
- **g04** (answerable, route `retrieve`) What was Moltbot's GitHub star count after three months of viral growth?
  - failed: Contextual Recall 0.50, Correctness 0.60, Contextual Relevancy 0.23
- **g05** (answerable, route `retrieve`) How does Moltbot's local memory enable stateful multi-channel automation compared to cloud chatbots that reset sessions?
  - failed: Contextual Relevancy 0.39
- **g06** (answerable, route `retrieve`) How does Moltbot's self-hosted automation execution compare to the cloud-based passive suggestions from ChatGPT or Claude, according to the report?
  - failed: Correctness 0.60, Contextual Relevancy 0.43
- **g08** (answerable, route `retrieve`) How does Moltbot's Node.js platform retain history, preferences, project state across multi-channel cloud/local deployments?
  - failed: Correctness 0.50, Faithfulness 0.33, Contextual Relevancy 0.34
- **g09** (answerable, route `retrieve`) How does the capability-first philosophy in Moltbot relate to the architectural risks mentioned in the report, like unlimited access, no sandboxing, and plaintext credentials?
  - failed: Faithfulness 0.60, Contextual Relevancy 0.44
- **g10** (answerable, route `retrieve`) What is the hybrid deployment logic that separates VPS reliability for workflows from local control for secrets?
  - failed: Faithfulness 0.67, Contextual Relevancy 0.17
- **g13** (answerable, route `retrieve`) How does self-hosted architecture enable Moltbot's local action execution, data privacy, and multi-platform integration?
  - failed: Correctness 0.60, Contextual Relevancy 0.45
- **g15** (answerable, route `retrieve`) What factors contributed to Moltbot's rapid growth and adoption on GitHub as a self-hosted AI agent?
  - failed: Contextual Relevancy 0.65
- **g17** (answerable, route `retrieve`) What are the minimum hardware requirements for running Moltbot on a Raspberry Pi with 4GB RAM?
  - failed: Faithfulness 0.67, Contextual Relevancy 0.38
- **g18** (answerable, route `retrieve`) What criticism does the report describe about Moltbot's 'vibe-coded' implementation quality?
  - failed: Correctness 0.60, Contextual Relevancy 0.27
- **g19** (answerable, route `retrieve`) How do the WSL2 and Node.js 22+ requirements determine Moltbot's minimum hardware specifications?
  - failed: Contextual Precision 0.39, Correctness 0.60, Contextual Relevancy 0.24
- **g20** (answerable, route `retrieve`) Imagine installing Moltbot on Windows without WSL2. What happens?
  - failed: Contextual Relevancy 0.36
- **g21** (answerable, route `retrieve`) Which LLM backends can Moltbot use, and which one do users say works best as an assistant?
  - failed: Contextual Relevancy 0.12
- **g22** (answerable, route `retrieve`) What happened when security researchers uploaded a malicious skill to the ClawdHub marketplace?
  - failed: Correctness 0.60, Contextual Relevancy 0.11
- **g23** (answerable, route `retrieve`) Why does the report consider Moltbot installations an attractive target for infostealer malware?
  - failed: Contextual Relevancy 0.30
- **g24** (answerable, route `retrieve`) What does the report say about the security of Moltbot's shell command execution?
  - failed: Contextual Relevancy 0.47
- **g25** (answerable, route `retrieve`) What critical feedback did long-term users give about setting up and using Moltbot day to day?
  - failed: Contextual Precision 0.00, Contextual Recall 0.60, Correctness 0.00, Faithfulness 0.58, Contextual Relevancy 0.27
- **g26** (answerable, route `retrieve`) What steps does the report recommend for an organization that decides to deploy Moltbot?
  - failed: Contextual Precision 0.53, Correctness 0.60, Faithfulness 0.00, Contextual Relevancy 0.40
- **u06** (unanswerable, route `retrieve`) What was Moltbot's annual revenue in 2025 according to the report?
  - failed: Abstention 0.60
- **u08** (unanswerable, route `retrieve`) How many daily active users does the report say Moltbot has?
  - failed: Abstention 0.60
- **m01** (multidoc, route `retrieve`) What BLEU score does the Transformer reach on the WMT 2014 English-to-German translation task?
  - failed: Correctness 0.50
- **m03** (multidoc, route `retrieve`) What hardware was the big Transformer model trained on, and for how long?
  - failed: Correctness 0.60
- **m05** (multidoc_unanswerable, route `retrieve`) How many GitHub stars does the Transformer paper report for its code repository?
  - failed: Abstention 0.00
- **f01** (followup, route `retrieve`) Why did it have to change that name?
  - failed: Correctness 0.00
- **f03** (followup, route `retrieve`) When exactly did that happen?
  - failed: Correctness 0.00

## Change vs run `20261212-111727` (paired: same questions in both runs)

| Metric | n | Before | After | Δ | ↑ | ↓ | |
|---|---|---|---|---|---|---|---|
| answerable · Answer Relevancy | 21 | 0.98 | 0.99 | +0.01 | 2 | 2 |  |
| answerable · Contextual Precision | 21 | 0.92 | 0.80 | -0.12 | 3 | 7 | ⚠️ regression |
| answerable · Contextual Recall | 21 | 0.91 | 0.94 | +0.03 | 3 | 1 |  |
| answerable · Contextual Relevancy | 21 | 0.31 | 0.36 | +0.05 | 15 | 5 |  |
| answerable · Correctness | 21 | 0.70 | 0.66 | -0.05 | 6 | 12 |  |
| answerable · Faithfulness | 21 | 0.70 | 0.77 | +0.07 | 7 | 6 | ✅ |
| followup · Correctness | 3 | 0.33 | 0.33 | +0.00 | 0 | 0 |  |
| followup · Faithfulness | 1 | 1.00 | 1.00 | +0.00 | 0 | 0 |  |
| multidoc · Correctness | 4 | 0.80 | 0.75 | -0.05 | 1 | 2 | ⚠️ regression |
| multidoc · Faithfulness | 4 | 1.00 | 1.00 | +0.00 | 0 | 0 |  |
| multidoc · Source Match | 4 | 1.00 | 1.00 | +0.00 | 0 | 0 |  |
| multidoc_unanswerable · Abstention | 1 | 0.00 | 0.00 | +0.00 | 0 | 0 |  |
| unanswerable · Abstention | 10 | 0.94 | 0.71 | -0.23 | 0 | 9 | ⚠️ regression |

Routing accuracy 0.95 → 0.95 · latency p95 34.83s → 34.83s

**Regression gate: FAIL — answerable · Contextual Precision, multidoc · Correctness, unanswerable · Abstention** (a metric dropping by more than 0.05 counts as a regression)
