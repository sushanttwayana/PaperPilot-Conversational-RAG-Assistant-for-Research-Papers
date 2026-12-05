# Eval run 20261205-173513

- commit `f390b23`, test set `1bee02676f1b`
- judge: nemotron-3-super-120b — usage: {'nemotron-3-super-120b': '336 (85%)', 'nemotron-3-ultra-550b': '55 (14%)', 'llama-4-scout': '4 (1%)'}
- models: {'router': "openai_compat:gpt-oss-20b → fallbacks ['gpt-oss-120b', 'auto:fast']", 'fast': "ollama:qwen3:8b → fallbacks ['gpt-oss-20b', 'auto:fast']", 'generator': "openai_compat:gpt-oss-120b → fallbacks ['gemini-3.8-flash', 'auto:smart']", 'judge': "openai_compat:nemotron-3-super-120b → fallbacks ['nemotron-3-ultra-550b', 'llama-4-scout', 'qwen3.5-397b']"}

## Routing accuracy: 100%  {'retrieve': '11/11', 'direct_answer': '5/5', 'verify_claim': '4/4'}


## RAG metrics

| Metric | n | Mean | Pass rate | Errors |
|---|---|---|---|---|
| answerable · Contextual Precision | 21 | 0.95 | 90% | 0 |
| answerable · Contextual Recall | 21 | 0.88 | 81% | 0 |
| answerable · Contextual Relevancy | 21 | 0.41 | 10% | 0 |
| answerable · Answer Relevancy | 21 | 0.96 | 95% | 0 |
| answerable · Faithfulness | 21 | 0.89 | 86% | 0 |
| answerable · Correctness | 21 | 0.70 | 57% | 0 |
| unanswerable · Abstention | 10 | 1.00 | 100% | 0 |

Routes taken: {'retrieve': 31} · latency p50 18.01s, p95 29.9s, max 31.18s

## Failing questions

- **g01** (answerable, route `retrieve`) Can you compare the factors that drove Moltbot's rapid adoption with its critical security vulnerabilities as described in the report?
  - failed: Contextual Recall 0.40, Correctness 0.40
- **g02** (answerable, route `retrieve`) According to the report, how did Moltbot's local-first architecture contribute to it reaching 103k GitHub stars in just three months?
  - failed: Contextual Relevancy 0.09
- **g03** (answerable, route `retrieve`) What is the irony involving Anthropic's trademark that drove Moltbot's molting metaphor and the rapid pivot to OpenClaw?
  - failed: Contextual Relevancy 0.50
- **g04** (answerable, route `retrieve`) What was Moltbot's GitHub star count after three months of viral growth?
  - failed: Contextual Recall 0.50, Contextual Relevancy 0.09
- **g05** (answerable, route `retrieve`) How does Moltbot's local memory enable stateful multi-channel automation compared to cloud chatbots that reset sessions?
  - failed: Contextual Relevancy 0.66, Faithfulness 0.67, Correctness 0.60
- **g06** (answerable, route `retrieve`) How does Moltbot's self-hosted automation execution compare to the cloud-based passive suggestions from ChatGPT or Claude, according to the report?
  - failed: Contextual Relevancy 0.57, Correctness 0.60
- **g08** (answerable, route `retrieve`) How does Moltbot's Node.js platform retain history, preferences, project state across multi-channel cloud/local deployments?
  - failed: Contextual Recall 0.60, Contextual Relevancy 0.37, Faithfulness 0.50, Correctness 0.60
- **g09** (answerable, route `retrieve`) How does the capability-first philosophy in Moltbot relate to the architectural risks mentioned in the report, like unlimited access, no sandboxing, and plaintext credentials?
  - failed: Contextual Relevancy 0.42
- **g10** (answerable, route `retrieve`) What is the hybrid deployment logic that separates VPS reliability for workflows from local control for secrets?
  - failed: Contextual Relevancy 0.12
- **g13** (answerable, route `retrieve`) How does self-hosted architecture enable Moltbot's local action execution, data privacy, and multi-platform integration?
  - failed: Contextual Relevancy 0.56, Correctness 0.50
- **g15** (answerable, route `retrieve`) What factors contributed to Moltbot's rapid growth and adoption on GitHub as a self-hosted AI agent?
  - failed: Contextual Relevancy 0.58
- **g17** (answerable, route `retrieve`) What are the minimum hardware requirements for running Moltbot on a Raspberry Pi with 4GB RAM?
  - failed: Contextual Relevancy 0.50
- **g18** (answerable, route `retrieve`) What criticism does the report describe about Moltbot's 'vibe-coded' implementation quality?
  - failed: Contextual Relevancy 0.29, Correctness 0.60
- **g19** (answerable, route `retrieve`) How do the WSL2 and Node.js 22+ requirements determine Moltbot's minimum hardware specifications?
  - failed: Contextual Relevancy 0.18, Correctness 0.60
- **g20** (answerable, route `retrieve`) Imagine installing Moltbot on Windows without WSL2. What happens?
  - failed: Contextual Relevancy 0.35
- **g21** (answerable, route `retrieve`) Which LLM backends can Moltbot use, and which one do users say works best as an assistant?
  - failed: Contextual Relevancy 0.09
- **g22** (answerable, route `retrieve`) What happened when security researchers uploaded a malicious skill to the ClawdHub marketplace?
  - failed: Contextual Relevancy 0.11
- **g24** (answerable, route `retrieve`) What does the report say about the security of Moltbot's shell command execution?
  - failed: Contextual Relevancy 0.45
- **g25** (answerable, route `retrieve`) What critical feedback did long-term users give about setting up and using Moltbot day to day?
  - failed: Contextual Precision 0.69, Contextual Recall 0.25, Contextual Relevancy 0.31, Answer Relevancy 0.60, Correctness 0.20
- **g26** (answerable, route `retrieve`) What steps does the report recommend for an organization that decides to deploy Moltbot?
  - failed: Contextual Precision 0.50, Contextual Relevancy 0.58, Faithfulness 0.06, Correctness 0.50
