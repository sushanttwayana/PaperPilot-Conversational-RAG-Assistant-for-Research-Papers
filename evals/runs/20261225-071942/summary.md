# Eval run 20261225-071942

- commit `ca89a3a-dirty`, test set `bfba9152bcd3`
- judge: moonshotai.kimi-k2.5 — usage: {'moonshotai.kimi-k2.5': '458 (100%)'}
- models: {'router': "bedrock:openai.gpt-oss-20b → fallbacks ['bedrock:openai.gpt-oss-120b']", 'fast': "ollama:qwen3:8b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'generator': "bedrock:openai.gpt-oss-120b → fallbacks ['bedrock:openai.gpt-oss-20b']", 'judge': 'bedrock:moonshotai.kimi-k2.5 [flex]'}
- Bedrock cost of this run (estimate): $0.3955

## Final bar: **PARTIAL**

| Criterion | Value | Target | |
|---|---|---|---|
| Routing accuracy | not measured | >= 1.0 | – |
| answerable · Faithfulness | 0.90 | >= 0.88 | ✅ |
| answerable · Correctness | 0.66 | >= 0.85 | ❌ |
| answerable · Contextual Recall | 0.92 | >= 0.9 | ✅ |
| unanswerable · Abstention | not measured | >= 1.0 | – |
| multidoc · Source Match | 1.00 | >= 0.9 | ✅ |
| multidoc · Correctness | 0.82 | >= 0.8 | ✅ |
| multidoc_unanswerable · Abstention | not measured | >= 1.0 | – |
| followup · Correctness | 0.77 | >= 0.8 | ❌ |
| Latency p95 (s) | 16.69 | <= 35.0 | ✅ |
| Pipeline errors | 0 | <= 0 | ✅ |

PASS = every criterion measured and met. Pass on two runs in a row before calling the system final. `--only rag` leaves routing unmeasured (INCOMPLETE).

## RAG metrics

| Metric | n | Mean | Pass rate | Errors |
|---|---|---|---|---|
| answerable · Contextual Recall | 21 | 0.92 | 90% | 0 |
| answerable · Contextual Precision | 21 | 0.85 | 86% | 0 |
| answerable · Correctness | 21 | 0.66 | 48% | 0 |
| answerable · Answer Relevancy | 21 | 0.99 | 100% | 0 |
| answerable · Faithfulness | 21 | 0.90 | 86% | 0 |
| answerable · Contextual Relevancy | 21 | 0.39 | 10% | 0 |
| multidoc · Source Match | 4 | 1.00 | 100% | 0 |
| multidoc · Faithfulness | 4 | 1.00 | 100% | 0 |
| multidoc · Correctness | 4 | 0.82 | 75% | 0 |
| followup · Correctness | 3 | 0.77 | 67% | 0 |
| followup · Faithfulness | 3 | 0.83 | 67% | 0 |

Routes taken: {'retrieve': 28} · latency p50 10.2s, p95 16.69s, max 17.31s
Answers (answerable): median 843 chars, max 2327 · scopes {'broad': 20, 'specific': 1} · cut off by output limit: none

## Failing questions

- **g01** (answerable, route `retrieve`) Can you compare the factors that drove Moltbot's rapid adoption with its critical security vulnerabilities as described in the report?
  - failed: Correctness 0.60
- **g02** (answerable, route `retrieve`) According to the report, how did Moltbot's local-first architecture contribute to it reaching 103k GitHub stars in just three months?
  - failed: Faithfulness 0.67, Correctness 0.20, Contextual Relevancy 0.26
- **g03** (answerable, route `retrieve`) What is the irony involving Anthropic's trademark that drove Moltbot's molting metaphor and the rapid pivot to OpenClaw?
  - failed: Correctness 0.60, Contextual Relevancy 0.46
- **g04** (answerable, route `retrieve`) What was Moltbot's GitHub star count after three months of viral growth?
  - failed: Contextual Recall 0.50, Contextual Relevancy 0.31
- **g05** (answerable, route `retrieve`) How does Moltbot's local memory enable stateful multi-channel automation compared to cloud chatbots that reset sessions?
  - failed: Contextual Relevancy 0.30
- **g06** (answerable, route `retrieve`) How does Moltbot's self-hosted automation execution compare to the cloud-based passive suggestions from ChatGPT or Claude, according to the report?
  - failed: Correctness 0.60, Contextual Relevancy 0.44
- **g08** (answerable, route `retrieve`) How does Moltbot's Node.js platform retain history, preferences, project state across multi-channel cloud/local deployments?
  - failed: Correctness 0.60, Contextual Relevancy 0.38
- **g09** (answerable, route `retrieve`) How does the capability-first philosophy in Moltbot relate to the architectural risks mentioned in the report, like unlimited access, no sandboxing, and plaintext credentials?
  - failed: Contextual Relevancy 0.51
- **g10** (answerable, route `retrieve`) What is the hybrid deployment logic that separates VPS reliability for workflows from local control for secrets?
  - failed: Contextual Relevancy 0.18
- **g13** (answerable, route `retrieve`) How does self-hosted architecture enable Moltbot's local action execution, data privacy, and multi-platform integration?
  - failed: Correctness 0.60, Contextual Relevancy 0.43
- **g15** (answerable, route `retrieve`) What factors contributed to Moltbot's rapid growth and adoption on GitHub as a self-hosted AI agent?
  - failed: Correctness 0.60
- **g17** (answerable, route `retrieve`) What are the minimum hardware requirements for running Moltbot on a Raspberry Pi with 4GB RAM?
  - failed: Faithfulness 0.67, Contextual Relevancy 0.38
- **g18** (answerable, route `retrieve`) What criticism does the report describe about Moltbot's 'vibe-coded' implementation quality?
  - failed: Correctness 0.60, Contextual Relevancy 0.26
- **g19** (answerable, route `retrieve`) How do the WSL2 and Node.js 22+ requirements determine Moltbot's minimum hardware specifications?
  - failed: Contextual Precision 0.50, Faithfulness 0.25, Correctness 0.50, Contextual Relevancy 0.38
- **g20** (answerable, route `retrieve`) Imagine installing Moltbot on Windows without WSL2. What happens?
  - failed: Contextual Relevancy 0.27
- **g21** (answerable, route `retrieve`) Which LLM backends can Moltbot use, and which one do users say works best as an assistant?
  - failed: Contextual Relevancy 0.32
- **g22** (answerable, route `retrieve`) What happened when security researchers uploaded a malicious skill to the ClawdHub marketplace?
  - failed: Contextual Relevancy 0.11
- **g23** (answerable, route `retrieve`) Why does the report consider Moltbot installations an attractive target for infostealer malware?
  - failed: Contextual Relevancy 0.39
- **g24** (answerable, route `retrieve`) What does the report say about the security of Moltbot's shell command execution?
  - failed: Contextual Relevancy 0.54
- **g25** (answerable, route `retrieve`) What critical feedback did long-term users give about setting up and using Moltbot day to day?
  - failed: Contextual Recall 0.25, Contextual Precision 0.59, Correctness 0.20, Contextual Relevancy 0.22
- **g26** (answerable, route `retrieve`) What steps does the report recommend for an organization that decides to deploy Moltbot?
  - failed: Contextual Precision 0.37, Correctness 0.50, Contextual Relevancy 0.35
- **m01** (multidoc, route `retrieve`) What BLEU score does the Transformer reach on the WMT 2014 English-to-German translation task?
  - failed: Correctness 0.50
- **f01** (followup, route `retrieve`) Why did it have to change that name?
  - failed: Correctness 0.60
- **f02** (followup, route `retrieve`) How much does that deployment option typically cost?
  - failed: Faithfulness 0.50

## Change vs run `20261225-070941` (paired: same questions in both runs)

| Metric | n | Before | After | Δ | ↑ | ↓ | |
|---|---|---|---|---|---|---|---|
| answerable · Answer Relevancy | 21 | 0.98 | 0.99 | +0.01 | 3 | 2 |  |
| answerable · Contextual Precision | 21 | 0.87 | 0.85 | -0.01 | 2 | 7 |  |
| answerable · Contextual Recall | 21 | 0.93 | 0.92 | -0.01 | 1 | 2 |  |
| answerable · Contextual Relevancy | 21 | 0.38 | 0.39 | +0.01 | 11 | 7 |  |
| answerable · Correctness | 21 | 0.70 | 0.66 | -0.05 | 3 | 10 |  |
| answerable · Faithfulness | 21 | 0.92 | 0.90 | -0.02 | 7 | 4 |  |
| followup · Correctness | 3 | 0.87 | 0.77 | -0.10 | 0 | 2 | ⚠️ regression |
| followup · Faithfulness | 3 | 1.00 | 0.83 | -0.17 | 0 | 1 | ⚠️ regression |
| multidoc · Correctness | 4 | 0.88 | 0.82 | -0.05 | 0 | 2 |  |
| multidoc · Faithfulness | 4 | 1.00 | 1.00 | +0.00 | 0 | 0 |  |
| multidoc · Source Match | 4 | 1.00 | 1.00 | +0.00 | 0 | 0 |  |

Routing accuracy None → None (n=0) · latency p95 14.01s → 16.69s

**Regression gate: FAIL — followup · Correctness, followup · Faithfulness** (a metric dropping by more than 0.05 counts as a regression)
