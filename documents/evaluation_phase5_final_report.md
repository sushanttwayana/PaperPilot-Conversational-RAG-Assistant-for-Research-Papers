# Papeer RAG — Phase 5 Final Report

**Period:** 24–26 Dec 2026 · **Branch:** `feat/evaluate-rag-pipeline-v4`
**Baseline:** phase 4 run `20261223-234150` (`evaluation_phase4_report.md`)
**Judge:** Kimi K2.5 on Amazon Bedrock (Flex). It grades every metric, as in phase 4.
**Test set:** `bfba9152bcd3`, unchanged
**Step-by-step log, with every run and table:** `evaluation_phase5_report.md`

---

## 1. Summary

Phase 4 passed **6 of the 11** final-bar criteria. Phase 5 took on the five that failed, one at a time. Each change was re-tested only on the questions it affects (`--ids`), and kept only if the regression gate passed.

| | Phase 4 | Phase 5 (latest evidence) |
|---|---|---|
| Final-bar criteria passing | 6 of 11 | **8 of 11** |
| Fixed in phase 5 | — | Routing, answerable Faithfulness, m05 abstention |
| Improved, not yet at the bar | — | Answerable Correctness 0.70 → 0.79 |
| Still failing | — | Answerable Correctness, unanswerable Abstention, multi-doc Correctness (m04) |
| Bedrock spend | $0.87 (month before phase 5) | **≈ $1.36 for phase 5**; month to date **$2.23** (cap $10, target under $5) |

**Caveat:** the phase 5 numbers come from **subset runs**: each step graded only the metrics and questions it touched. No full run has been made with all the changes together. That is step 5, the two confirmation runs, which have not been run yet.

---

## 2. Final-bar scorecard

| # | Criterion | Target | Phase 4 | Phase 5 | Evidence | |
|---|---|---|---|---|---|---|
| 1 | Routing accuracy | ≥ 1.00 | 0.95 | **1.00** | 3 runs, 20/20 each (`20261224-223102`, `-223143`, `-223216`) | ✅ fixed |
| 2 | Answerable Faithfulness | ≥ 0.88 | 0.76 | **0.95** | `20261225-094937` | ✅ fixed |
| 3 | Answerable Correctness | ≥ 0.85 | 0.70 | **0.79** | `20261225-094937` | ❌ improved |
| 4 | Answerable Contextual Recall | ≥ 0.90 | 0.93 | 0.93 | Retrieval unchanged since phase 4 (not re-graded) | ✅ |
| 5 | Unanswerable Abstention pass rate | 100% | 80% (old rubric) | 60% (6 of 10) | `20261224-232203`; the phase 4 answers under the same new grading: 80% | ❌ |
| 6 | Multi-doc Source Match | ≥ 0.90 | 1.00 | 1.00 | `20261225-094937` | ✅ |
| 7 | Multi-doc Correctness | ≥ 0.80 | 0.88 | 0.75 | `20261225-094937`, m04 alone; the names fix since then is not yet graded | ❌ |
| 8 | Multi-doc "not in paper" (m05) Abstention | 100% | 0% (0.60) | **100%** (0.70–0.90) | 5 of 5 runs | ✅ fixed |
| 9 | Follow-up Correctness | ≥ 0.80 | 0.87 | 0.87 | `20261225-094937` | ✅ |
| 10 | Latency p95 | ≤ 35 s | 14 s | 24.9 s | `20261225-094937` (the extra fact-listing call) | ✅ |
| 11 | Pipeline errors | 0 | 0 | 0 | `20261225-094937`; one transient Qdrant Cloud disconnect in `-080628` | ✅ |

**Comparability:** criteria 2 and 5 are graded differently from phase 4 (§3, steps 2 and 3). The phase 4 answers were re-graded under the new grading so that the comparison is fair: Faithfulness 0.92 (`20261225-070941`), Abstention 8 of 10 (`20261224-232135`).

---

## 3. What was done, step by step

| Step | Target | Change | Result | Status / commit |
|---|---|---|---|---|
| 0 | Tooling | `evaluate.py --ids`: run and grade only named questions. A subset run's verdict is **PARTIAL**, and the routing comparison is paired | A check costs cents instead of $0.46 | `c665337` |
| 1 | Routing | Router `verify_claim` rule covers "is it still true / superseded…" and takes priority over "live information" (old rule kept as a comment) | 0.95 → **1.00** on 3 runs | `c665337` |
| 2 | Abstention, m05 | Keep the chunks the relevancy check rejected (`rejected_docs`). A plain refusal, then one cited related fact (`RELATED_FACTS_PROMPT`, neutral examples). The Abstention judge sees the chunks. Median of 3 grades | m05 **fixed**; unanswerable mean 0.71 → 0.73, but only 6 of 10 pass | `ca89a3a` |
| 3, part 1 | Faithfulness (measurement) | `RawContextFaithfulness` checks claims against the chunks themselves, not DeepEval's lossy summary of them. Each chunk is labelled with its document. `--regrade --metrics` | Same phase 4 answers: 0.76 → **0.92** | `9ca0a00` |
| 3, part 2 | Faithfulness (chatbot) | A scope / "no own interpretation" rule in the answer prompt | Gate **FAIL**: Correctness −0.04 (g02 0.7 → 0.2) | ❌ reverted |
| 4a | Correctness | Two-pass broad answers: first list ≤ 12 relevant facts with sources, then write an answer that covers every one (`RELEVANT_FACTS_PROMPT`, `BROAD_FROM_FACTS_RULE`, `_length_rule`). `--metrics` also works on normal runs | 0.70 → **0.79** (10 up, 3 down); Faithfulness 0.95; broad answers ~810 → ~1,300 chars; p95 24 s | **uncommitted**; gate flagged m04 |
| 4a+ | m04, g03 | Names rule: keep names and quoted terms exactly as the sources write them ("Clawd", not "Clawdbot") | The slip in 1 of 6 test answers (was 2 of 2) | **uncommitted** |
| 4b | Correctness (retrieval) | Judge-free check: chunk size, split searches, hybrid BM25 + vector search | Only hybrid search helps (+0.014; g25 0.49 → 0.92) | **proposed, not built** |
| — | Phase 4 report | Corrected: m01's "newstest2014" is in its chunks; the judge missed it. It was not a hallucination | — | uncommitted |

### Key findings
1. **Two of the failures were in the measurement, not the chatbot.**
   - **Faithfulness:** DeepEval's summary step dropped facts from the chunks, so true claims were marked "idk".
   - **Abstention:** the judge could not see the chunks, so it marked true related facts as possibly made up.
   - Each fix was confirmed on the unchanged phase 4 answers before any chatbot change.
2. **Correctness was low because answers left out facts they had, not because the facts were missing.** Of the 14 questions below 0.85, 10 had Contextual Recall 1.00. Listing the facts first and then writing from that list closed most of the gap. Answers are now about 1,300 characters for broad questions, which covers the question without padding, as you asked.
3. **Overfitting was caught twice and undone:**
   - prompt examples copied from test questions (step 2);
   - a rule that raised its targets but hurt Correctness (step 3, part 2).
4. **One regenerated run moves single questions by up to ±0.5.** A change is judged on its target questions and on the gate, not on the means alone.
5. **Abstention's 100% target is held back by the judge and by retrieval:**
   - u05 and u06 are judge misreads: the quoted text is in the chunks.
   - u01 quotes an irrelevant related fact.
   - u08 is a retrieval miss.

---

## 4. Files changed in phase 5

| File | Changes | State |
|---|---|---|
| `evaluate.py` | `--ids`; PARTIAL verdict; paired routing comparison; Abstention judge sees the chunks and takes a median of 3; `RawContextFaithfulness` + document labels; `--metrics` (with `--regrade` and on normal runs) | steps 0–3 committed, `--metrics` on normal runs uncommitted |
| `backend/rag_graph.py` | Router rule; `rejected_docs`; plain refusal + related fact; two-pass broad answers; names rule | steps 1–2 committed, 4a / 4a+ uncommitted |
| `documents/evaluation_phase4_report.md` | m01 correction | uncommitted |
| `documents/evaluation_phase5_report.md` | Step-by-step log | uncommitted changes |
| `documents/evaluation_phase5_final_report.md` | This report | new |

Old code is kept as comments wherever behaviour changed, as agreed.

---

## 5. API cost

| Item | Cost |
|---|---|
| Steps 0 + 1 (routing) | $0.007 |
| Step 2 (Abstention: 8 graded subset runs + prompt tests) | ≈ $0.30 |
| Step 3 (Faithfulness re-grades, part 2 re-test) | ≈ $0.50 |
| Step 4a (prompt tests, probe grading, 2 pipeline runs) | ≈ $0.54 |
| Step 4a+ / 4b (names test, retrieval checks, no judge) | ≈ $0.02 |
| **Phase 5 total** | **≈ $1.36** |
| **Month to date** (`logs/llm_spend.json`) | **$2.23** of the $10 cap; $2.77 left before the $5 target |

These are Bedrock estimates; check them against AWS Cost Explorer. Embeddings (FreeLLM Gemini) and the local Ollama tier are free.

---

## 6. What remains (for your decision)

| # | Item | Why | Cost / effort | My recommendation |
|---|---|---|---|---|
| 1 | **Commit step 4a + names rule** | Both are uncommitted; the gate flagged m04, but its main cause (the "Clawdbot" slip) is now fixed | none | Accept and commit |
| 2 | **Hybrid search (BM25 + vector) in `backend/vector_store.py`** | The only retrieval change that helped (g25, g18; small losses on g20, g24). Targets Correctness on questions whose chunks lack the answer | ~1 h of code, no re-indexing, no new embedding calls; validated by step 5's runs | Build it |
| 3 | **Correctness rubric: citation markers and source names are not facts** | The judge called m04's citations "fabricated sources". This is a change to the grading, so the phase 4 baseline would have to be re-graded too | ≈ $0.10 to re-grade | Your call: it is fair, but it moves the yardstick |
| 4 | **Step 5: two full confirmation runs** (`--compare 20261223-234150`, run with `caffeinate -i`) | The only way to see all 11 criteria together, as the final bar requires | ≈ $0.55 each, ≈ $1.15 for both → month ≈ $3.40 | Run after #1 and #2 |
| 5 | Abstention: check that a related fact is on the same aspect before adding it | Would fix u01 | small prompt change + `--ids` re-test, ≈ $0.05 | After step 5 |
| 6 | Review expected answers that ask for facts not about the subject (e.g. u08's ChatGPT figure) | Test-set issue, not a chatbot issue | your review | Your call |
| 7 | Long "compare X with Y" answers (g01, 2,888 chars, Correctness 0.5) | Still the longest and one of the weakest | prompt tweak + `--ids` test | Optional |
| 8 | Leftover Faithfulness embellishments (g17/g19 "broadband", g08) | Faithfulness already passes (0.95) | narrow rule on requirement tables | Low priority |

**Realistic outlook:**
- **Correctness 0.85** may need hybrid search plus item 3 or 7. The questions still below the bar are g01, g03, g04, g08, g18, g25 and g26.
- **The 100% Abstention pass rate** is unlikely while the judge misreads u05 and u06. Accepting a documented judge limit for those two questions, or a lower bar, is a decision for you.
