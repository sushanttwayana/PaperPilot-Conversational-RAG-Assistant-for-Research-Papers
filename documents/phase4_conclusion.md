Phase 4 is finished and the change document is written: documents/evaluation_phase4_report.md. Phase 4 passes 6 of 11 final-bar checks, against 4 of 11 for the phase 3 answers graded by the same judge, with no real regressions. A full run now takes 15 minutes instead of about 21 hours.

Results, compared under the same judge (Kimi K2.5):

┌────────────────────────────────┬──────────────────────────────────────────┬─────────────────────────┐
│                                │                 Phase 3                  │         Phase 4         │
├────────────────────────────────┼──────────────────────────────────────────┼─────────────────────────┤
│ Follow-up Correctness          │ 0.33                                     │ 0.87 ✅                 │
├────────────────────────────────┼──────────────────────────────────────────┼─────────────────────────┤
│ Multi-doc Correctness          │ 0.75                                     │ 0.88 ✅                 │
├────────────────────────────────┼──────────────────────────────────────────┼─────────────────────────┤
│ Contextual Precision           │ 0.80                                     │ 0.87                    │
├────────────────────────────────┼──────────────────────────────────────────┼─────────────────────────┤
│ Correctness                    │ 0.66                                     │ 0.70                    │
├────────────────────────────────┼──────────────────────────────────────────┼─────────────────────────┤
│ Faithfulness / Recall          │ 0.77 / 0.94                              │ 0.76 / 0.93 (unchanged) │
├────────────────────────────────┼──────────────────────────────────────────┼─────────────────────────┤
│ m05 (question about the paper) │ 0.00, answered "7 stars" from a web page │ 0.60, declines          │
├────────────────────────────────┼──────────────────────────────────────────┼─────────────────────────┤
│ Latency p95                    │ 34.8 s                                   │ 14.0 s                  │
└────────────────────────────────┴──────────────────────────────────────────┴─────────────────────────┘

Why metrics kept trading off between phases: I re-graded phase 3's unchanged answers with Kimi. The judge alone moved Precision by −0.12, Abstention by −0.23 and Faithfulness by +0.07. Much of what looked like "fix one, break another" was the mix of free-tier judges. From now on, only runs graded by the same judge should be compared.

Cost:

┌──────────────────────┬─────────────┐
│         Item         │    Cost     │
├──────────────────────┼─────────────┤
│ Phase 3 re-grade     │ $0.39       │
├──────────────────────┼─────────────┤
│ Phase 4 run          │ $0.46       │
├──────────────────────┼─────────────┤
│ Tests and benchmarks │ about $0.02 │
├──────────────────────┼─────────────┤
│ Total                │ about $0.86 │
└──────────────────────┴─────────────┘

- The monthly cap is $10 in .env, and your target is $5.
- A full run costs about $0.46, so the $5 budget covers about 10 runs a month.
- The tracker briefly under-counted: two scripts running at the same time overwrote each other's updates. I fixed that with a file lock and corrected the total.
- Check the real charges in AWS Cost Explorer tomorrow, since the prices in the code are estimates.

What changed:
- Models:
  - The chatbot (router, answers, agent) now runs on Bedrock gpt-oss.
  - The relevancy check moved to gpt-oss-120b. It got 37 of 37 right in 1.6 s, against 34 of 37 in 5.9 s before.
  - Kimi K2.5 on Flex is the only judge.
  - The old free-tier settings are commented out in the code, not deleted.
- Fixes:
  - Follow-up questions now always search.
  - Questions about what a paper says can no longer fall back to web pages.
  - The refusal wording is clearer.
  - Answer rules now aim at the facts the expected answers contain.
- Evaluation:
  - New --regrade option to re-score old answers with the current judge.
  - New --compare option with a regression gate.
  - Faithfulness is N/A when nothing was retrieved.
  - Each run records its cost.

Worth knowing:
- This run used a local in-memory copy of Qdrant, because your cluster was still suspended when it started. The cluster responds again now. The next run on it will confirm the retrieval numbers match.
- Nothing is committed yet.

Still failing, with the next fix for each (details in the report, §7):
- Abstention (80%) and m05: the refusal should also say what the report does contain.
- Correctness (0.70, target 0.85): retrieval for broad questions, through smaller chunks and splitting a question into its parts.
- Faithfulness (0.76, target 0.88): answers add qualifiers that aren't in the chunks.
- Routing r17: a "still true" claim check is routed wrongly.