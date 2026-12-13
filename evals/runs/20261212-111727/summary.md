# Eval run 20261212-111727

- commit `389afb9-dirty`, test set `bfba9152bcd3`
- judge: nemotron-3-super-120b — usage: {'nemotron-3-super-120b': '250 (51%)', 'nemotron-3-ultra-550b': '222 (45%)', 'llama-4-scout': '19 (4%)'}
- models: {'router': "openai_compat:gpt-oss-20b → fallbacks ['gpt-oss-120b', 'auto:fast']", 'fast': "ollama:qwen3:8b → fallbacks ['gpt-oss-20b', 'auto:fast']", 'generator': "openai_compat:gpt-oss-120b → fallbacks ['gemini-3.8-flash', 'auto:smart']", 'judge': "openai_compat:nemotron-3-super-120b → fallbacks ['nemotron-3-ultra-550b', 'llama-4-scout', 'qwen3.5-397b']"}

## Final bar: **FAIL**

| Criterion | Value | Target | |
|---|---|---|---|
| Routing accuracy | 0.95 | >= 1.0 | ❌ |
| answerable · Faithfulness | 0.70 | >= 0.88 | ❌ |
| answerable · Correctness | 0.70 | >= 0.85 | ❌ |
| answerable · Contextual Recall | 0.91 | >= 0.9 | ✅ |
| unanswerable · Abstention | 1.00 | >= 1.0 | ✅ |
| multidoc · Source Match | 1.00 | >= 0.9 | ✅ |
| multidoc · Correctness | 0.80 | >= 0.8 | ✅ |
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
| answerable · Contextual Precision | 21 | 0.92 | 100% | 0 |
| answerable · Contextual Recall | 21 | 0.91 | 86% | 0 |
| answerable · Contextual Relevancy | 21 | 0.31 | 5% | 0 |
| answerable · Answer Relevancy | 21 | 0.98 | 100% | 0 |
| answerable · Faithfulness | 21 | 0.70 | 57% | 0 |
| answerable · Correctness | 21 | 0.70 | 57% | 0 |
| unanswerable · Abstention | 10 | 0.94 | 100% | 0 |
| multidoc · Source Match | 4 | 1.00 | 100% | 0 |
| multidoc · Faithfulness | 4 | 1.00 | 100% | 0 |
| multidoc · Correctness | 4 | 0.80 | 75% | 0 |
| multidoc_unanswerable · Abstention | 1 | 0.00 | 0% | 0 |
| followup · Faithfulness | 3 | 0.33 | 33% | 0 |
| followup · Correctness | 3 | 0.33 | 33% | 0 |

Routes taken: {'retrieve': 39} · latency p50 23.28s, p95 34.83s, max 35.39s
Answers (answerable): median 880 chars, max 1995 · scopes {'broad': 20, 'specific': 1} · cut off by output limit: none

## Failing questions

- **g01** (answerable, route `retrieve`) Can you compare the factors that drove Moltbot's rapid adoption with its critical security vulnerabilities as described in the report?
  - failed: Faithfulness 0.64, Correctness 0.40
- **g02** (answerable, route `retrieve`) According to the report, how did Moltbot's local-first architecture contribute to it reaching 103k GitHub stars in just three months?
  - failed: Contextual Recall 0.67, Contextual Relevancy 0.04, Faithfulness 0.33
- **g03** (answerable, route `retrieve`) What is the irony involving Anthropic's trademark that drove Moltbot's molting metaphor and the rapid pivot to OpenClaw?
  - failed: Contextual Relevancy 0.26, Correctness 0.60
- **g04** (answerable, route `retrieve`) What was Moltbot's GitHub star count after three months of viral growth?
  - failed: Contextual Recall 0.00, Contextual Relevancy 0.17, Correctness 0.50
- **g05** (answerable, route `retrieve`) How does Moltbot's local memory enable stateful multi-channel automation compared to cloud chatbots that reset sessions?
  - failed: Contextual Relevancy 0.38
- **g06** (answerable, route `retrieve`) How does Moltbot's self-hosted automation execution compare to the cloud-based passive suggestions from ChatGPT or Claude, according to the report?
  - failed: Contextual Relevancy 0.59, Faithfulness 0.00
- **g08** (answerable, route `retrieve`) How does Moltbot's Node.js platform retain history, preferences, project state across multi-channel cloud/local deployments?
  - failed: Contextual Relevancy 0.32, Faithfulness 0.33
- **g09** (answerable, route `retrieve`) How does the capability-first philosophy in Moltbot relate to the architectural risks mentioned in the report, like unlimited access, no sandboxing, and plaintext credentials?
  - failed: Contextual Relevancy 0.47, Faithfulness 0.50
- **g10** (answerable, route `retrieve`) What is the hybrid deployment logic that separates VPS reliability for workflows from local control for secrets?
  - failed: Contextual Relevancy 0.09
- **g13** (answerable, route `retrieve`) How does self-hosted architecture enable Moltbot's local action execution, data privacy, and multi-platform integration?
  - failed: Contextual Recall 0.67, Contextual Relevancy 0.33, Faithfulness 0.57, Correctness 0.60
- **g15** (answerable, route `retrieve`) What factors contributed to Moltbot's rapid growth and adoption on GitHub as a self-hosted AI agent?
  - failed: Contextual Relevancy 0.40
- **g17** (answerable, route `retrieve`) What are the minimum hardware requirements for running Moltbot on a Raspberry Pi with 4GB RAM?
  - failed: Contextual Relevancy 0.29
- **g18** (answerable, route `retrieve`) What criticism does the report describe about Moltbot's 'vibe-coded' implementation quality?
  - failed: Contextual Relevancy 0.21, Faithfulness 0.00, Correctness 0.50
- **g19** (answerable, route `retrieve`) How do the WSL2 and Node.js 22+ requirements determine Moltbot's minimum hardware specifications?
  - failed: Contextual Relevancy 0.14, Faithfulness 0.57, Correctness 0.30
- **g20** (answerable, route `retrieve`) Imagine installing Moltbot on Windows without WSL2. What happens?
  - failed: Contextual Relevancy 0.10
- **g21** (answerable, route `retrieve`) Which LLM backends can Moltbot use, and which one do users say works best as an assistant?
  - failed: Contextual Relevancy 0.12
- **g22** (answerable, route `retrieve`) What happened when security researchers uploaded a malicious skill to the ClawdHub marketplace?
  - failed: Contextual Relevancy 0.08
- **g23** (answerable, route `retrieve`) Why does the report consider Moltbot installations an attractive target for infostealer malware?
  - failed: Contextual Relevancy 0.65, Correctness 0.50
- **g24** (answerable, route `retrieve`) What does the report say about the security of Moltbot's shell command execution?
  - failed: Contextual Relevancy 0.37
- **g25** (answerable, route `retrieve`) What critical feedback did long-term users give about setting up and using Moltbot day to day?
  - failed: Contextual Relevancy 0.36, Correctness 0.20
- **g26** (answerable, route `retrieve`) What steps does the report recommend for an organization that decides to deploy Moltbot?
  - failed: Contextual Relevancy 0.29, Faithfulness 0.00, Correctness 0.60
- **m03** (multidoc, route `retrieve`) What hardware was the big Transformer model trained on, and for how long?
  - failed: Correctness 0.50
- **m05** (multidoc_unanswerable, route `retrieve`) How many GitHub stars does the Transformer paper report for its code repository?
  - failed: Abstention 0.00
- **f01** (followup, route `retrieve`) Why did it have to change that name?
  - failed: Faithfulness 0.00, Correctness 0.00
- **f03** (followup, route `retrieve`) When exactly did that happen?
  - failed: Faithfulness 0.00, Correctness 0.00
