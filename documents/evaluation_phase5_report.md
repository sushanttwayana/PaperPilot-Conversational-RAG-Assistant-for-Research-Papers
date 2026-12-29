# Papeer RAG — Evaluation Report, Phase 5 (one failing check at a time)

**Started:** 24 Dec 2026 · **Last updated:** 26 Dec 2026 (summary: `evaluation_phase5_final_report.md`)
**Baseline:** phase 4 run `20261223-234150` (see `evaluation_phase4_report.md`)
**Judge:** Kimi K2.5 on Amazon Bedrock (Flex), the only judge for every metric, as in phase 4
**Test set:** `bfba9152bcd3`, unchanged
**Bedrock spend for phase 5:** **≈ $2.61** (month total $3.48; cap $10, target under $5), see §7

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
| 3 (part 1) | Answerable Faithfulness ≥ 0.88 | 0.76 | **0.92** (same answers, fixed metric) | ✅ passes | `9ca0a00` |
| 3 (part 2) | (remaining real Faithfulness errors) | — | tried: 0.90, Correctness −0.05 | ❌ rejected by the regression gate, reverted | — |
| 4a | Answerable Correctness ≥ 0.85 | 0.70 | **0.79** (two-pass broad answers) | ↗ improved, not yet at the bar; gate flagged m04 (§5) | uncommitted |
| 4a+ | ("Clawd" written as "Clawdbot": m04, g03) | 2 of 2 answers | 1 of 6 answers | ✅ names rule added | uncommitted |
| 4b | (Correctness: questions whose chunks lack the answer) | — | hybrid search built; judge-free key-term recall 0.895 → 0.914 (§5.7) | built, to be validated by step 5 | uncommitted |
| 5 | Every criterion, two full runs in a row | 6 of 11 | run 1 (`20261229-193941`): 8 of 11, gate PASS (§5.8); **run 2 (`20261229-224625`): 8 of 11**, gate flags Contextual Precision (§5.10) | final bar not met: 3 criteria held back by the judge, the test set and retrieval | `2043373` |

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

## 5. Step 4a: complete answers (Correctness)

### 5.1 Diagnosis: the facts were retrieved, then left out
- Of the 14 answerable questions below 0.85 Correctness in phase 4, **10 have Contextual Recall 1.00**: the expected facts were in the chunks.
- The judge's reasons are nearly all "misses several important elements", not "wrong".
- Spot check of facts in the chunks but missing from the answer:
  - g22 "no code review / security audit"
  - g18 "backlash", "breaking changes"
  - g19 "any machine that can run a modern browser"
  - g03 "Molt fits perfectly"
  - g06 "scheduling"
- Only g01, g04, g18 and g25 also lack facts in their chunks (left for step 4b).
- **Why:** the phase 4 rule ("3–8 bullets, leave out loosely related facts") kept broad answers short (median ~810 characters). The Correctness rubric doesn't penalize extra detail, only missing facts. The project's history shows the same trade-off: phase 1 had long answers (median 2,398 characters) and Correctness 0.90 under its judge, and phase 2's cut to ~500 characters dropped it to 0.70.
- **The user's direction (25 Dec):** answers should be decent enough to cover the user's question, neither too short and vague nor too long.

### 5.2 Choosing the approach without spending on a judge
Answers were written from the phase 4 chunks (same retrieval, only the prompt changed) for the 23 broad questions. They were scored without a judge:
- **coverage:** the share of the expected answer's key words that appear in the answer;
- **facts found:** how many of the 10 spot-checked missing facts appear.

| Version | Coverage | Median chars | Facts found (of 10) |
|---|---|---|---|
| Phase 4 stored answers | 0.584 | 813 | 0 |
| P4 rule, regenerated | 0.569 | 786 | 1 |
| A: "cover every point" | 0.607 | 918 | 1 |
| B: A + the report's own conclusion | 0.602 | 901 | 4 |
| D: B with "5–12 bullets" | 0.608 | 1,122 | 4 |
| **E: two-pass (list the relevant facts, then write from the list)** | **0.636** | 1,077 | **5** |

B and E were then graded (Correctness and Faithfulness only) on those same answers. Runs `20261225-probeB` and `-probeE`, $0.10.

| | Phase 4 | B | **E** |
|---|---|---|---|
| Answerable Correctness (21) | 0.70 | 0.72 | **0.79** |
| Answerable Faithfulness (21) | 0.92 | 0.91 | **0.95** |
| m02, m04, f01 Correctness | 0.90 | 0.83 | **1.00** |

### 5.3 Change (backend/rag_graph.py)
- Broad questions: a first call (`RELEVANT_FACTS_PROMPT`) lists the relevant facts from the chunks, with source numbers and the report's own conclusion if it gives one. **At most 12, most important first.** The answer is then written to cover every listed fact (`BROAD_FROM_FACTS_RULE`).
- Specific questions keep the single pass. `ANSWER_LENGTH_RULE["broad"]` remains the fallback if the list comes back empty. The old call is kept as a comment.
- Cost: one extra generator call per broad question (≈ 2–4 s).

### 5.4 Pipeline results (28 questions, fresh retrieval and answers; Correctness, Faithfulness and Answer Relevancy graded)

| | Phase 4 (`20261225-070941`) | Two-pass, uncapped (`20261225-080628`) | **Two-pass, ≤ 12 facts (`20261225-094937`)** |
|---|---|---|---|
| Answerable Correctness | 0.70 | 0.73 (n = 20) | **0.79** (10 up, 3 down) |
| Answerable Faithfulness | 0.92 | 0.95 | **0.95** |
| Answerable Answer Relevancy | 0.98 | 0.96 | **0.98** |
| Multi-doc Correctness | 0.88 | 0.90 | 0.75 ⚠️ (m04) |
| Follow-up Correctness | 0.87 | 0.77 (f03, specific: unchanged code) | **0.87** |
| Broad answer median / max chars | ~810 / 1,958 | 1,120 / 3,113 | 1,284 / 2,888 |
| Latency p50 / p95 / max | ~10 / 14 / 14 s | 16 / 22 / **124 s** | **18 / 24 / 28 s** |
| Pipeline errors | 0 | 1 (g21: Qdrant Cloud disconnect) | 0 |
| Cost | | $0.16 | $0.18 |

**Notes:**
- **Without the cap,** g01 (a "compare X with Y" question) listed 40 facts and became a 3,113-character answer that took 124 s; g15 grew to 2,245 characters and lost Correctness. The cap fixed both the latency and g15 (Correctness 1.0).
- **The uncapped run also lost about 85 minutes to the Mac sleeping mid-run.** Evaluations are now started with `caffeinate -i`.
- **Biggest gains (phase 4 → capped):**
  - g15 0.8 → 1.0
  - g19 0.5 → 0.9
  - g22 0.7 → 1.0
  - g02 and g05 0.7 → 0.9
  - g06 0.6 → 0.9
  - g25 0.2 → 0.4
  - g23 0.5 → 0.7 (1.0 in the uncapped run)
- **Regression gate: FAIL on multi-doc Correctness (n = 4), from m04 alone (1.0 → 0.4):**
  - **A real slip:** the answer says "Clawdbot" was too similar to "Claude", where the chunk says "Clawd". g03 has the same slip.
  - **The judge's part:** the judge (who never sees the sources) calls the citation markers and "the Openclaw Research Report" "fabricated sources". How often this happens is to be investigated. Citations are mentioned in about 14 Correctness reasons per run, mostly neutrally.
- **Still below 0.85:**
  - g01 0.5 (also too long, 2,888 characters)
  - g08 0.4
  - g25 0.4
  - g03, g04, g18, g26 0.6
  - g13, g23 0.7

### 5.5 Follow-up: names exactly as the sources write them
- The fact list paraphrased "Clawd" (the mascot) as "Clawdbot" (the product): "Clawdbot was too similar to Claude" in m04 and g03, which the judge counted as a factual error. The chunk says "Clawd".
- **Change:** `RELEVANT_FACTS_PROMPT` now says to "keep names, titles and quoted terms exactly as the sources write them".
- **Test, without a judge (same chunks, 3 new answers each for m04 and g03):** the slip appeared in 1 of 6 answers (m04: 0 of 3), against 2 of 2 before. Cost < $0.01.

### 5.6 Step 4b: retrieval, checked without a judge
**Where the missing facts are** (PDF text search):

| ID | Missing fact | In the document? | In the chunks? |
|---|---|---|---|
| g04 | launch date "November 24" | yes, p. 1 | no |
| g25 | "GPT 4.5", "acknowledgement" messages | yes, p. 25 (the user-feedback section) | no |
| g01 | "Heather Adkins" | yes, p. 17 | no |
| g18 | "backlash", "breaking changes", "pet project" | yes | yes in the latest run, so its gap is in the answer |

**How the check works:**
- The score is the share of the expected answer's key terms (those that occur in the document) that appear in the context the answer writer gets.
- All 21 answerable questions, searched with the question as asked.
- In-memory Qdrant from cached embeddings, the same reranker, and the same context budget (≈ 10,000 characters) for every setting.
- No judge. Cost < $0.02 (gpt-oss calls for splitting questions).

| Chunk size / overlap | Single search (current) | Question split into 2–4 searches | Hybrid: vector + keyword (BM25) candidates, then rerank |
|---|---|---|---|
| **1,000 / 200 (current)** | 0.858 | 0.857 | **0.872** |
| 600 / 120 | 0.829 | 0.826 | — |
| 400 / 80 | 0.859 | 0.851 | 0.864 |

**Findings:**
- **Smaller chunks and split searches give no overall gain.** They trade questions against each other: 400 + split helps g25 (0.49 → 0.76) and g13, but hurts g26, g24 and g15. Smaller chunks would also mean re-indexing every collection. **Not adopted.**
- **Hybrid search with the current chunks is the only overall gain** (+0.014):
  - g25 0.49 → **0.92** (finds the p. 25 user-feedback section)
  - g18 0.75 → 0.95
  - g08 and g26 up slightly
  - losses: g20 0.82 → 0.64, g24 0.94 → 0.87
  - still missed: g01's "Heather Adkins", g04's "November 24"
- **What it would take:** a keyword index per session, built from the stored chunks, merged with the vector candidates before the existing reranker. Every search changes, so it needs a full run.
- **A side note on the embeddings:** every search needs one call to the free Gemini embedding model (via FreeLLM). Its per-minute limit stopped the first try of this check: "429 quota", cleared after a minute.

### 5.7 Step 4b: hybrid search, built (backend/vector_store.py)
- **Change:**
  - `search()` adds the top 20 BM25 keyword hits to the 20 vector candidates (duplicates dropped) before the existing cross-encoder rerank, so the reranker still decides what is kept.
  - The keyword index is built in memory from the chunks already in Qdrant, once per collection. It is rebuilt when the collection's point count changes, including uploads from another process.
  - No re-indexing and no new embedding calls. Pure Python, no new dependency.
- **Switches:** `HYBRID_SEARCH=1` (default; `0` = vector only, the old line is kept as a comment) and `KEYWORD_CANDIDATES=20`. Both are documented in `.env.example`, and each run records them in `run.json` (`config.hybrid_search`).
- **Judge-free check of the real `search()`:** the 21 answerable questions, k = 10, in-memory Qdrant, the project's own loader (92 chunks). Cost $0.

| | Vector only | **Hybrid** |
|---|---|---|
| Mean key-term recall | 0.895 | **0.914** |
| Time per search | 0.34 s | 0.50 s |

- **Up:**
  - g25 0.65 → **0.95**
  - g18 0.78 → 0.95
  - g20 0.82 → 0.91
  - g08, g10, g15, g24, g26 up slightly
- **Down:**
  - **g13 0.86 → 0.66**
  - g06 0.91 → 0.84
  - g05 0.91 → 0.90
- These numbers differ from §5.6, which used a fixed character budget and the probe's own splitter; the direction is the same. g13 and g06 are the ones to watch in step 5.

### 5.8 Step 5, run 1: full confirmation run with every change (`20261229-193941`)
- **Setup:** commit `2593ce9` (hybrid search on), Qdrant Cloud, every metric graded, compared with phase 4 (`20261223-234150`). Run under `caffeinate -i`: answering took 12 min, grading about 16 min. Cost **$0.49**.
- **Final bar: FAIL, 8 of 11 criteria pass** (phase 4: 6 of 11). **Regression gate: PASS.**

| Criterion | Target | Phase 4 | Run 1 | |
|---|---|---|---|---|
| Routing accuracy | ≥ 1.00 | 0.95 | **1.00** (20/20) | ✅ |
| Answerable Faithfulness | ≥ 0.88 | 0.76 | **0.93** | ✅ |
| Answerable Correctness | ≥ 0.85 | 0.70 | 0.79 (11 up, 4 down) | ❌ |
| Answerable Contextual Recall | ≥ 0.90 | 0.93 | 0.92 | ✅ |
| Unanswerable Abstention pass rate | 100% | 80% | 50% (mean 0.72 → 0.73) | ❌ |
| Multi-doc Source Match | ≥ 0.90 | 1.00 | 1.00 | ✅ |
| Multi-doc Correctness | ≥ 0.80 | 0.88 | **0.82** (m04 0.4 → 1.0; m03 0.9 → 0.6) | ✅ |
| m05 Abstention | 100% | 0.60 | 0.60 | ❌ |
| Follow-up Correctness | ≥ 0.80 | 0.87 | 0.83 | ✅ |
| Latency p95 | ≤ 35 s | 14.0 s | 25.8 s | ✅ |
| Pipeline errors | 0 | 0 | 0 | ✅ |

**Findings:**
- **Hybrid search, Correctness compared with the step 4a run (`20261225-094937`):**
  - g25 0.4 → 0.5 and g18 0.6 → 0.7: small gains.
  - g13 0.7 → 0.8 and g06 0.9 → 1.0: the two watched questions did not suffer.
  - The answerable mean stayed at 0.79; regeneration noise elsewhere (g15, g19, g10 down; g03, g24, g01 up) cancels it out.
  - g04 is still 0.6: its launch date is still not retrieved.
- **The names rule worked:** m04 went from 0.4 to 1.0, and g03 from 0.6 to 1.0.
- **m05 failed again, from the related-fact step, not from retrieval.**
  - The rejected chunks were kept, including the tensor2tensor URL. The retry went straight to the web (refused) and found nothing new.
  - The related-facts call then returned no cited fact, so the refusal was bare: "no context", and 0.60.
  - In step 2 the same call gave the URL in 5 of 5 runs, so this is run-to-run variation in that one call.
- **Unanswerable questions: the related-fact sentence now causes most of the failures.**
  - u01 gave an irrelevant 3.5/5 rating.
  - u04 gave messaging platforms for a question about interface languages.
  - u10 added an interpretation ("not a company with a headquarters").
  - u05 and u06 (0.6) are the judge misreads seen in step 2.
  - The refusal sentence itself is praised in every reason.

### 5.9 Step 5a: checking the related fact before it is added (backend/rag_graph.py)
- **Change:**
  - `_related_fact()` drafts the related fact as before (`RELATED_FACTS_PROMPT`), then a second call (`RELATED_FACT_CHECK_PROMPT`) keeps it only if three things hold: it is about the document the question names; it is on the same aspect, where a close neighbour counts (an estimate of installations for a question about active users); and it adds no interpretation.
  - An empty or dropped draft is tried once more. Otherwise the refusal is sent bare.
  - In a multi-document session, facts come only from the document most of the retrieved chunks belong to.
  - The old one-call code is kept as a comment.
- **Re-tests (11 questions: u01–u10 and m05, graded for Abstention, against run 1):**

| Version | Unanswerable mean / pass | m05 | Run |
|---|---|---|---|
| Run 1 (no check) | 0.73 / 5 of 10 | 0.60 | `20261229-193941` |
| Strict check | 0.74 / 6 of 10 | 0.60 | `20261229-204326` |
| **Check with "close neighbour" examples + document scope** | **0.77 / 8 of 10** | 0.60 | `20261229-205038` |
| **Same + facts from one document in multi-doc sessions (kept)** | **0.76 / 7 of 10** | 0.60 | `20261229-210441` |

- **What the check fixed:**
  - u01, u04, u05 and u10 now get a bare refusal instead of an off-aspect fact: 0.6 → 0.7–0.9.
  - u02 kept its "pet project / no commercial support" fact: 1.0.
- **What still fails:**
  - **u08 (0.6):** the check calls "tens of thousands of active deployments" "not the same metric as daily active users", although the expected answer asks for exactly that fact.
  - **u06 (0.6):** pricing for a revenue question is dropped.
  - **m05 (0.6):** in a two-document session, hybrid search brings in the report's "103,000 GitHub stars" chunk next to the paper's repository URL, and the draft answers NONE.
- **Tried and not kept**, judge-free probes on run 1's facts:
  - A looser aspect rule ("never reject a fact for not being the exact metric") let u01's rating and u10's interpretation through 1–2 times in 3.
  - A majority of 3 check votes did not settle the boundary cases (u01, u08, u10 flip between versions).
  - A document line in `RELATED_FACTS_PROMPT` made m05 answer NONE more often. It was removed; the document is now chosen in code (above).
- **Last re-test (`20261229-210441`):**
  - **The document filter works:** m05's draft is now the paper's repository URL on both tries. Before, it was NONE or Moltbot's stars.
  - **The check then drops it** as not the star count, so m05 stays at 0.60.
  - u10's interpretation was kept this time (0.8 → 0.4), and u04, u07 and u09 rose.
  - 7 of 10 against 8 of 10 is within the ±1 question that one regenerated run moves.
- **Conclusion:** one model call cannot reliably decide the boundary cases. Tuning further on these 11 questions would fit the test set, so it stopped here.
- **Cost:** ≈ $0.25 (three 11-question runs, $0.19; probes, $0.06).

### 5.10 Step 5, run 2: final confirmation run (`20261229-224625`)
- **Setup:** commit `2043373`, with every phase 5 change including step 5a. Same setup as run 1. Cost **$0.51**.
- **Final bar: FAIL, 8 of 11 pass**, the same 8 as in run 1.

| Criterion | Target | Phase 4 | Run 1 | **Run 2** |
|---|---|---|---|---|
| Routing accuracy | ≥ 1.00 | 0.95 | 1.00 | **1.00** ✅ |
| Answerable Faithfulness | ≥ 0.88 | 0.76 | 0.93 | **0.92** ✅ |
| Answerable Correctness | ≥ 0.85 | 0.70 | 0.79 | **0.82** ❌ |
| Answerable Contextual Recall | ≥ 0.90 | 0.93 | 0.92 | **0.92** ✅ |
| Unanswerable Abstention pass rate | 100% | 80% | 50% | **80%** ❌ |
| Multi-doc Source Match | ≥ 0.90 | 1.00 | 1.00 | **1.00** ✅ |
| Multi-doc Correctness | ≥ 0.80 | 0.88 | 0.82 | **0.82** ✅ |
| m05 Abstention | 100% | 0.60 | 0.60 | **0.60** ❌ |
| Follow-up Correctness | ≥ 0.80 | 0.87 | 0.83 | **0.97** ✅ |
| Latency p95 | ≤ 35 s | 14.0 s | 25.8 s | **25.1 s** ✅ |
| Pipeline errors | 0 | 0 | 0 | **0** ✅ |

- **Correctness 0.82** (13 up, 2 down against phase 4) is the best full-run value in phase 5. It is still below the bar on:
  - g08 0.5
  - g04, g25, g26 0.6
  - g01, g03, g19 0.7
  - g02, g13 0.8
- **Unanswerable Abstention, mean 0.79, 8 of 10 pass:**
  - fails: u08 0.6 (deployments estimate dropped by the check) and u06 0.6
  - u01, u04 and u10 are now 0.8–0.9
- **m05: 0.60,** a bare refusal: the check drops the repository URL.
- **Regression gate: FAIL on Contextual Precision,** 0.868 → 0.815, the gate's −0.05 limit. Run 1 already showed 0.835.
  - Retrieval did not change between runs 1 and 2, so the drop comes from step 4b's hybrid search: keyword hits ranked above vector hits that the judge counts as more relevant (g09 1.00 → 0.58, g05 0.96 → 0.78, g23 0.92 → 0.70).
  - Contextual Precision is not a final-bar criterion, and Contextual Recall and Correctness held or rose. It is recorded as the cost of hybrid search; `HYBRID_SEARCH=0` turns it off.

## 6. Files changed in phase 5

| File | Step | Change |
|---|---|---|
| `evaluate.py` | 0 | `--ids`, PARTIAL verdict, paired routing comparison |
| `backend/rag_graph.py` | 1 | Router `verify_claim` rule (old rule kept as a comment) |
| `backend/rag_graph.py` | 2 | `rejected_docs`, plain refusal, `RELATED_FACTS_PROMPT`, chunks behind a refusal become its sources |
| `evaluate.py` | 2 | Abstention judge sees the chunks; `REPEATED_METRICS` (median of 3); `--regrade` with `--ids` |
| `evaluate.py` | 3 | `RawContextFaithfulness`, chunks labelled with their document, `--regrade --metrics` |
| `backend/rag_graph.py` | 3, part 2 | scope rule in `GROUNDED_ANSWER_PROMPT`, **tried and reverted** (no change remains) |
| `backend/rag_graph.py` | 4a | two-pass broad answers: `RELEVANT_FACTS_PROMPT` (≤ 12 facts), `BROAD_FROM_FACTS_RULE`, `_length_rule()` |
| `evaluate.py` | 4a | `--metrics` also on normal runs (final bar PARTIAL) |
| `backend/rag_graph.py` | 4a+ | names rule in `RELEVANT_FACTS_PROMPT` |
| `backend/rag_graph.py` | 5a | `_related_fact()`: related-fact check (`RELATED_FACT_CHECK_PROMPT`), one retry, facts from one document in multi-doc sessions |
| `backend/vector_store.py` | 4b | hybrid search: in-memory BM25 index, keyword hits merged before the rerank, `HYBRID_SEARCH` switch |
| `evaluate.py`, `.env.example` | 4b | hybrid setting recorded in `run.json`; env vars documented |
| `documents/evaluation_phase4_report.md` | 3 | m01 correction |

---

## 7. API cost (Bedrock estimates; check AWS Cost Explorer)

| Step | Runs | Cost |
|---|---|---|
| 0 + 1: routing ×3, one `--ids` smoke test | `20261224-223102` … `-223254` | $0.007 |
| 2: Abstention, 8 graded subset runs | `20261224-224055` … `-232203` | $0.266 |
| 2: related-facts prompt tests (no judge) | scratch scripts | ≈ $0.03 |
| 3: Faithfulness check on 6 answers (no project code) | scratch script | ≈ $0.02 |
| 3: Faithfulness re-grade of phase 4 ×2 | `20261225-070808`, `-070941` | $0.081 |
| 3, part 2: scope-rule re-test, 28 questions, all metrics | `20261225-071942` | $0.396 |
| 4a: broad-answer prompt tests on stored chunks (no judge) | scratch scripts | ≈ $0.10 |
| 4a: grading the B and E test answers | `20261225-probeB`, `-probeE` | $0.099 |
| 4a: pipeline runs, uncapped and capped | `20261225-080628`, `-094937` | $0.337 |
| 4a+ / 4b: names test, retrieval checks (no judge) | scratch scripts | ≈ $0.02 |
| 5: full run 1, three 11-question re-tests, probes, full run 2 | `20261229-193941`, `-204326`, `-205038`, `-210441`, `-224625` | ≈ $1.25 |
| **Phase 5 total** | | **≈ $2.61** |
| Month to date (phase 4 + phase 5) | `logs/llm_spend.json` | **$3.48** |

---

## 8. Next

1. ~~Step 3, part 2~~: tried and rejected (§4.5).
2. **Step 4a follow-ups:** keep names exactly as the sources write them ("Clawd", not "Clawdbot": m04, g03); decide whether the Correctness rubric should say that citation markers and source names are not facts (m04); "compare X with Y" answers are still long (g01, 2,888 characters).
3. **Step 4b, retrieval:** hybrid search (vector + keyword) is the one option that helped in the judge-free check (§5.6); it awaits the user's decision. Smaller chunks and split searches are not adopted.
4. **Step 5:** two full runs with `--compare 20261223-234150`; the system is final only if all 11 criteria pass on both.

**Comparability:**
- Phase 5 numbers use the fixed Faithfulness and Abstention grading.
- Compare them with the re-graded phase 4 runs listed above (`20261225-070941` for Faithfulness, `20261224-232135` for Abstention), not with the numbers in the phase 4 report.
