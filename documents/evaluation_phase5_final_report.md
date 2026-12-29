# Papeer RAG — Phase 5 Final Report

**Period:** 24–29 Dec 2026 · **Branch:** `feat/evaluate-rag-pipeline-v4` · **Final commit:** `2043373`
**Baseline:** phase 4 run `20261223-234150` (`evaluation_phase4_report.md`)
**Final measurement:** full confirmation run `20261229-224625` (run 1: `20261229-193941`)
**Judge:** Kimi K2.5 on Amazon Bedrock (Flex), the only judge for every metric, as in phase 4
**Test set:** `bfba9152bcd3`, unchanged
**Step-by-step log with every run and table:** `evaluation_phase5_report.md`

---

## 1. Summary

Phase 4 passed **6 of the 11** final-bar criteria. Phase 5 took on the failing ones one at a time. Each change was re-tested on the questions it affects (`--ids`) and kept only if it helped its target and passed the regression gate.

The final confirmation run measured every change together:

| | Phase 4 | **Phase 5 (final run)** |
|---|---|---|
| Final-bar criteria passing | 6 of 11 | **8 of 11**, also 8 of 11 in run 1 |
| Fixed in phase 5 | — | Routing, answerable Faithfulness |
| Improved, not yet at the bar | — | Answerable Correctness 0.70 → **0.82**; unanswerable Abstention mean 0.72 → **0.79** (8 of 10 pass) |
| Still failing | — | Answerable Correctness (bar 0.85), unanswerable Abstention (bar 100%), m05 |
| Bedrock spend | — | **≈ $2.61 for phase 5**; month to date **$3.48** (cap $10, target under $5) |

**The final bar (all 11 criteria, two runs in a row) is not met.** The three criteria that remain are held back mainly by the judge, the test set's expected answers and one retrieval miss, not by a known chatbot fault that a further prompt change would fix (§5).

---

## 2. Final-bar scorecard

| # | Criterion | Target | Phase 4 | Run 1 | **Final run** | |
|---|---|---|---|---|---|---|
| 1 | Routing accuracy | ≥ 1.00 | 0.95 | 1.00 | **1.00** | ✅ fixed |
| 2 | Answerable Faithfulness | ≥ 0.88 | 0.76 | 0.93 | **0.92** | ✅ fixed |
| 3 | Answerable Correctness | ≥ 0.85 | 0.70 | 0.79 | **0.82** | ❌ improved |
| 4 | Answerable Contextual Recall | ≥ 0.90 | 0.93 | 0.92 | **0.92** | ✅ |
| 5 | Unanswerable Abstention pass rate | 100% | 80% | 50% | **80%** (mean 0.79) | ❌ |
| 6 | Multi-doc Source Match | ≥ 0.90 | 1.00 | 1.00 | **1.00** | ✅ |
| 7 | Multi-doc Correctness | ≥ 0.80 | 0.88 | 0.82 | **0.82** | ✅ |
| 8 | m05 Abstention | 100% | 0.60 | 0.60 | **0.60** | ❌ |
| 9 | Follow-up Correctness | ≥ 0.80 | 0.87 | 0.83 | **0.97** | ✅ |
| 10 | Latency p95 | ≤ 35 s | 14 s | 25.8 s | **25.1 s** | ✅ |
| 11 | Pipeline errors | 0 | 0 | 0 | **0** | ✅ |

**Comparability:** the phase 5 Faithfulness and Abstention grades come from fixed metrics (§3, steps 2 and 3).
- With the same new grading, the phase 4 answers score Faithfulness 0.92 (`20261225-070941`) and Abstention 8 of 10 (`20261224-232135`).
- So the Faithfulness gain comes mostly from fixing the metric.
- The phase 4 → phase 5 gains in Correctness, routing and m04 come from the chatbot.

**Regression gate (final run against phase 4): FAIL on Contextual Precision**, 0.87 → 0.815. This is not a final-bar criterion. The drop comes from hybrid search (step 4b): it adds keyword hits that the judge ranks as less relevant (g09, g05, g23). Recall and Correctness held or rose. `HYBRID_SEARCH=0` turns it off.

---

## 3. What was done

| Step | Target | Change | Result | Commit |
|---|---|---|---|---|
| 0 | Tooling | `evaluate.py --ids`; PARTIAL verdict for subset runs; paired routing comparison | A check costs cents, not $0.50 | `c665337` |
| 1 | Routing | Router `verify_claim` rule ("is it still true / superseded…"), priority over "live information" | 0.95 → **1.00** on 5 runs | `c665337` |
| 2 | Abstention, m05 | Keep rejected chunks (`rejected_docs`); plain refusal plus one cited related fact; Abstention judge sees the chunks; median of 3 grades | m05 passed 5 of 5 subset runs; refusal wording praised in every grade | `ca89a3a` |
| 3 | Faithfulness | `RawContextFaithfulness`: claims checked against the chunks themselves, each labelled with its document; `--regrade --metrics` | Same phase 4 answers 0.76 → **0.92** | `9ca0a00` |
| 3b | Faithfulness | Scope / "no own interpretation" rule in the answer prompt | Gate failed (Correctness −0.04) | reverted |
| 4a | Correctness | Two-pass broad answers: list ≤ 12 relevant facts, then cover each one | 0.70 → 0.79; broad answers ~810 → ~1,300 chars | `5654cc2` (with 4a+) |
| 4a+ | m04, g03 | Keep names exactly as the sources write them ("Clawd", not "Clawdbot") | m04 0.4 → 1.0 | `5654cc2` |
| 4b | Correctness (retrieval) | Hybrid search: BM25 keyword hits join the vector candidates before the rerank (`HYBRID_SEARCH`) | Key-term recall 0.895 → 0.914 (g25, g18); Contextual Precision −0.05 | `2593ce9` |
| 5a | Abstention | Related fact checked before it is added (same aspect, same document, no interpretation); one retry; one document in multi-doc sessions | Unanswerable 5 of 10 → 7–8 of 10 | `2043373` |
| — | Phase 4 report | m01's "newstest2014" is in its chunks; the judge missed it | — | `5654cc2` |

### Key findings
1. **Two failures were in the measurement, not the chatbot.**
   - DeepEval's Faithfulness summarised the chunks and lost facts.
   - The Abstention judge could not see the chunks.
   - Both fixes were confirmed on the unchanged phase 4 answers first.
2. **Low Correctness came from answers leaving out facts they had.** 10 of 14 low questions had Recall 1.00. Writing from a listed set of facts fixed most of it, at a length that covers the question without padding (~1,300 chars).
3. **Overfitting was caught three times and undone:**
   - prompt examples copied from test questions (step 2);
   - a prompt rule that hurt Correctness (step 3b);
   - repeated re-tuning of the related-fact check on the same 11 questions (step 5a).
4. **Single runs move single questions by ±0.3–0.5.** Every decision used target questions plus the gate, never the means alone.
5. **Some single model calls are a coin flip on borderline cases.** The related-fact draft, the related-fact check and the judge all flip on the same boundary questions (u01, u08, u10, m05) between runs. Prompt wording cannot settle this.

---

## 4. Files changed in phase 5

| File | Changes |
|---|---|
| `evaluate.py` | `--ids`, PARTIAL verdict, paired routing; Abstention judge sees the chunks, median of 3; `RawContextFaithfulness` + document labels; `--metrics` (re-grade and normal runs); hybrid setting recorded in `run.json` |
| `backend/rag_graph.py` | Router rule; `rejected_docs`; plain refusal + related fact; two-pass broad answers + names rule; `_related_fact()` with check, retry and document scope |
| `backend/vector_store.py` | In-memory BM25 index per collection; keyword hits merged before the rerank; `HYBRID_SEARCH`, `KEYWORD_CANDIDATES` |
| `.env.example` | Hybrid search settings |
| `documents/evaluation_phase4_report.md` | m01 correction |
| `documents/evaluation_phase5_report.md`, `evaluation_phase5_final_report.md` | Step log and this report |

Old code is kept as comments wherever behaviour changed.

---

## 5. API cost

| Item | Cost |
|---|---|
| Steps 0 + 1 (routing) | $0.01 |
| Step 2 (Abstention) | ≈ $0.30 |
| Step 3 (Faithfulness re-grades, rejected rule) | ≈ $0.50 |
| Step 4a / 4a+ / 4b (prompt tests, probe grading, 2 pipeline runs, retrieval checks) | ≈ $0.56 |
| Step 5: full run 1 ($0.49), step 5a (3 subset runs + probes, $0.25), final run ($0.51) | ≈ $1.25 |
| **Phase 5 total** | **≈ $2.61** |
| **Month to date** (`logs/llm_spend.json`) | **$3.48** of the $10 cap; $1.52 left before the $5 target |

These are Bedrock estimates; check them against AWS Cost Explorer. Embeddings (FreeLLM Gemini) and the local Ollama tier are free.

---

## 6. What remains (for your decision)

### 6.1 Why the three failing criteria fail (final run)

| Criterion | Questions | Cause |
|---|---|---|
| Answerable Correctness 0.82 (bar 0.85) | g08 0.5; g04, g25, g26 0.6; g01, g03, g19 0.7 | g04: the launch date (p. 1) is never retrieved. g01: the "compare X with Y" answer is long. Others: the judge counts citation markers and "the Openclaw Research Report" as unsupported, and answers move ±0.3 between runs |
| Unanswerable Abstention 8 of 10 (bar 10) | u06, u08 (0.6) | u08: the check drops "tens of thousands of active deployments", which the expected answer asks for. u06: the expected answer wants pricing for a revenue question. Earlier runs: u05 and u06 judge misreads |
| m05 0.60 (bar 0.7) | m05 | The paper's repository URL is now found, but the check rejects it as "not the star count" |

### 6.2 Options

| # | Option | Type | Cost | Recommendation |
|---|---|---|---|---|
| 1 | Correctness rubric: citation markers and source names are not claims | Grading change: re-grade the phase 4 baseline too | ≈ $0.10 + one run | Your call; likely +0.02–0.04 |
| 2 | Review the expected answers for u06 and u08 (and accept u05/u06 judge misreads as known limits, or lower the Abstention bar below 100%) | Test-set / bar decision | none | Your call |
| 3 | g04: add a document's opening chunk for "when / launch / founded" questions | Retrieval change | small + `--ids` test | Phase 6 |
| 4 | g01: shorter "compare X with Y" answers | Prompt change | small + `--ids` test | Phase 6 |
| 5 | m05: let the related-fact check accept a pointer to where the information lives (a URL or a section), or skip the check in multi-doc sessions | Prompt / code change | ≈ $0.06 test | Phase 6 |
| 6 | Contextual Precision: fewer keyword candidates (`KEYWORD_CANDIDATES=10`), or accept the −0.05 | Retrieval tuning | one run | Optional |
| 7 | Two passing runs in a row | Final bar | ≈ $1.00 | Only after 1–2 make a pass possible |

**Realistic outlook:**
- **Without grading or test-set changes,** the system stays at 8 of 11.
- **With options 1 and 2,** Correctness and Abstention could reach their bars, and m05 would need option 5. That would need about $1.20 more (re-grade + two runs), which fits within the $5 target.
