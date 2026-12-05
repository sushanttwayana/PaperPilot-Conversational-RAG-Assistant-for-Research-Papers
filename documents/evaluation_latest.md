# Papeer RAG — Evaluation Report (after round-2 changes)

**New run:** `20261205-173513` (5 Dec 2026, 17:35 → 21:13, ~3.6 h)
**Compared against:** baseline run `20261130-145053` (see `documents/evaluation_previous.md`)
**Code:** commit `f390b23` ("fixes on top 4 failures from previous evaluation"), clean working tree
**Test set version:** `1bee02676f1b` (baseline: `468a654992d1`; see §3)
**Source document:** `documents/Openclaw_Research_Report.pdf` (Moltbot / OpenClaw report, 34 pages)
**Raw results:** `evals/runs/20261205-173513/run.json` · `summary.md`

---

## 1. Summary

The round-2 changes did what they were meant to do. The answers are now short, cited and grounded in the report. The chatbot no longer invents answers to questions the report doesn't cover, and the slowest responses take half as long.

They also had one clear cost: **the answers are now too short.** Correctness dropped from 0.89 to 0.72. It went down on 16 of 19 questions and up on none. In every case the judge's reason is the same: the answer is right but leaves out facts the report gives. Nothing it says is wrong. The rule "answer in 2–6 sentences" fixed the over-long, padded answers but went too far in the other direction. Keeping only 6 context chunks also cost recall on the two broadest questions.

| Area | Baseline | New | Verdict |
|---|---|---|---|
| Routing | 100% (20/20) | 100% (20/20) | ✅ Unchanged |
| Saying "not in the report" | 3/4 (one invented score) | **10/10** | ✅ Fixed |
| Grounded answers (Faithfulness) | 0.84 (16 graded) | **0.89** (21 graded) | ✅ Better |
| Contextual Precision | 0.92 | **0.95** | ✅ Better |
| Contextual Relevancy | 0.35 | **0.41** | ⚠️ Better, still the weakest metric |
| Contextual Recall | 0.93 | 0.88 | ⚠️ Slightly worse (2 broad questions) |
| On-topic answers (Answer Relevancy) | 0.97 | 0.96 | ✅ Unchanged |
| **Correct and complete answers** | **0.90** (90% pass) | **0.70** (57% pass) | ❌ **Regression: answers too short** |
| Speed p50 / p95 / max | 22.8 / 62.8 / 70.3 s | **18.0 / 29.9 / 31.2 s** | ✅ Much better |
| Judge errors (ungraded metrics) | 11 | **0** | ✅ Fully graded run |
| Pipeline errors | 1 (u03, Qdrant disconnect) | **0** | ✅ |

**In one sentence:** the system is now trustworthy (it doesn't make things up, and it says so when the report lacks the answer) but too brief. The next fix is to let the answer length depend on the question (§8).

---

## 2. What changed between the two runs

### 2.1 Chatbot (`backend/rag_graph.py`, `app.py`)

| # | Change | Problem it targeted |
|---|---|---|
| 1 | **Grounded answer prompt:** use only the numbered sources, no outside knowledge, say plainly when the answer is missing, never guess numbers, 2–6 sentences, cite as `[n]` | Invented "34.2%" score; answers 4× too long and padded with general knowledge |
| 2 | **Relevancy check rewritten as a sufficiency check:** "same topic is not enough"; reads all chunks (1,200 chars each) instead of the first 300 chars of 3 | The check never rejected anything in the baseline |
| 3 | **Context selection:** rerank everything retrieved against the user's question and keep the top 6 (`CONTEXT_TOP_K=6`) | Up to 15 chunks (many off-topic) reached the answer writer |
| 4 | **Search cap no longer bypasses the relevancy check**; at most 2 retrieval attempts | 13/25 questions hit the cap and skipped the check |
| 5 | **The user's original question drives rerank, check and answer**, not the rewritten query | Answers drifted after a query rewrite |
| 6 | **Specific "not found" reply** that quotes the question and says it won't guess | Generic, unhelpful refusal |
| 7 | **Citations normalised** (gpt-oss's `【1†L1-L3】` → `[1]`) and a **"📚 Sources" list** under each answer in the app | `[1]` meant nothing to the user |
| 8 | **Chat history reload shows only real messages** (hides tool calls, rewrites, "DONE") | Internal messages appeared as chat turns |

Items 7 and 8 are UI changes. The evaluation doesn't measure them, but the run confirms citations work: **21 of 21** answers contain `[n]` citations.

### 2.2 Evaluation (`evaluate.py`, test set)

| Change | Effect on comparability |
|---|---|
| 5 new "not in report" questions (u06–u10: revenue, MMLU, daily active users, GPU, headquarters) | Abstention is now measured on 10 questions instead of 4. Compare u01–u05 directly. |
| Unanswerable questions graded by **Abstention only** (Faithfulness removed) | The baseline's "unanswerable · Faithfulness" row no longer exists. Faithfulness on a refusal is not meaningful. |
| g26's expected answer extended with §13.4's operational and governance controls | **g26 Correctness is not comparable**. Excluded from conclusions. |
| u08's expected answer now mentions the "tens of thousands of active deployments" estimate | Abstention only; no effect on scores |
| Judge settings unchanged (nemotron-3-super-120b primary, same fallbacks, not strict) | Same grader, so the metrics are comparable |

Everything else is identical: same models, embeddings, reranker, pass threshold (0.7) and source PDF.

---

## 3. Run quality

- **Fully graded:** 0 judge errors and 0 pipeline errors, against 11 ungraded metrics and 1 crashed question in the baseline.
- **Judge mix:** nemotron-3-super-120b 336 calls (85%), nemotron-3-ultra-550b 55 (14%), llama-4-scout 4 (1%). The baseline's mix was 93% / 6% / 2%. Mixing judges adds some noise. Every Correctness score in §5 except g26's came from the primary judge.
- **Duration:** 3.6 h, against 7 h for the baseline. The answers are shorter, so there were fewer claims to grade.

---

## 4. Headline metrics

### 4.1 Full-run means (as in `summary.md`)

| Metric | Baseline n | Baseline mean | Baseline pass | New n | New mean | New pass |
|---|---|---|---|---|---|---|
| Contextual Precision | 20 | 0.92 | 95% | 21 | 0.95 | 90% |
| Contextual Recall | 19 | 0.93 | 90% | 21 | 0.88 | 81% |
| Contextual Relevancy | 20 | 0.35 | 10% | 21 | 0.41 | 10% |
| Answer Relevancy | 21 | 0.97 | 100% | 21 | 0.96 | 95% |
| Faithfulness | 16 | 0.84 | 88% | 21 | 0.89 | 86% |
| Correctness | 19 | 0.90 | 90% | 21 | 0.70 | 57% |
| Abstention (unanswerable) | 4 | 0.75 | 75% | 10 | 1.00 | 100% |

### 4.2 Paired comparison (same questions, graded in both runs)

This is the fairer comparison. The baseline was missing grades on several questions, so the full-run means above cover different questions.

| Metric | n | Baseline | New | Went up | Went down |
|---|---|---|---|---|---|
| Contextual Precision | 20 | 0.91 | **0.95** | 6 | 2 |
| Contextual Recall | 19 | 0.93 | 0.88 | 1 | 3 |
| Contextual Relevancy | 20 | 0.35 | **0.41** | 14 | 6 |
| Answer Relevancy | 21 | 0.97 | 0.96 | 3 | 3 |
| Faithfulness | 16 | 0.84 | **0.90** | 10 | 1 |
| Correctness | 19 | 0.89 | **0.72** | **0** | **16** |

### 4.3 Answer shape and speed

| | Baseline | New |
|---|---|---|
| Median answer length (answerable) | 2,398 chars | **494 chars** |
| Longest answer | 8,777 chars | 1,751 chars |
| Context chunks given to the writer (mean / max) | 8.0 / 15 | **5.3 / 6** |
| Latency mean | 27.0 s | **20.0 s** |
| Latency p50 / p95 / max | 22.8 / 62.8 / 70.3 s | **18.0 / 29.9 / 31.2 s** |
| Answers with `[n]` citations | not measured | 21 / 21 |

The expected answers in the test set have a median of ~557 characters. Baseline answers were 4× too long; new answers are slightly *shorter* than the expected answers. That gap is the Correctness regression.

---

## 5. Per-question scores

`baseline → new`. CP = Contextual Precision, CR = Contextual Recall, CRel = Contextual Relevancy, AR = Answer Relevancy, F = Faithfulness, Cor = Correctness. "err" = not graded in the baseline (judge error).

| ID | CP | CR | CRel | AR | F | Cor | Answer length | Chunks | Latency (s) |
|---|---|---|---|---|---|---|---|---|---|
| g01 | 1.00→1.00 | 1.00→**0.40** | 0.72→0.86 | 1.00→1.00 | err→1.00 | 0.50→0.40 | 6592→1751 | 9→5 | 20.7→17.5 |
| g02 | 0.70→1.00 | 1.00→1.00 | 0.03→0.09 | 1.00→1.00 | 0.92→1.00 | 0.80→0.70 | 1250→348 | 15→6 | 42.4→13.6 |
| g03 | 0.89→0.92 | 1.00→1.00 | 0.18→0.50 | 1.00→1.00 | 0.80→1.00 | 0.90→0.80 | 1715→494 | 10→5 | 23.1→20.6 |
| g04 | 1.00→1.00 | 0.50→0.50 | 0.26→0.09 | 1.00→1.00 | 1.00→1.00 | 0.90→0.80 | 93→171 | 5→5 | 8.1→12.8 |
| g05 | 1.00→1.00 | 1.00→1.00 | 0.58→0.66 | 1.00→1.00 | 1.00→**0.67** | 1.00→**0.60** | 4293→610 | 6→6 | 53.1→18.0 |
| g06 | 1.00→1.00 | 0.67→1.00 | 0.84→0.57 | 1.00→1.00 | 1.00→1.00 | 1.00→**0.60** | 2458→280 | 5→5 | 10.6→18.4 |
| g08 | 0.87→1.00 | 0.80→0.60 | 0.28→0.37 | 1.00→1.00 | err→**0.50** | 0.90→**0.60** | 8777→748 | 12→6 | 62.8→24.1 |
| g09 | 0.92→0.89 | 1.00→1.00 | 0.18→0.42 | 1.00→1.00 | 0.93→1.00 | 1.00→0.90 | 2375→623 | 11→5 | 21.2→13.6 |
| g10 | 1.00→1.00 | 1.00→1.00 | 0.17→0.12 | 1.00→1.00 | 0.64→0.86 | 1.00→1.00 | 2204→746 | 5→5 | 24.1→13.4 |
| g13 | 1.00→1.00 | 1.00→1.00 | 0.55→0.56 | 0.77→1.00 | err→1.00 | err→**0.50** | 4568→893 | 5→5 | 41.6→16.6 |
| g15 | err→1.00 | err→1.00 | 0.49→0.58 | 0.87→0.88 | 0.91→1.00 | 1.00→0.80 | 3483→1505 | 9→6 | 11.2→27.1 |
| g17 | 1.00→1.00 | 1.00→1.00 | 0.38→0.50 | 0.71→1.00 | 0.71→0.80 | 1.00→0.90 | 949→328 | 5→5 | 25.4→17.5 |
| g18 | 1.00→1.00 | err→0.80 | err→0.29 | 1.00→1.00 | 1.00→1.00 | 0.80→**0.60** | 1056→272 | 8→5 | 34.8→14.2 |
| g19 | 1.00→1.00 | 1.00→1.00 | 0.19→0.18 | 1.00→1.00 | err→0.71 | err→**0.60** | 4517→588 | 8→5 | 11.9→18.0 |
| g20 | 1.00→1.00 | 1.00→1.00 | 0.07→0.35 | 1.00→1.00 | 1.00→1.00 | 1.00→1.00 | 3468→323 | 5→5 | 38.5→20.2 |
| g21 | 1.00→1.00 | 1.00→1.00 | 0.07→0.09 | 1.00→1.00 | 0.78→1.00 | 1.00→0.80 | 721→311 | 12→6 | 22.8→21.5 |
| g22 | 1.00→1.00 | 1.00→1.00 | 0.11→0.11 | 1.00→1.00 | 0.79→1.00 | 1.00→0.80 | 1935→327 | 5→5 | 8.8→15.9 |
| g23 | 0.92→0.95 | 1.00→1.00 | 0.67→0.85 | 1.00→0.75 | 0.93→1.00 | 1.00→0.70 | 2398→486 | 5→5 | 19.5→15.3 |
| g24 | 0.92→1.00 | 1.00→1.00 | 0.54→0.45 | 1.00→1.00 | 1.00→1.00 | 1.00→1.00 | 1406→457 | 5→5 | 23.8→13.5 |
| g25 | 0.88→**0.69** | 0.75→**0.25** | 0.40→0.31 | 1.00→**0.60** | err→1.00 | 0.40→**0.20** | 4517→615 | 11→6 | 35.4→23.3 |
| g26 | 0.20→0.50 | 1.00→1.00 | 0.34→0.58 | 1.00→0.94 | 0.00→**0.06** | 0.80→0.50* | 6744→976 | 12→6 | 22.1→25.1 |

\* g26 Correctness is not comparable because its expected answer was extended (§2.2).

### 5.1 "Not in the report" questions

| ID | Question topic | Baseline | New | How it declined |
|---|---|---|---|---|
| u01 | SWE-bench score | ❌ invented "34.2%" | ✅ | Relevancy check rejected twice → "not found" reply |
| u02 | Employee count | ✅ | ✅ | "not found" reply |
| u03 | Funding raised | crashed (Qdrant) | ✅ | "not found" reply |
| u04 | Interface languages | ✅ | ✅ | Answer writer: "does not mention any languages other than English" |
| u05 | SOC 2 / ISO 27001 | ✅ | ✅ | "not found" reply |
| u06 | 2025 revenue | new | ✅ | "not found" reply |
| u07 | MMLU score | new | ✅ | "not found" reply |
| u08 | Daily active users | new | ✅ | Answer writer: "does not provide a figure" |
| u09 | Required GPU | new | ✅ | "not found" reply |
| u10 | Headquarters | new | ✅ | "not found" reply |

The two layers of protection both work. In 8 of 10 cases the relevancy check stopped the question before an answer was written. In the other 2 (u04, u08), the check let the chunks through as close enough, and the answer writer still declined because of the grounded prompt.

---

## 6. Findings

### 6.1 What improved, and why

1. **No more invented answers (Abstention 0.75 → 1.00, 10/10).** u01 used to produce a made-up benchmark score with a different number each time. It now gets a clear refusal. Changes 1, 2 and 4 caused this: the sufficiency check now sees enough text to decide, the search cap no longer skips it, and the prompt forbids guessing numbers.
2. **Answers stick to the report (Faithfulness 0.84 → 0.90, up on 10 of 16 paired questions, down on 1).** With no room for padding, the general-knowledge filler that lowered faithfulness is gone.
3. **Less noise reaches the answer writer (Contextual Relevancy 0.35 → 0.41, up on 14 of 20; Precision 0.91 → 0.95).** Reranking and keeping the top 6 removed the off-topic tail: the maximum dropped from 15 chunks to 6.
4. **Much faster and more predictable.** p95 halved from 62.8 s to 29.9 s, and the worst case dropped from 70 s to 31 s. Short answers are cheaper to generate, and the old 50–70 s outliers (g05, g08) came from very long answers. Refusals are now the slowest path (25–31 s), because they do two retrieval rounds and two checks before giving up. That's acceptable.
5. **A clean, fully graded run.** 0 judge errors and 0 crashes. The shorter answers also made grading cheaper, so the run took 3.6 h instead of 7 h.

### 6.2 The regression: correct but incomplete answers

**Correctness 0.89 → 0.72; down on 16 of 19 paired questions, up on none.**

The judge's reasons all follow one pattern: *"correctly captures the core… but omits several key facts from the expected output."* Examples:

- **g06 (0.60):** right distinction (executes, not just suggests), but drops the report's supporting quotes and the technical reason (device-level access).
- **g13 (0.50):** names all three themes but drops the specifics: hardware capabilities, "9+ messaging platforms", native integration.
- **g05, g08 (0.60):** right mechanism (local file memory) but omits what is retained, the deployment options and the no-sync caveat.
- **g25 (0.20):** covers only 1 of the 5 user complaints the report lists.

No Correctness reason mentions a contradiction or a wrong fact. The system isn't wrong, it's **too brief**. The cause is the hard "2–6 sentences" limit in `GROUNDED_ANSWER_PROMPT`. It applies the same budget to "What was the star count?" (one fact) and "Compare the adoption drivers with the security vulnerabilities" (a dozen facts). On the simple questions (g04, g10, g20, g24), Correctness stayed at 0.80–1.00. The loss is concentrated in the *how / compare / what factors / what feedback* questions.

### 6.3 Lower recall on broad questions

Contextual Recall dropped sharply on two questions only: **g01 (1.00 → 0.40)** and **g25 (0.75 → 0.25)**. Both ask for content spread over many sections ("compare adoption drivers with vulnerabilities", "what feedback did long-term users give"). In the baseline they received 9 and 11 chunks; now they receive at most 6. On narrower questions, recall is unchanged at 1.00. A fixed top-6 is right for most questions and too tight for these broad ones. g25 also lost Answer Relevancy (0.60) and Precision (0.69): the chunks it kept were about setup friction, not the other complaints.

### 6.4 Contextual Relevancy is still the weakest metric (0.41, 10% pass)

It improved, but this metric scores the share of *sentences* in the retrieved chunks that are relevant. With ~1,000-character chunks, even a correct chunk contains mostly other text. Questions with one-fact answers (g02 0.09, g04 0.09, g21 0.09, g22 0.11) can never score well with chunks this size. Rerank and top-K have done what they can. The remaining fix is smaller chunks, which means re-indexing and re-tuning, so it isn't urgent: Precision (0.95) shows the *right* chunks rank first.

### 6.5 Faithfulness scores to read with care

- **g05 (0.67), g08 (0.50), g19 (0.71):** the judge's reasons say "no contradictions". Since `penalize_ambiguous_claims=True`, a claim the judge can't confirm counts against the answer even if nothing contradicts it. These answers likely combine facts across chunks in ways the judge couldn't confirm sentence by sentence. Worth a manual read, but not a sign of hallucination.
- **g26 (0.06):** graded by three different judges after fallbacks (llama-4-scout, super-120b, ultra-550b), and the reason contradicts the score ("no hallucinations… great job"). As in the baseline (0.00), this score is unreliable. The answer's content matches the report's §13.4 controls according to the Correctness judge.

---

## 7. How much to trust these numbers

- **Small test set:** 21 answerable questions. One question moves a mean by ~0.05. The Correctness drop (0 up, 16 down) is far beyond noise; changes of ±0.03 elsewhere are not.
- **One run, one judge family.** The free-tier LLM judge is not deterministic. Re-grading the same answers would move individual scores by ~0.1.
- **The synthesized expected answers are long and detailed**, written by the same judge family. Correctness therefore rewards completeness against *those* answers. That's appropriate for a research assistant but worth knowing: a human might accept some of the 0.60 answers as good.
- **Only the retrieve route and a single paper are evaluated.** Follow-up questions, claim verification (`verify_claim`), direct answers and multi-paper sessions are not yet covered by the RAG metrics.

---

## 8. Recommendations (in order of impact)

| # | Change | Expected effect | Risk |
|---|---|---|---|
| 1 | **Make answer length fit the question.** Replace "2–6 sentences" with: one fact → 1–3 sentences; explain / compare / list / "what factors" → cover *every* relevant point in the sources, up to ~10 sentences or a short bulleted list, each point cited. Keep all the grounding rules unchanged. | Restores most of the Correctness loss (target ≥ 0.85) without bringing back padding | Answers get longer again, so watch Faithfulness and the median length (target ~600–1,000 chars, not 2,400) |
| 2 | **Adaptive context size:** keep top 6 by default and use 10 for broad questions (compare / list / "what factors" / "what feedback"). Alternatively, raise `CONTEXT_TOP_K` to 8, which needs no code change because it's an env var. | Recovers recall on g01 / g25 | Slightly lower Contextual Relevancy; a little slower |
| 3 | Manually read g05, g08, g19 and g26 against the report to confirm the low Faithfulness scores are judge artefacts | Confirms or rules out real grounding problems | None |
| 4 | Later: smaller chunks (~500 chars with overlap) and re-index | Contextual Relevancy | Needs re-indexing; may change every retrieval metric |
| 5 | Later: extend the evaluation to follow-up questions, `verify_claim` and multi-paper sessions | Covers paths not tested today | More judge quota |

Do 1 and 2 together, then re-run the full evaluation. Done together, a re-run can't separate their effects. If quota allows, run 1 first with `CONTEXT_TOP_K=6`, then 2.

Don't change the relevancy check, the "not found" path or the grounding rules. They are why Abstention reached 10/10 and Faithfulness went up.

---

## 9. How to reproduce / continue

```bash
# Full run (same settings as this report)
python evaluate.py --concurrency 1

# Continue an interrupted run, or fill in ungraded metrics
python evaluate.py --resume evals/runs/<run-id> --concurrency 1

# Only the answerable questions, e.g. after changing the answer prompt
python evaluate.py --only rag --concurrency 1

# Try a wider context without code changes
CONTEXT_TOP_K=8 python evaluate.py --concurrency 1
```

Evaluation dependencies are in `requirements-dev.txt` (DeepEval, pytest). The Docker image installs only `requirements.txt` and doesn't include `evaluate.py`.

---

## 10. Files

| File | What it is |
|---|---|
| `evals/runs/20261205-173513/run.json` | This run: every answer, retrieved chunk, score, judge reason and latency |
| `evals/runs/20261205-173513/summary.md` | Auto-generated summary of this run |
| `evals/runs/20261130-145053/` | Baseline run |
| `documents/evaluation_previous.md` | Baseline report, judge selection, test-set design, and the round-2 change log (§12) |
| `evals/goldens.json` · `evals/unanswerable.json` · `evals/routing_cases.json` | Test sets (version `1bee02676f1b`) |
| `backend/rag_graph.py` | Answer prompt (`GROUNDED_ANSWER_PROMPT`), relevancy check, `CONTEXT_TOP_K` |
