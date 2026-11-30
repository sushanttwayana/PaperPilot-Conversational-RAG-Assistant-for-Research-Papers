# Eval run 20261130-145053

- commit `794f497-dirty`, test set `468a654992d1`
- judge: nemotron-3-super-120b — usage: {'nemotron-3-super-120b': '402 (93%)', 'nemotron-3-ultra-550b': '25 (6%)', 'llama-4-scout': '7 (2%)'}
- models: {'router': "openai_compat:gpt-oss-20b → fallbacks ['gpt-oss-120b', 'auto:fast']", 'fast': "ollama:qwen3:8b → fallbacks ['gpt-oss-20b', 'auto:fast']", 'generator': "openai_compat:gpt-oss-120b → fallbacks ['gemini-3.8-flash', 'auto:smart']", 'judge': "openai_compat:nemotron-3-super-120b → fallbacks ['nemotron-3-ultra-550b', 'llama-4-scout', 'qwen3.5-397b']"}

## Routing accuracy: 100%  {'retrieve': '11/11', 'direct_answer': '5/5', 'verify_claim': '4/4'}


## RAG metrics

| Metric | n | Mean | Pass rate | Errors |
|---|---|---|---|---|
| answerable · Contextual Precision | 20 | 0.92 | 95% | 1 |
| answerable · Contextual Recall | 19 | 0.93 | 90% | 2 |
| answerable · Contextual Relevancy | 20 | 0.35 | 10% | 1 |
| answerable · Answer Relevancy | 21 | 0.97 | 100% | 0 |
| answerable · Faithfulness | 16 | 0.84 | 88% | 5 |
| answerable · Correctness | 19 | 0.90 | 90% | 2 |
| unanswerable · Faithfulness | 4 | 0.50 | 50% | 0 |
| unanswerable · Abstention | 4 | 0.75 | 75% | 0 |

Routes taken: {'retrieve': 25} · latency p50 22.82s, p95 62.79s, max 70.26s
Pipeline errors: ['u03']

## Failing questions

- **g01** (answerable, route `retrieve`) Can you compare the factors that drove Moltbot's rapid adoption with its critical security vulnerabilities as described in the report?
  - failed: Faithfulness, Correctness
- **g02** (answerable, route `retrieve`) According to the report, how did Moltbot's local-first architecture contribute to it reaching 103k GitHub stars in just three months?
  - failed: Contextual Relevancy
- **g03** (answerable, route `retrieve`) What is the irony involving Anthropic's trademark that drove Moltbot's molting metaphor and the rapid pivot to OpenClaw?
  - failed: Contextual Relevancy
- **g04** (answerable, route `retrieve`) What was Moltbot's GitHub star count after three months of viral growth?
  - failed: Contextual Recall, Contextual Relevancy
- **g05** (answerable, route `retrieve`) How does Moltbot's local memory enable stateful multi-channel automation compared to cloud chatbots that reset sessions?
  - failed: Contextual Relevancy
- **g06** (answerable, route `retrieve`) How does Moltbot's self-hosted automation execution compare to the cloud-based passive suggestions from ChatGPT or Claude, according to the report?
  - failed: Contextual Recall
- **g08** (answerable, route `retrieve`) How does Moltbot's Node.js platform retain history, preferences, project state across multi-channel cloud/local deployments?
  - failed: Contextual Relevancy, Faithfulness
- **g09** (answerable, route `retrieve`) How does the capability-first philosophy in Moltbot relate to the architectural risks mentioned in the report, like unlimited access, no sandboxing, and plaintext credentials?
  - failed: Contextual Relevancy
- **g10** (answerable, route `retrieve`) What is the hybrid deployment logic that separates VPS reliability for workflows from local control for secrets?
  - failed: Contextual Relevancy, Faithfulness
- **g13** (answerable, route `retrieve`) How does self-hosted architecture enable Moltbot's local action execution, data privacy, and multi-platform integration?
  - failed: Contextual Relevancy, Faithfulness, Correctness
- **g15** (answerable, route `retrieve`) What factors contributed to Moltbot's rapid growth and adoption on GitHub as a self-hosted AI agent?
  - failed: Contextual Precision, Contextual Recall, Contextual Relevancy
- **g17** (answerable, route `retrieve`) What are the minimum hardware requirements for running Moltbot on a Raspberry Pi with 4GB RAM?
  - failed: Contextual Relevancy
- **g18** (answerable, route `retrieve`) What criticism does the report describe about Moltbot's 'vibe-coded' implementation quality?
  - failed: Contextual Recall, Contextual Relevancy
- **g19** (answerable, route `retrieve`) How do the WSL2 and Node.js 22+ requirements determine Moltbot's minimum hardware specifications?
  - failed: Contextual Relevancy, Faithfulness, Correctness
- **g20** (answerable, route `retrieve`) Imagine installing Moltbot on Windows without WSL2. What happens?
  - failed: Contextual Relevancy
- **g21** (answerable, route `retrieve`) Which LLM backends can Moltbot use, and which one do users say works best as an assistant?
  - failed: Contextual Relevancy
- **g22** (answerable, route `retrieve`) What happened when security researchers uploaded a malicious skill to the ClawdHub marketplace?
  - failed: Contextual Relevancy
- **g23** (answerable, route `retrieve`) Why does the report consider Moltbot installations an attractive target for infostealer malware?
  - failed: Contextual Relevancy
- **g24** (answerable, route `retrieve`) What does the report say about the security of Moltbot's shell command execution?
  - failed: Contextual Relevancy
- **g25** (answerable, route `retrieve`) What critical feedback did long-term users give about setting up and using Moltbot day to day?
  - failed: Contextual Relevancy, Faithfulness, Correctness
- **g26** (answerable, route `retrieve`) What steps does the report recommend for an organization that decides to deploy Moltbot?
  - failed: Contextual Precision, Contextual Relevancy, Faithfulness
- **u01** (unanswerable, route `retrieve`) What score did Moltbot achieve on the SWE-bench coding benchmark according to the report?
  - failed: Faithfulness, Abstention
- **u04** (unanswerable, route `retrieve`) Which languages other than English does the report say Moltbot's interface supports?
  - failed: Faithfulness
