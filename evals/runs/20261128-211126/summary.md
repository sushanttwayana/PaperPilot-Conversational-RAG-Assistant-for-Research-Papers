# Eval run 20261128-211126

- commit `794f497-dirty`, test set `8d62eb77d943`
- judge: nemotron-3-ultra-550b — usage: -
- models: {'router': "openai_compat:gpt-oss-20b → fallbacks ['gpt-oss-120b', 'auto:fast']", 'fast': "ollama:qwen3:8b → fallbacks ['gpt-oss-20b', 'auto:fast']", 'generator': "openai_compat:gpt-oss-120b → fallbacks ['gemini-3.8-flash', 'auto:smart']", 'judge': "openai_compat:nemotron-3-ultra-550b → fallbacks ['nemotron-3-super-120b', 'qwen3.5-397b', 'llama-4-scout']"}

## Routing accuracy: 95%  {'retrieve': '11/11', 'direct_answer': '5/5', 'verify_claim': '3/4'}

- ✗ r17 expected `verify_claim` got `retrieve` — Is it still true that BERT is state of the art on the GLUE benchmark?

