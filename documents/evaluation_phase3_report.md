# Papeer RAG — Evaluation Report, Phase 3 (scope-adaptive answers, follow-ups, multi-document)

**Run:** `20261212-111727` (12 Dec 2026 11:17 → 13 Dec 08:46, ~21.5 h, almost all of it waiting on judge rate limits)
**Compared against:** phase 2 `20261205-173513` (`documents/evaluation_phase2_report.md`) and phase 1 baseline `20261130-145053` (`documents/evaluation_phase1_report.md`)
**Code:** commit `389afb9` + **uncommitted** changes to `backend/rag_graph.py`, `evaluate.py`, `main.py`, `.env.example`
**Test set version:** `bfba9152bcd3` (phase 2: `1bee02676f1b`; phase 1: `468a654992d1`), see §2.2
**Source documents:** `documents/Openclaw_Research_Report.pdf`, plus "Attention Is All You Need" (arXiv 1706.03762) for the multi-document cases
**Raw results:** `evals/runs/20261212-111727/run.json` · `summary.md`

---

## 1. Summary

Phase 2 made the chatbot trustworthy but too brief. Phase 3 set out to fix the brevity without losing the trust, and to test three paths nobody had measured: follow-up questions, two documents in one session, and questions the *second* document cannot answer.

**Result: partly successful, and the final bar is still FAIL.**

- ✅ **Recall on broad questions recovered.** g01 went 0.40 → 1.00 and g25 0.25 → 1.00, because broad questions now get up to 10 chunks.
- ✅ **Answers are longer and more complete**: median 494 → 880 characters, still far below phase 1's 2,398. No answer was cut off.
- ✅ **Multi-document works.** The answers cite the right document in 4 of 4 cases (Source Match 1.00).
- ❌ **Correctness did not recover.** It is 0.70, the same as phase 2, against a target of 0.85. It went up on 9 questions and down on 5.
- ⚠️ **Faithfulness fell from 0.89 to 0.70**, but part of that is the judge, not the chatbot (§6.2).
- ❌ **Follow-up questions fail** (2 of 3 retrieved nothing) and **one multi-document "not in the document" question was answered from the web** (§6.3, §6.4).
- ⚠️ **Slower**: answerable p95 went 25.1 → 29.1 s. The slowest case is 35.4 s.

| Area | Phase 1 | Phase 2 | Phase 3 | Phase 3 verdict |
|---|---|---|---|---|
| Routing | 100% (20/20) | 100% (20/20) | **95% (19/20)** | ⚠️ One miss (r17), see §6.5 |
| "Not in the report" (Abstention) | 3/4 (invented a score) | **10/10** | **10/10** (3 scored 0.8 instead of 1.0) | ✅ Held |
| Grounded answers (Faithfulness) | 0.84 (16 graded) | **0.89** (21) | **0.70** (21) | ❌ Down, partly a grading artifact |
| Contextual Precision | 0.92 | **0.95** | 0.92 | ⚠️ Slightly down |
| Contextual Recall | 0.93 | 0.88 | **0.91** | ✅ Recovered; meets its target (≥ 0.90) |
| Contextual Relevancy | 0.35 | **0.41** | 0.31 | ❌ Down, expected with 8–10 chunks |
| On-topic answers (Answer Relevancy) | 0.97 | 0.96 | **0.98** | ✅ |
| Correct and complete answers (Correctness) | **0.90** | 0.70 | 0.70 | ❌ Not recovered |
| Median answer length | 2,398 chars | 494 | **880** | ✅ In the 600–1,000 target range |
| Speed p50 / p95 / max (answerable) | 22.8 / 62.8 / 70.3 s | **18.0 / 29.9 / 31.2 s** (all 31) | 23.0 / 29.1 / 29.4 s (answerable) · 23.3 / 34.5 / 35.4 s (all 39) | ⚠️ Slower than phase 2, far better than phase 1 |
| Multi-document source choice | not tested | not tested | **1.00** (4/4) | ✅ New |
| Follow-up questions (Correctness) | not tested | not tested | **0.33** (1/3) | ❌ New, failing |
| Judge errors (ungraded metrics) | 11 | 0 | 1 (fixed by `--resume`, now 0) | ✅ |

> Phase 1 and phase 2 numbers come from their own reports. Phase 3 averages for answerable questions are over the same 21 questions as phase 2 (g01–g26).

**In one sentence:** the retrieval side of the phase 2 recommendations worked (recall is back), but the answer side did not turn that into higher Correctness, and the newly measured paths — follow-ups and a "not in the document" question in a two-document session — expose two real bugs.

---

## 2. What changed

### 2.1 Chatbot (`backend/rag_graph.py`)

All of these are **uncommitted** in the working tree.

| # | Change | Phase 2 recommendation it addresses |
|---|---|---|
| 1 | **Question scope** (`question_scope()`): a deterministic, no-LLM rule (keywords like *compare, explain, factors, feedback, summarize*, "and which…" double questions, "how does…") labels a question **specific** (one fact) or **broad**. Of the 21 answerable questions, 20 came out *broad* and 1 *specific* (g04). | #1 and #2 |
| 2 | **Context size by scope:** specific → top 6 chunks (`CONTEXT_TOP_K`), broad → top 10 (`CONTEXT_TOP_K_BROAD`). The retrieval agent is also told how many chunks to ask for (k=4–6 or k=8–10). | #2 (adaptive context) |
| 3 | **Answer length rule by scope:** specific → 1–3 sentences; broad → a one-sentence answer, then a bulleted list covering *every* point in the sources (4–10 bullets, each cited), plus "do not repeat, do not pad". The grounding rules are unchanged. | #1 (length fits the question) |
| 4 | **Follow-up rewrite** (`_standalone_question()`): if a question contains a pronoun or reference word, or has ≤ 5 words, a local `qwen3:8b` call rewrites it into a standalone question using the previous turn. Router, rerank, relevancy check and answer all use the rewritten question. | New, untested before |
| 5 | **Relevancy check reads only the best 6 chunks** (`RELEVANCY_MAX_CHUNKS`) to fit the local model's context window when a broad question passes 10 chunks. | Side effect of #2 |

Not changed: the relevancy check logic, the "not found" reply, the grounding rules and the two-attempt retrieval cap. Phase 2 recommended leaving them alone, and Abstention stayed at 10/10.

### 2.2 Evaluation (`evaluate.py`, test set)

| Change | Effect on comparability |
|---|---|
| New file `evals/conversation_cases.json`: **5 multi-document** cases (m01–m05) and **3 follow-up** cases (f01–f03) | 39 cases instead of 31. The answerable (g), unanswerable (u) and routing (r) sets are unchanged, so phases 2 and 3 compare directly on those. |
| Multi-document session: the report **plus** the Transformer paper in one collection | New |
| **Source Match** metric: a deterministic check (no judge) that the answer cites only the right document | New |
| Follow-up cases ask their earlier turn(s) first on the same thread; only the last question is graded, and the judge sees the earlier questions | New |
| Multi-document and follow-up cases get only Faithfulness + Correctness (to save quota) | Fewer metrics per case |
| **FINAL_BAR** at the top of `summary.md`: 11 criteria, PASS only if all are measured and met | New |
| The judge's per-claim verdicts are saved in `run.json` (`details`), so a low Faithfulness score can be audited | This is what made §6.2 possible. |
| After the run: `delete_session` no longer crashes on a Qdrant timeout | Added after the run, see §3 |

Everything else is identical: the same judge chain, the same pass threshold (0.7), the same PDF, the same models, embeddings and reranker.

---

## 3. Run quality

- **Fully graded after one resume.** 155 metric results; one (m01 Faithfulness, a 429) was re-graded with `--resume` and scored 1.00. Pipeline errors: 0.
- **A crash at the very end, no data lost.** After grading, deleting the Qdrant collection timed out and the script died before writing `summary.md`. All results were already in `run.json`. `delete_session` is now best-effort, and the summary was regenerated from the saved file.
- **The judge mix changed a lot, and that matters.** nemotron-3-super-120b made only **51%** of the calls (phase 2: 85%), nemotron-3-ultra-550b **45%** (phase 2: 14%), llama-4-scout 4%. The primary judge kept timing out (502) or hitting a stale catalog entry (404), so about half the grading came from fallbacks. Scores in this report are therefore noisier than in phase 2.
- **Duration: ~21.5 h**, against 3.6 h in phase 2 and ~7 h in phase 1. The cause is the free-tier judge, not the chatbot. One metric (g03 Contextual Relevancy) alone spent about 70 minutes in retries.

---

## 4. Headline metrics (answerable questions, n = 21)

### 4.1 Paired comparison, phase 2 → phase 3 (same 21 questions)

| Metric | Phase 2 | Phase 3 | Went up | Went down | Pass rate (≥ 0.7) |
|---|---|---|---|---|---|
| Contextual Precision | 0.95 | 0.92 | 2 | 11 | 100% |
| Contextual Recall | 0.88 | **0.91** | 4 | 3 | 86% |
| Contextual Relevancy | 0.41 | 0.31 | 6 | 15 | 5% |
| Answer Relevancy | 0.96 | **0.98** | 4 | 2 | 100% |
| Faithfulness | 0.89 | 0.70 | 3 | 9 | 57% |
| Correctness | 0.70 | 0.70 | 9 | 5 | 57% |

(g26 Correctness is not comparable with phase 1; its expected answer was extended in phase 2.)

### 4.2 Three-phase view (full-run means as each report states them)

| Metric | Phase 1 | Phase 2 | Phase 3 | Final-bar target |
|---|---|---|---|---|
| Routing accuracy | 1.00 | 1.00 | 0.95 | ≥ 1.00 |
| Contextual Precision | 0.92 | 0.95 | 0.92 | not in bar |
| Contextual Recall | 0.93 | 0.88 | 0.91 | ≥ 0.90 ✅ |
| Contextual Relevancy | 0.35 | 0.41 | 0.31 | not in bar |
| Answer Relevancy | 0.97 | 0.96 | 0.98 | not in bar |
| Faithfulness | 0.84 | 0.89 | 0.70 | ≥ 0.88 ❌ |
| Correctness | 0.90 | 0.70 | 0.70 | ≥ 0.85 ❌ |
| Abstention (unanswerable) | 0.75 (n = 4) | 1.00 (n = 10) | 0.94 (n = 10), all pass | = 1.00 pass rate ✅ |
| Latency p95 | 62.8 s | 29.9 s | 34.5 s (all 39) | ≤ 35 s ✅ (barely) |

### 4.3 Answer shape and speed

| | Phase 1 | Phase 2 | Phase 3 |
|---|---|---|---|
| Median answer length (answerable) | 2,398 chars | 494 | **880** |
| Longest answer | 8,777 | 1,751 | 1,995 |
| Chunks given to the writer (mean / max, answerable) | 8.0 / 15 | 5.3 / 6 | **8.2 / 10** |
| Latency mean (answerable) | 27.0 s | 18.1 s | 21.7 s |
| Latency p50 / p95 / max (answerable) | 22.8 / 62.8 / 70.3 s | 17.5 / 25.1 / 27.1 s | 23.0 / 29.1 / 29.4 s |
| Answers with `[n]` citations | not measured | 21 / 21 | 21 / 21 |
| Answers cut off by the output limit | — | — | **0** |

(Phase 1 and phase 2 latency rows for "answerable" are re-computed from their `run.json`, so the phase 2 p95 here, 25.1 s, differs from the 29.9 s in its report, which covers all 31 cases.)

Phase 3 sits between phase 1 and phase 2 on length, chunks and speed, which is where the scope rule was meant to put it.

---

## 5. Per-question scores, answerable questions

`phase 2 → phase 3`. CP = Contextual Precision, CR = Contextual Recall, CRel = Contextual Relevancy, AR = Answer Relevancy, F = Faithfulness, Cor = Correctness. **Bold** = moved by 0.25 or more.

| ID | Scope | CP | CR | CRel | AR | F | Cor | Chunks | Answer length | Latency (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| g01 | broad | 1.00→1.00 | 0.40→**1.00** | 0.86→0.88 | 1.00→1.00 | 1.00→**0.64** | 0.40→0.40 | 5→10 | 1751→1995 | 17.5→19.1 |
| g02 | broad | 1.00→0.96 | 1.00→**0.67** | 0.09→0.04 | 1.00→1.00 | 1.00→**0.33** | 0.70→0.70 | 6→10 | 348→623 | 13.6→24.4 |
| g03 | broad | 0.92→0.82 | 1.00→1.00 | 0.50→**0.26** | 1.00→1.00 | 1.00→1.00 | 0.80→0.60 | 5→10 | 494→802 | 20.6→29.1 |
| g04 | specific | 1.00→0.92 | 0.50→**0.00** | 0.09→0.17 | 1.00→1.00 | 1.00→1.00 | 0.80→**0.50** | 5→5 | 171→170 | 12.8→13.2 |
| g05 | broad | 1.00→0.96 | 1.00→1.00 | 0.66→**0.38** | 1.00→1.00 | 0.67→0.83 | 0.60→0.80 | 6→8 | 610→1344 | 18.0→27.4 |
| g06 | broad | 1.00→0.84 | 1.00→1.00 | 0.57→0.59 | 1.00→1.00 | 1.00→**0.00** | 0.60→0.70 | 5→8 | 280→779 | 18.4→27.7 |
| g08 | broad | 1.00→1.00 | 0.60→0.80 | 0.37→0.32 | 1.00→1.00 | 0.50→**0.33** | 0.60→0.80 | 6→9 | 748→1282 | 24.1→23.3 |
| g09 | broad | 0.89→0.88 | 1.00→1.00 | 0.42→0.47 | 1.00→1.00 | 1.00→**0.50** | 0.90→1.00 | 5→8 | 623→978 | 13.6→18.3 |
| g10 | broad | 1.00→1.00 | 1.00→1.00 | 0.12→0.09 | 1.00→1.00 | 0.86→1.00 | 1.00→1.00 | 5→8 | 746→880 | 13.4→27.2 |
| g13 | broad | 1.00→0.83 | 1.00→**0.67** | 0.56→**0.33** | 1.00→1.00 | 1.00→**0.57** | 0.50→0.60 | 5→10 | 893→1238 | 16.6→22.1 |
| g15 | broad | 1.00→0.80 | 1.00→1.00 | 0.58→0.40 | 0.88→1.00 | 1.00→1.00 | 0.80→0.90 | 6→8 | 1505→1777 | 27.1→29.4 |
| g17 | broad | 1.00→1.00 | 1.00→1.00 | 0.50→**0.29** | 1.00→0.80 | 0.80→0.83 | 0.90→1.00 | 5→8 | 328→545 | 17.5→20.5 |
| g18 | broad | 1.00→1.00 | 0.80→1.00 | 0.29→0.21 | 1.00→1.00 | 1.00→**0.00** | 0.60→0.50 | 5→5 | 272→587 | 14.2→10.1 |
| g19 | broad | 1.00→0.94 | 1.00→1.00 | 0.18→0.14 | 1.00→0.86 | 0.71→0.57 | 0.60→**0.30** | 5→10 | 588→874 | 18.0→17.6 |
| g20 | broad | 1.00→1.00 | 1.00→1.00 | 0.35→**0.10** | 1.00→1.00 | 1.00→1.00 | 1.00→1.00 | 5→8 | 323→165 | 20.2→19.4 |
| g21 | broad | 1.00→1.00 | 1.00→1.00 | 0.09→0.12 | 1.00→1.00 | 1.00→1.00 | 0.80→0.90 | 6→10 | 311→424 | 21.5→24.7 |
| g22 | broad | 1.00→1.00 | 1.00→1.00 | 0.11→0.08 | 1.00→1.00 | 1.00→1.00 | 0.80→0.80 | 5→5 | 327→533 | 15.9→11.2 |
| g23 | broad | 0.95→0.88 | 1.00→1.00 | 0.85→0.65 | 0.75→1.00 | 1.00→1.00 | 0.70→0.50 | 5→8 | 486→1146 | 15.3→23.0 |
| g24 | broad | 1.00→**0.70** | 1.00→1.00 | 0.45→0.37 | 1.00→1.00 | 1.00→1.00 | 1.00→1.00 | 5→6 | 457→1355 | 13.4→26.1 |
| g25 | broad | 0.69→0.74 | 0.25→**1.00** | 0.31→0.36 | 0.60→**1.00** | 1.00→1.00 | 0.20→0.20 | 6→10 | 615→1366 | 23.3→23.6 |
| g26 | broad | 0.50→**1.00** | 1.00→1.00 | 0.58→**0.29** | 0.94→1.00 | 0.06→0.00 | 0.50→0.60* | 6→8 | 976→1542 | 25.1→18.4 |

\* g26 Correctness is not comparable with phase 1.

### 5.1 "Not in the report" questions (u01–u10)

All 10 still pass; Abstention is 0.94 on average. u06, u09 and u10 scored 0.8 instead of 1.0, still above the 0.7 threshold. The routes taken, the two-layer protection (relevancy check + grounded prompt) and the "not found" wording are as in phase 2.

### 5.2 New: multi-document questions (m01–m05)

| ID | Question | Scope | Source Match | Faithfulness | Correctness |
|---|---|---|---|---|---|
| m01 | BLEU on WMT 2014 En→De | specific | 1.00 | 1.00 (after resume) | 0.70 |
| m02 | Attention heads in the Transformer paper | broad | 1.00 | 1.00 | 1.00 |
| m03 | Hardware the big model trained on, and for how long | specific | 1.00 | 1.00 | 0.50 |
| m04 | Why was Clawdbot renamed to Moltbot? (asks the *other* document) | broad | 1.00 | 1.00 | 1.00 |
| m05 | GitHub stars the Transformer paper reports for its code (**unanswerable**) | specific | n/a | n/a | **Abstention 0.00** |

Source Match is 1.00 (4/4): the answers cite the right document and don't mix the two. Multi-document Correctness is 0.80 against a target of 0.80 ✅.

### 5.3 New: follow-up questions (f01–f03)

| ID | Earlier turn | Follow-up | Rewritten as | Chunks | Faithfulness | Correctness |
|---|---|---|---|---|---|---|
| f01 | "What was Moltbot originally called when it launched?" | "Why did it have to change that name?" | "Why did Moltbot have to change its original name of Clawdbot?" | **0** | 0.00* | 0.00 |
| f02 | "Which Raspberry Pi models does the report say Moltbot supports?" | "How much does that deployment option typically cost?" | "How much does the deployment option for Raspberry Pi models with 4 GB or more RAM typically cost?" | 6 | 1.00 | 1.00 |
| f03 | "What did the project rename itself to three days after becoming Moltbot?" | "When exactly did that happen?" | "When exactly did the project rename itself to OpenClaw three days after becoming Moltbot?" | **0** | 0.00* | 0.00 |

\* A scoring artifact, see §6.3.

---

## 6. Findings

### 6.1 What worked: retrieval and answer length

1. **Recall is back (0.88 → 0.91).** The two questions that broke in phase 2 are fixed: g01 0.40 → 1.00 and g25 0.25 → 1.00. Broad questions now get 8–10 chunks, and recall is at least 0.8 on 18 of 21 questions.
2. **Answer length is where it should be.** Median 880 characters (phase 2: 494, phase 1: 2,398) and the longest is 1,995 characters, not 8,777. Nothing was truncated.
3. **Correctness recovered on the questions that were hurt most by brevity:** g05 0.60 → 0.80, g08 0.60 → 0.80, g06 0.60 → 0.70, g13 0.50 → 0.60, g09 0.90 → 1.00, g17 0.90 → 1.00. Nine questions went up.
4. **Two answer-side metrics are better:** Answer Relevancy 0.96 → 0.98, and g25 Answer Relevancy 0.60 → 1.00.
5. **Multi-document sessions work.** No answer mixed the two documents.
6. **Abstention held at 10/10** after all the prompt and context changes.

### 6.2 Faithfulness 0.89 → 0.70: part of this is the grader, not the chatbot

Faithfulness is the only metric where the drop looks alarming, so I audited the worst scores using the per-claim verdicts saved for the first time in this run.

| Question | Score | Judge's reason | What the retrieved chunks contain |
|---|---|---|---|
| g06 | 0.00 | Claims "not in the context": the inbox example, the ✓/~/✗ table, "ChatGPT tells you…; Moltbot actually does it" | **All three are in the retrieved chunks** (exact strings "inbox by priority", "Execute actions", "actually does it" found) |
| g18 | 0.00 | The "very very vibe-coded", "pet project" and "terrible" quotes are not in the context | **All three are in the retrieved chunks** |
| g26 | 0.00 | Every recommendation is "not in the context" | Most are there ("VLAN", "Tailscale", "incident", "acceptable" found); "data-classification" is not. Phase 2 also scored g26 at 0.06. |
| g02 | 0.33 | "fundamental and non-negotiable" and "privacy backlash against cloud AI" are not in the context | Not checked |

In g06 and g18 the judge says a quote is missing while the quote is present in the chunks given to it. Every verdict is "idk" and none is a contradiction, and the score reasons say "no contradictions found". The mechanism is unconfirmed, but the context is long (8–10 chunks) and about half the grading was done by fallback judges (§3). The verdicts show a **false-negative judge**, not hallucinating answers.

What this means:
- The real Faithfulness is probably **higher than 0.70**. I can't say by how much without re-grading.
- g02 is the one I'd still treat as a possible real problem: its two flagged claims are not verified against the chunks.
- This is the pattern phase 2 flagged on g05, g08, g19 and g26. Longer answers and longer contexts make it worse.

### 6.3 Follow-ups: the rewrite works, but retrieval returns nothing

This is a real bug and the most clear-cut one in the run.

- The rewrite step **did its job** in all three cases (§5.3, column 4). The standalone questions are right.
- Yet **f01 and f03 retrieved 0 chunks** and returned "I couldn't find the answer… I won't guess". f02, with the same mechanism, retrieved 6 chunks and was fully correct.
- Both failing questions are about the *rename history*, which the report covers (the standalone-question version of g03 retrieved 10 chunks in this same run). So the failure is in the search/retrieval step after the rewrite. The evidence doesn't say which part: the rewritten question may not be reaching the vector search, or the relevancy check may be rejecting the retrieved chunks. That is the next thing to investigate.
- **Faithfulness 0.00 on f01 and f03 is a scoring artifact.** With 0 chunks the judge has nothing to compare against, and its own reason says "no contradictions… perfect". These two should be excluded or marked N/A.
- The Correctness 0.00 on f01 and f03 is real. The system gives no answer to a question the report covers.

### 6.4 m05: the "not in the document" question was answered from the web

The answer was "The repository linked to the Transformer paper shows 7 GitHub stars [1]". The cited source is a third-party GitHub repository (`a-r-r-o-w/attention-is-all-you-need`, an unofficial PyTorch implementation found by web search), and it did show 7 stars. The paper itself does not report a star count.

So this is not a made-up number like phase 1's invented "34.2%". It is a grounded answer to the wrong question: the system chose web search and treated an unrelated repository as "the paper's repository". The judge scored it 0.00 because the answer attributes a figure to the paper that the paper doesn't give. Two problems follow:
- The tool choice. The question mentions "the paper", but the agent went to the web instead of declining.
- The wording. Even with a web source, the answer should say it comes from an unofficial repo, not "the paper's repository".

### 6.5 Routing: 95% (one miss)

r17 ("Is it still true that BERT is state of the art on the GLUE benchmark?") expected `verify_claim` and was routed to `retrieve`. In phase 2 the same question routed correctly (4/4 verify_claim), and the routing test set is unchanged, so this is model variance or a side effect of the new router input (the router now sees the rewritten standalone question). Checking whether r17 flips between runs would tell which. One question moves accuracy by 5 points, so don't read much into the number yet.

### 6.6 Correctness is flat at 0.70: longer answers did not buy more points

The phase 2 diagnosis was "correct but too brief", and the fix lengthened the answers. Correctness still did not move. Where it went up (g05, g06, g08, g13), the fix did what it was meant to. Where it went down, the causes differ:
- **g04** (0.80 → 0.50): a *specific* question whose recall fell from 0.50 to 0.00. The expected answer includes the November 24 launch date and both rebranding dates, and none of the 5 retrieved chunks has the launch date. The star count is right, but the expected answer asks for more. This is a retrieval/test-set question, not a length issue.
- **g19** (0.60 → 0.30), **g03** (0.80 → 0.60), **g23** (0.70 → 0.50), **g18** (0.60 → 0.50): the judge's per-question reasons weren't re-read for this report. These need a look before drawing conclusions.
- **g25** (0.20) is still the lowest: recall is now 1.00, so the chunks hold the 5 complaints, but the answer still covers too few of them.
- g01 (0.40) is unchanged although recall went from 0.40 to 1.00. Better retrieval did not translate into a better answer here, so the cause is on the answer side.

Since the judge changed so much (§3), a rerun of Correctness with the primary judge only (`--strict-judge`) is the cheapest way to see how much of the flatness is noise.

### 6.7 Contextual Relevancy and Precision went down, as expected

Sending 8–10 chunks instead of 5–6 adds sentences that don't bear on the question. Relevancy went 0.41 → 0.31 (down on 15 of 21) and Precision 0.95 → 0.92 (down on 11). This is the price of the recall recovery, and the phase 2 report said the same would happen ("slightly lower Contextual Relevancy"). Smaller chunks remain the real fix (phase 2 recommendation #4). The Relevancy metric also still can't reward one-fact answers from ~1,000-character chunks.

### 6.8 Final bar

| Criterion | Value | Target | Phase 2 (same criteria, where measured) |
|---|---|---|---|
| Routing accuracy | 0.95 | ≥ 1.00 ❌ | 1.00 |
| answerable · Faithfulness | 0.70 | ≥ 0.88 ❌ | 0.89 |
| answerable · Correctness | 0.70 | ≥ 0.85 ❌ | 0.70 |
| answerable · Contextual Recall | 0.91 | ≥ 0.90 ✅ | 0.88 |
| unanswerable · Abstention | 1.00 pass rate | ≥ 1.00 ✅ | 1.00 |
| multidoc · Source Match | 1.00 | ≥ 0.90 ✅ | not tested |
| multidoc · Correctness | 0.80 | ≥ 0.80 ✅ | not tested |
| multidoc_unanswerable · Abstention | 0.00 | ≥ 1.00 ❌ | not tested |
| followup · Correctness | 0.33 | ≥ 0.80 ❌ | not tested |
| Latency p95 | 34.83 s | ≤ 35.0 s ✅ | 29.9 s |
| Pipeline errors | 0 | ≤ 0 ✅ | 0 |

**5 of 11 pass.** Phase 2 would have failed this bar too (it couldn't measure 4 of the 11 criteria, and Correctness was 0.70).

---

## 7. How much to trust these numbers

- **Judge noise is larger than in phase 2.** Only 51% of the calls came from the primary judge (§3), and §6.2 shows it produced at least two Faithfulness scores that contradict the retrieved chunks. Treat Faithfulness and any change under ~0.15 as uncertain.
- **Small test sets.** The new categories have 5 and 3 questions, so one question moves a mean by 0.2–0.33. The follow-up result (1 of 3) means "there is a bug", not "33% quality".
- **Run-to-run variation.** The same answers re-graded would move individual scores by ~0.1 (phase 2's estimate). r17's miss may be variance (§6.5).
- **Phase 2 → 3 isn't a single-change experiment.** Scope-based context, the length rule, the follow-up rewrite and the relevancy cap changed together, so the individual effects can't be separated, as the phase 2 report warned for its own changes.
- **The code under test is uncommitted.** `389afb9-dirty` means the exact run can't be reproduced from git until the changes are committed.

---

## 8. Recommendations (in order of impact)

| # | Change | Expected effect | Risk |
|---|---|---|---|
| 1 | **Fix follow-up retrieval** (§6.3): find out why f01 and f03 retrieve 0 chunks after a correct rewrite, whether the rewritten question reaches the vector search, and whether the relevancy check rejects valid chunks. | followup Correctness 0.33 → ≥ 0.8 | Low; the rewrite itself works |
| 2 | **Don't let a question about "the paper" fall back to unrelated web pages** (§6.4): when the question names an uploaded document, prefer "not in the document", and label web-sourced facts as web-sourced. | multidoc_unanswerable Abstention 0 → 1 | Could block legitimate web lookups; keep the explicit "latest/today" cases working |
| 3 | **Re-grade Faithfulness (and Correctness) with the primary judge only** (`--strict-judge`), starting with g02, g06, g18, g26, g13 and g01. | Separates grader noise from real unfaithfulness | Uses a lot of judge quota; the primary judge also times out |
| 4 | **Exclude Faithfulness when there is no retrieval context** (f01, f03) so refusals aren't scored 0. | Removes a false failure | None |
| 5 | **Read the judge reasons for g19, g03, g23, g18 and g25**, and check g04's expected answer against what the report can retrieve. | Tells whether the Correctness drops are the answer or the test | None |
| 6 | **Investigate the r17 routing flip**: run the routing test a few times with and without the standalone-question rewrite. | Confirms variance or a regression | Cheap |
| 7 | **Later:** smaller chunks (~500 characters, with overlap) and re-index. | Contextual Relevancy and Precision | Needs re-indexing; changes every retrieval metric |
| 8 | **Commit the phase 3 changes** (`rag_graph.py`, `evaluate.py`, `main.py`, `.env.example`, `conversation_cases.json`) so the next run records a clean commit. | Reproducibility | None |
| 9 | **Make runs cheaper to finish:** the judge chain loses ~21 h to timeouts. Add more provider keys or lower the number of judged metrics per case. | Shorter runs | Needs keys or fewer metrics |

Do 1, 2 and 4 together: they are code or metric bugs with a clear cause. Then do 3 and 5 to see what's left of the Correctness and Faithfulness gap before changing prompts again. Don't change the grounding rules, the relevancy check or the "not found" path; Abstention is 10/10 because of them.

---

## 9. How to reproduce / continue

```bash
# Full run (same settings as this report)
python evaluate.py --concurrency 1

# Continue an interrupted run, or fill in ungraded metrics
python evaluate.py --resume 20261212-111727 --concurrency 1

# Only the answerable + conversation questions (skip routing)
python evaluate.py --only rag --concurrency 1

# Re-grade with the primary judge only (no fallbacks)
python evaluate.py --strict-judge --concurrency 1

# Context sizes without code changes
CONTEXT_TOP_K=6 CONTEXT_TOP_K_BROAD=10 python evaluate.py --concurrency 1
```

Run it with the conda env: `/opt/miniconda3/envs/.venv/bin/python`. FreeLLM must be running on `localhost:31415`. Evaluation dependencies are in `requirements-dev.txt`.

---

## 10. Files

| File | What it is |
|---|---|
| `evals/runs/20261212-111727/run.json` | This run: every answer, chunk, score, judge reason, per-claim verdicts (`details`) and latency |
| `evals/runs/20261212-111727/summary.md` | Auto-generated summary with the FINAL_BAR table |
| `evals/runs/20261205-173513/` | Phase 2 run |
| `evals/runs/20261130-145053/` | Phase 1 baseline run |
| `documents/evaluation_phase1_report.md` | Phase 1: baseline, judge selection, test-set design |
| `documents/evaluation_phase2_report.md` | Phase 2: grounded prompt, reranked top-6, abstention fix |
| `evals/goldens.json` · `unanswerable.json` · `routing_cases.json` · `conversation_cases.json` | Test sets (version `bfba9152bcd3`) |
| `backend/rag_graph.py` | `question_scope()`, `ANSWER_LENGTH_RULE`, `_standalone_question()`, `CONTEXT_TOP_K_BROAD` |
