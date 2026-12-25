# Papeer RAG — Evaluation Report, Phase 5 (one failing check at a time)

**Started:** 24 Dec 2026 · **Last updated:** 25 Dec 2026 (after step 3, part 2)
**Baseline:** phase 4 run `20261223-234150` (see `evaluation_phase4_report.md`)
**Judge:** Kimi K2.5 on Amazon Bedrock (Flex), the only judge for every metric, as in phase 4
**Test set:** `bfba9152bcd3`, unchanged
**Bedrock spend for phase 5 so far:** **≈ $0.80** (month total $1.67; cap $10, target under $5), see §6

---

## 1. How phase 5 works

Phase 4 passed 6 of 11 final-bar criteria. Phase 5 fixes the remaining failures **one at a time**:

1. Agree on the exact change before writing it.
2. Re-test only the questions the change affects, with `--ids` and `--compare`.
3. Accept the change only if it improves its target and the regression gate passes.
4. Commit each step separately.

A full confirmation run (twice) comes at the end.

A change to **how a metric is graded** is always paired with a re-grade of the phase 4 answers under the new grading. Otherwise the change in grading would look like a change in the chatbot.

| Step | Final-bar criterion | Phase 4 | Now | Status | Commit |
|---|---|---|---|---|---|
| 0 | (tooling: `--ids`) | — | — | done | `c665337` |
| 1 | Routing accuracy ≥ 1.00 | 0.95 | **1.00** (3 of 3 runs) | ✅ fixed | `c665337` |
| 2 | Unanswerable Abstention pass rate = 100% | 80% (old rubric) | 6 of 10 (phase 4 answers under the same grading: 8 of 10; mean 0.71 → 0.73), see §3 | ❌ limited by the judge and retrieval | `ca89a3a` |
| 2 | Multi-doc "not in paper" (m05) = 100% | 0.60 ❌ | **0.70–0.90 ✅** (5 of 5 runs) | ✅ fixed | `ca89a3a` |
| 3 (part 1) | Answerable Faithfulness ≥ 0.88 | 0.76 | **0.92** (same answers, fixed metric) | ✅ passes | uncommitted |
| 3 (part 2) | (remaining real Faithfulness errors) | — | tried: 0.90, Correctness −0.05 | ❌ rejected by the regression gate, reverted | — |
| 4 | Answerable Correctness ≥ 0.85 | 0.70 | 0.70 | next: retrieval | — |
| 5 | Every criterion, two full runs in a row | 6 of 11 | — | at the end | — |

---

## 2. Step 0 and step 1: `--ids`, and the router

### Step 0: `--ids` (evaluate.py)
- `python evaluate.py --ids r17,u06,g25 --compare <run>` runs and grades only those questions. Before this, every check was a full run costing $0.46.
- A subset run's final bar is labelled **PARTIAL**, so it is never mistaken for a final result.
- The routing comparison is paired: only questions both runs answered.
- `--regrade` also accepts `--ids` (added in step 2).

### Step 1: router (backend/rag_graph.py)
- **Problem:** r17 ("Is it still true that BERT is state of the art on the GLUE benchmark?") went to `retrieve`. The router read it as a "changes over time" question.
- **Change:** `verify_claim` now covers any question about whether a claim still holds ("still true / still accurate / still the best / superseded / overturned"), whether the claim comes from a paper or from the user. It also takes priority over "live information". The examples are worded differently from r17, so the test still measures whether the rule generalises. The old rule is kept as a comment.
- **Result:** 20/20 on three separate runs (`20261224-223102`, `-223143`, `-223216`); no other routing question changed. Cost $0.0045.

---

## 3. Step 2: Abstention (unanswerable questions and m05)

### 3.1 Changes

| # | Change | File | Why |
|---|---|---|---|
| a | Keep the chunks the relevancy check rejected (`rejected_docs`, reset every turn) | rag_graph.py | m05's first search found the Transformer paper's repository URL. The rewrite then cleared those chunks, and the retry tried the web (refused), so the refusal had nothing to cite |
| b | Plain refusal: "The uploaded document does not contain this information, so I won't guess or estimate it." | rag_graph.py | The judge marked down the old narration ("searched it twice… reworded query") and the upload hint as extraneous on 5 questions |
| c | After declining, one cited sentence with the closest related fact from the chunks (`RELATED_FACTS_PROMPT`). The chunks it quotes become the answer's sources | rag_graph.py | Expected answers describe what the report *does* say (for example "tens of thousands of active deployments") |
| d | Abstention judge also sees the retrieved chunks, plus one rubric line: facts in the chunks are the report's content | evaluate.py | The judge could not check quoted facts and marked true ones down ("risks violating step 4 *if* these details are not in the report") |
| e | Abstention graded 3 times; the median is kept (`REPEATED_METRICS`) | evaluate.py | Near-identical refusals scored 0.9, then 0.6 |

### 3.2 Results (11 questions: u01–u10 and m05)

| Version | Rubric | Unanswerable mean / pass | m05 | Run |
|---|---|---|---|---|
| Phase 4 answers | old (no chunks) | 0.72 / 8 of 10 | 0.60 | `20261223-234150` |
| v1: related facts, cautious prompt (mostly replied NONE) | old | 0.72 / 8 of 10 | 0.70 | `20261224-224055` |
| v2: firmer prompt, **examples copied from test questions** | old | 0.78 / 9 of 10 | 0.80 | `20261224-224547` |
| v3: v2 + shorter refusal | old | 0.72 / 8 of 10 | 0.70 | `20261224-224927` |
| Phase 4 answers | with chunks | 0.70 / 7 of 10 | 0.60 | `20261224-230250` |
| v3 | with chunks | 0.77 / 7 of 10 | 0.90 | `20261224-230315` |
| v4: examples from unrelated topics | with chunks | 0.72 / 6 of 10 | 0.80 | `20261224-230929` |
| Phase 4 answers | with chunks, median of 3 | 0.71 / 8 of 10 | 0.60 | `20261224-232135` |
| **v4 (committed)** | **with chunks, median of 3** | **0.73 / 6 of 10** | **0.90** | `20261224-232203` |

### 3.3 Findings
- **m05 is fixed.** It passed in all five runs once the first search's chunks were kept.
- **Overfitting, caught and undone.** v2 and v3 used prompt examples that matched test questions u06, u08, u09 and m05. That raised their scores without making the chatbot better for real users. With neutral examples (v4), the related-fact sentence adds about +0.02.
- **The four remaining failures, checked against the stored chunks:**
  - u05 and u06 are **judge misreads**: the judge says the quoted text is not in the chunks, and it is.
  - u01 is the chatbot quoting an irrelevant fact (a 3.5/5 rating for a benchmark question).
  - u08 is the search missing the chunk with the right fact.
- **Conclusion:** the 100% pass rate is limited by the judge and by retrieval, not by the refusal text. Other ways forward, in order: better retrieval (step 4, also fixes u08); a check that a related fact is on the same aspect before it is added (would fix u01); and reviewing expected answers that ask for facts not about the subject (u08's ChatGPT figure), which is the user's decision.

Step 2 cost ≈ $0.30 (8 graded runs + prompt tests).

---

## 4. Step 3: Faithfulness

### 4.1 Diagnosis
- **The failed claims in phase 4 were checked against the stored chunks.** Most "idk" verdicts were wrong, because the facts *are* in the chunks:
  - "newstest2014" (m01)
  - "India Today", "Mashable" (m04)
  - "delegated execution" (g06), "infostealer" (g09)
  - the VPN, VLAN and backup advice (g26, scored 0.00, every verdict "idk" without a reason)
- **Cause, found in DeepEval 4.0.0's `FaithfulnessMetric`:** the judge first writes a list of "truths" from the chunks, and the claims are checked against that list only, never against the chunks. With 8–10 chunks (≈ 9,000 characters) the list leaves facts out. Every claim about a missing fact becomes "idk", and `penalize_ambiguous_claims` counts that as unfaithful. Broad questions, with the most chunks, were hit hardest.
- **Correction to the phase 4 report:** it said m01's "newstest2014" was invented by the answer rule. It was not. The report has been corrected in §2.2, §6.1 and §7.

### 4.2 Changes (part 1: measurement), evaluate.py

| Change | Why |
|---|---|
| `RawContextFaithfulness`: claims are checked against the chunks themselves (each chunk is a "truth") | Removes the lossy summary step; one judge call fewer per answer |
| The Faithfulness judge sees each chunk headed by its document, e.g. "(Source: Openclaw Research Report)", as the answer writer does | Without it, g04's correct "the Openclaw Research Report notes…" scored 0.25: the title was not in the chunk text |
| `--regrade <run> --metrics Faithfulness` re-grades one metric and copies the other grades | Re-grading a baseline for one metric costs $0.04 instead of $0.40 |
| Judge sanity check uses the new metric | Still 1.00 for the faithful answer and 0.00 for the hallucinated one |

Other metrics are unchanged.

### 4.3 Results (the phase 4 answers, re-graded: the chatbot is unchanged)

| Group | Phase 4 metric | Raw chunks | **Raw chunks + document labels** |
|---|---|---|---|
| Answerable (21) | 0.762 | 0.878 | **0.922** ✅ (bar 0.88) |
| Multi-doc (4) | 0.825 | 1.000 | **1.000** |
| Follow-up (3) | 0.917 | 1.000 | **1.000** |
| Run | `20261223-234150` | `20261225-070808` | `20261225-070941` |

Largest corrections: g26 0.00 → 0.89, g25 0.33 → 1.00, m01 0.50 → 1.00, g02/g03/g06 0.75 → 1.00.

### 4.4 Real Faithfulness errors that remain (part 2, proposed)

| ID | Score | What the answer did |
|---|---|---|
| g08 | 0.60 | Claims the Gateway "synchronizes stored state across all platforms" (the source only says it coordinates devices) |
| g17 | 0.60 | "stable *broadband* internet" as the minimum (the source: minimum "stable internet", broadband recommended) |
| g18 | 0.75 | Applies a user's quote about one aspect to the whole project |
| g13 | 0.83 | "processing stays on-premises" while switching to cloud LLM backends |
| g05 | 0.80 | Describes ChatGPT/Claude memory, which the chunks don't cover |

### 4.5 Part 2: a prompt rule against unstated interpretations (tried, rejected)

**Rule added to `GROUNDED_ANSWER_PROMPT`:**
> State each fact with the scope and qualifiers its source gives: keep "minimum" apart from "recommended" and "may" apart from "will", do not widen a statement about one part, case or user to the whole, and do not add your own interpretation, cause or conclusion. Do not describe other products or systems unless a source does.

**Re-test:** run `20261225-071942`, 28 questions (21 answerable, m01–m04, f01–f03), freshly generated answers. It was compared with the phase 4 answers under the fixed metric (`20261225-070941`) and cost $0.40.

| Metric | Before | After | ↑ / ↓ | Gate |
|---|---|---|---|---|
| Answerable Faithfulness | 0.92 | 0.90 | 7 / 4 | |
| Answerable Correctness | 0.70 | 0.66 | 3 / 10 | |
| Answerable Contextual Precision / Recall | 0.87 / 0.93 | 0.85 / 0.92 | | |
| Multi-doc Correctness | 0.88 | 0.82 | 0 / 2 | |
| Follow-up Correctness | 0.87 | 0.77 | 0 / 2 | ⚠️ regression |
| Follow-up Faithfulness | 1.00 | 0.83 | 0 / 1 | ⚠️ regression |
| Latency p95 | 14.0 s | 16.7 s | | |

**Regression gate: FAIL.**

**What happened:**
- **The targets improved:**
  - g08 Faithfulness 0.60 → 0.83
  - g13 0.83 → 0.94
  - g18 0.75 → 1.00
  - g17 0.60 → 0.67
  - g05 0.80 → 0.83
- **The rule also made answers too cautious.** "Do not add your own… cause" led g02 to say the report does not explain how the local-first design drove adoption. The report does draw that link, and the expected answer asks for it: Correctness 0.70 → 0.20.
- **Some drops are variation from generating the answers again, not the rule.** g19 still wrote "broadband" and "multi-core" (Faithfulness 1.00 → 0.25). f02 lost points on a judge nitpick ("any model with 4 GB+" against "4 GB+ models").

**Decision:** reverted. Faithfulness already passes without the rule (0.92), and the rule costs Correctness, which is the furthest from its target.

**Lesson for step 4:** a single regenerated run moves individual questions by up to ±0.5, so a prompt change must be judged on its target questions, not only on the means.

The remaining embellishments (g17/g19 "broadband", g08) are left as they are. A narrower rule about requirement tables ("minimum" against "recommended") could be tried later, on its own.

---

## 5. Files changed in phase 5

| File | Step | Change |
|---|---|---|
| `evaluate.py` | 0 | `--ids`, PARTIAL verdict, paired routing comparison |
| `backend/rag_graph.py` | 1 | Router `verify_claim` rule (old rule kept as a comment) |
| `backend/rag_graph.py` | 2 | `rejected_docs`, plain refusal, `RELATED_FACTS_PROMPT`, chunks behind a refusal become its sources |
| `evaluate.py` | 2 | Abstention judge sees the chunks; `REPEATED_METRICS` (median of 3); `--regrade` with `--ids` |
| `evaluate.py` | 3 | `RawContextFaithfulness`, chunks labelled with their document, `--regrade --metrics` |
| `backend/rag_graph.py` | 3, part 2 | scope rule in `GROUNDED_ANSWER_PROMPT`, **tried and reverted** (no change remains) |
| `documents/evaluation_phase4_report.md` | 3 | m01 correction |

---

## 6. API cost (Bedrock estimates; check AWS Cost Explorer)

| Step | Runs | Cost |
|---|---|---|
| 0 + 1: routing ×3, one `--ids` smoke test | `20261224-223102` … `-223254` | $0.007 |
| 2: Abstention, 8 graded subset runs | `20261224-224055` … `-232203` | $0.266 |
| 2: related-facts prompt tests (no judge) | scratch scripts | ≈ $0.03 |
| 3: Faithfulness check on 6 answers (no project code) | scratch script | ≈ $0.02 |
| 3: Faithfulness re-grade of phase 4 ×2 | `20261225-070808`, `-070941` | $0.081 |
| 3, part 2: scope-rule re-test, 28 questions, all metrics | `20261225-071942` | $0.396 |
| **Phase 5 so far** | | **≈ $0.80** |
| Month to date (phase 4 + phase 5) | `logs/llm_spend.json` | **$1.67** |

---

## 7. Next

1. ~~Step 3, part 2~~: tried and rejected (§4.5).
2. **Step 4, Correctness 0.70 → 0.85:** retrieval for broad questions (one search per part of the question; smaller chunks), first tuned with a check that needs no judge.
3. **Step 5:** two full runs with `--compare 20261223-234150`; the system is final only if all 11 criteria pass on both.

**Comparability:**
- Phase 5 numbers use the fixed Faithfulness and Abstention grading.
- Compare them with the re-graded phase 4 runs listed above (`20261225-070941` for Faithfulness, `20261224-232135` for Abstention), not with the numbers in the phase 4 report.
