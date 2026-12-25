# Papeer RAG — Evaluation Report, Phase 4 (Bedrock models, one fixed judge)

**Run:** `20261223-234150` (23 Dec 2026, 23:41 → 23:56, **15 minutes**)
**Same-judge baseline:** `20261223-233028`, the phase 3 answers re-graded by the phase 4 judge (see §3)
**Earlier reports:** `evaluation_phase1_report.md`, `evaluation_phase2_report.md`, `evaluation_phase3_report.md`
**Code:** commit `72fc563` + the uncommitted changes listed in §2
**Test set:** `bfba9152bcd3`, the same as phase 3 (39 RAG questions + 20 routing questions)
**Raw results:** `evals/runs/20261223-234150/run.json` · `summary.md`
**Bedrock spend for all of phase 4:** **≈ $0.86** (cap: $10 a month, target under $5), see §4

---

## 1. Summary

Phase 4 changed **how we measure** as well as **what we run**:

1. **One judge for every metric.** Kimi K2.5 on Amazon Bedrock (Flex tier) grades everything, with no fallbacks. Phases 1–3 were graded by a changing mix of free-tier models (phase 3: 51% / 45% / 4% across three models). That is the main reason earlier fixes *looked* like they broke other metrics.
2. **Paid Bedrock models instead of free tiers** for the chatbot: the same gpt-oss models, without rate-limit waits.
3. **Targeted fixes:**
   - follow-ups that never searched;
   - a "not in the paper" question answered from the web (m05);
   - a faster, more accurate relevancy check;
   - answer rules aimed at the facts the expected answers contain.

**Result: 6 of 11 final-bar criteria pass, up from 4 for the same phase 3 answers graded by the same judge. There are no real regressions, and latency is down 2.5×.**

| Area | Phase 3 (Kimi re-grade) | **Phase 4** | Change |
|---|---|---|---|
| Follow-up Correctness | 0.33 | **0.87** | ✅ fixed (f01, f03 now answer) |
| Multi-doc Correctness | 0.75 | **0.88** | ✅ |
| Multi-doc "not in paper" (m05) | 0.00 (answered "7 stars" from the web) | **0.60** (declines) | ✅ no invented answer |
| Contextual Precision | 0.80 | **0.87** | ✅ |
| Correctness (answerable) | 0.66 | **0.70** | ↗ +0.05 (10 up, 4 down) |
| Faithfulness (answerable) | 0.77 | 0.76 | = |
| Contextual Recall | 0.94 | 0.93 | = |
| Abstention (unanswerable) | 0.71 (80% pass) | 0.72 (80% pass) | = |
| Latency p50 / p95 / max (all 39) | 23.3 / 34.8 / 35.4 s | **10.0 / 14.0 / 14.3 s** | ✅ 2.5× faster |
| Run duration | ~21.5 h | **15 min** | ✅ |
| Cost of the run | $0 (free tier) | **$0.46** | |

Still failing: answerable Correctness (0.70, target 0.85), Faithfulness (0.76, target 0.88), Abstention pass rate (80%, target 100%), routing (95%: r17) and m05 (0.60, target 1.0). §7 gives the cause of each and the next fix.

---

## 2. What changed (all uncommitted on top of `72fc563`)

### 2.1 Models: `backend/llm_config.py`, `.env.example`

| Tier / role | Before (phases 1–3) | Phase 4 | Why |
|---|---|---|---|
| Router | FreeLLM gpt-oss-20b → gpt-oss-120b → auto | **Bedrock `openai.gpt-oss-20b`** → Bedrock gpt-oss-120b | Same model, no rate-limit waits |
| Agent, answer writer, claim verifier | FreeLLM gpt-oss-120b → gemini-3.8-flash → auto | **Bedrock `openai.gpt-oss-120b`** → Bedrock gpt-oss-20b | Same model, steady latency |
| **Relevancy check** | Local Ollama qwen3:8b (fast tier) | **Bedrock gpt-oss-120b** | Benchmark below |
| Query rewrite, follow-up rewrite, utility | Local qwen3:8b → FreeLLM | Local qwen3:8b → Bedrock gpt-oss-20b | Unchanged primary (0.7 s, free) |
| **Judge** | nemotron-3-super-120b + 3 free fallbacks | **Bedrock `moonshotai.kimi-k2.5`, Flex, no fallbacks** | One judge per run |
| Embeddings | FreeLLM gemini-embedding-001 | unchanged | Changing them would invalidate every Qdrant collection |

- **The old free-tier configuration is commented out, not deleted.** The old `_DEFAULTS` block and the env lines are kept in `llm_config.py` and `.env.example`. To use Groq's free gpt-oss-120b first and Bedrock only when it is rate-limited, set `GENERATOR_PROVIDER=openai_compat GENERATOR_MODEL=gpt-oss-120b GENERATOR_FALLBACKS=bedrock:openai.gpt-oss-120b`.
- **Fallback entries can name a provider:** `bedrock:<model>`. A bare name means FreeLLM, as before.
- **Spend cap.** Every Bedrock call is priced and added to `logs/llm_spend.json`. When the month's estimate reaches `MONTHLY_LIMIT_USD` (set to **10** in `.env`), Bedrock calls are refused. A model with no price is refused too. The file is updated under an OS file lock, after a race between two processes lost some updates (§4).
- **Two Bedrock workarounds:**
  - Structured output uses function calling. The default JSON-schema mode returned `**{...}`, which fails to parse.
  - A small patch fixes a langchain-openai 1.2.1 crash: Flex responses carry `cached_tokens: null`, which the library subtracts.

**Judge choice.** Each candidate was tested with the same three-claim faithfulness check on 23 Dec:

| Candidate | Result |
|---|---|
| **Kimi K2.5 (Flex)** | 3/3 correct, 2.1 s, response confirmed `service_tier=flex` → **chosen** |
| MiniMax M2.5 | Timed out on Flex; 9.4 s on the default tier |
| Gemma 4 31B | "isn't supported on this route" (not on Bedrock's OpenAI-compatible endpoint); also rejected as too weak |
| Nemotron 3 Super 120B | Weaker agreement with human ratings (user's research); the phase 3 audit found false negatives |

Kimi is a different model family from the gpt-oss generator, so the judge never grades its own family.

**Relevancy-check benchmark.** This test needs no judge. The 37 stored phase 3 contexts have a known right answer: answerable questions should be judged relevant, and "not in the report" questions not.

| Model | Correct | Mistakes | Mean / p95 time |
|---|---|---|---|
| qwen3:8b (local, before) | 34/37 | let u04, u08, m05 through | 5.9 / 6.9 s |
| gpt-oss-20b (Bedrock) | 34/37 | **rejected answerable g02, g19**; let m05 through | 2.2 / 3.6 s |
| **gpt-oss-120b (Bedrock)** | **37/37** | none | **1.6 / 2.5 s** |

### 2.2 Chatbot: `backend/rag_graph.py`

| # | Change | Problem it fixes | Evidence it worked |
|---|---|---|---|
| 1 | **Forced first search:** if the agent stops without searching on its first turn, the code runs the vector search with the standalone question. | f01 and f03: the agent replied DONE with 0 searches because the topic was in the chat history, so it retrieved 0 chunks and refused. | f01 0.00 → 0.70, f03 0.00 → 0.90; follow-up Correctness 0.33 → 0.87 |
| 2 | **No web search for document questions:** `web_search` refuses when the question asks what an uploaded document says ("does the … paper report", "according to the report"), unless it asks about something current ("latest", "still", "today", a year). | m05: the query rewrite turned "does the paper report…" into "how many stars does the repository have", and the agent answered "7 stars" from an unrelated GitHub copy. | m05 now declines: Abstention 0.00 → 0.60 |
| 3 | **Clearer refusal wording:** "The uploaded document does not contain this information: I searched it twice…" replaces "I couldn't find… the papers may not cover this". | Kimi scored the hedged wording 0.6–0.7. | Abstention flat (0.71 → 0.72): the judge now wants the refusal to say what the report *does* contain (§7) |
| 4 | **Answer rules aimed at the facts the expected answers contain:**<br>• Specific questions: 2–4 sentences with qualifiers (variant, date, units, baseline).<br>• Broad questions: 3–8 bullets, most important first, leaving out loosely related facts. | Broad answers were already longer than the expected answers but missed their central points (g25, g03, g01). Specific answers dropped qualifiers (m01, m03, g04). | Correctness 0.66 → 0.70 (10 up, 4 down); m03 0.60 → 0.90; multi-doc 0.75 → 0.88. m01 Faithfulness fell to 0.50, which this report first blamed on the rule; **corrected 25 Dec 2026: "newstest2014" is in m01's chunks, and the judge missed it** (see `evaluation_phase5_report.md`, step 3) |
| 5 | Relevancy check on gpt-oss-120b (§2.1) | Slowest step; wrongly let 3 questions through | Part of the latency drop |

The old prompts and rules are kept as comments next to the new ones.

### 2.3 Evaluation: `evaluate.py`

| Change | Purpose |
|---|---|
| One judge, no fallbacks (judge tier config) | Comparable runs |
| `--regrade <run>` | Re-grades a stored run's answers with today's judge without regenerating them, so old phases can be compared fairly. It skips the Qdrant upload. |
| `--compare <run>` | Paired before/after table (only questions graded in both runs) plus a **regression gate**: a metric falling by more than 0.05 is flagged. Re-grades are labelled "judge calibration, not a regression". |
| Faithfulness is N/A when nothing was retrieved | Phase 3 scored f01/f03 0.00 with the reason "no contradictions, perfect faithfulness". Correctness still grades those answers. |
| Bedrock cost recorded per run (`cost_usd` in `run.json` and `summary.md`) | Spend can be checked against reports |
| `delete_session` no longer crashes on a Qdrant timeout (added after phase 3) | The summary is always written |

### 2.4 Infrastructure: `backend/vector_store.py`

- Added an opt-in setting, `QDRANT_LOCATION=":memory:"`, which runs Qdrant inside the evaluation process from the cached embeddings. The default (Qdrant Cloud) is unchanged.
- The Qdrant Cloud cluster was suspended for inactivity when this run started (it reset every connection), so **the phase 4 run used the in-memory store**. In-memory search is exact, where the cloud's is approximate, so retrieval is equal or very slightly better. Keep this in mind when comparing retrieval metrics.
- The cluster has since been resumed and responds again.

---

## 3. Why the earlier phases seemed to trade one metric for another

The phase 3 answers were re-graded with Kimi (run `20261223-233028`). **The answers are identical, so every difference comes only from the judge:**

| Metric (phase 3 answers) | Nemotron mix | Kimi K2.5 | Δ from the judge alone |
|---|---|---|---|
| Contextual Precision | 0.92 | 0.80 | **−0.12** |
| Abstention (mean) | 0.94 | 0.71 | **−0.23** |
| Faithfulness | 0.70 | 0.77 | **+0.07** |
| Correctness | 0.70 | 0.66 | −0.05 |
| Contextual Relevancy | 0.31 | 0.36 | +0.05 |

The judge alone moves metrics by up to 0.23, which is larger than most of the changes the earlier phases were chasing. Kimi was also right where the phase 3 audit found Nemotron wrong: g06 and g18 Faithfulness are 1.00 under Kimi and 0.00 under Nemotron, and the quotes are in the chunks.

**From now on, only same-judge comparisons count.** In this report that is phase 3 (Kimi re-grade) against phase 4. Phase 1–3 numbers from their own reports are shown in §5 for tallying only. They are not a measure of progress.

---

## 4. API cost

Prices are per 1M tokens (input / output), from the user's research on 23 Dec: gpt-oss-120b $0.15 / $0.60, gpt-oss-20b $0.07 / $0.30, Kimi K2.5 $0.60 / $3.00 at the default tier, with Flex at 50%. **Check them in AWS Cost Explorer, which shows real charges about a day later.**

| Item | Calls | Cost |
|---|---|---|
| Model probes and smoke tests (judge candidates, tool calls, structured output, streaming) | ~25 | < $0.01 |
| Relevancy benchmark (3 models × 37 contexts) | 111 | ≈ $0.01 |
| Phase 3 re-grade with Kimi (`20261223-233028`) | 483 judge calls | **$0.39** |
| **Phase 4 full run** (`20261223-234150`): routing + 39 answers + 496 judge calls | ~750 | **$0.46** |
| **Total for 23 Dec** (recomputed from the token counts in `logs/papeer.log`) | ~1,250 | **≈ $0.86** |

By model: Kimi K2.5 998 calls, $0.78 · gpt-oss-120b 189 calls, $0.07 · gpt-oss-20b 62 calls, < $0.01.

- **A full evaluation now costs about $0.45–0.50 and takes about 15 minutes.** On free tiers it took 3.6–21.5 hours.
- At the $5 target that is about 10 full runs a month. The $10 cap stops Bedrock calls if the estimate reaches it.
- **Tracking fix:** the spend file showed only $0.56. The re-grade and the benchmark ran in two processes at the same time and overwrote each other's updates. The file was corrected to $0.86, and it is now updated under an OS file lock. The per-run figures in `run.json` were not affected.

---

## 5. Four-phase overview (each phase's own report, for tallying)

| Metric | Phase 1 | Phase 2 | Phase 3 | Phase 3, Kimi re-grade | **Phase 4 (Kimi)** | Final-bar target |
|---|---|---|---|---|---|---|
| Judge | Nemotron mix (93% primary) | Nemotron mix (85%) | Nemotron mix (51%) | Kimi K2.5 (100%) | **Kimi K2.5 (100%)** | — |
| Routing accuracy | 1.00 | 1.00 | 0.95 | 0.95 | 0.95 | ≥ 1.00 |
| Contextual Precision | 0.92 | 0.95 | 0.92 | 0.80 | **0.87** | — |
| Contextual Recall | 0.93 | 0.88 | 0.91 | 0.94 | 0.93 | ≥ 0.90 ✅ |
| Contextual Relevancy | 0.35 | 0.41 | 0.31 | 0.36 | 0.38 | — |
| Answer Relevancy | 0.97 | 0.96 | 0.98 | 0.99 | 0.98 | — |
| Faithfulness | 0.84 | 0.89 | 0.70 | 0.77 | 0.76 | ≥ 0.88 ❌ |
| Correctness | 0.90 | 0.70 | 0.70 | 0.66 | **0.70** | ≥ 0.85 ❌ |
| Abstention (mean / pass rate) | 0.75 / 75% (n = 4) | 1.00 / 100% | 0.94 / 100% | 0.71 / 80% | 0.72 / 80% | pass rate 100% ❌ |
| Multi-doc Source Match | — | — | 1.00 | 1.00 | 1.00 | ≥ 0.90 ✅ |
| Multi-doc Correctness | — | — | 0.80 | 0.75 | **0.88** | ≥ 0.80 ✅ |
| Multi-doc "not in paper" (m05) | — | — | 0.00 | 0.00 | **0.60** | 1.00 ❌ |
| Follow-up Correctness | — | — | 0.33 | 0.33 | **0.87** | ≥ 0.80 ✅ |
| Latency p95 | 62.8 s | 29.9 s | 34.8 s | (same answers) | **14.0 s** | ≤ 35 s ✅ |
| Median answer length | 2,398 | 494 | 880 | (same answers) | 875 | — |
| Run duration | ~7 h | 3.6 h | ~21.5 h | 15 min | **15 min** | — |
| Run cost | $0 | $0 | $0 | $0.39 | **$0.46** | — |
| **Final bar passed** | (no bar yet) | (no bar yet) | 5/11 | 4/11 | **6/11** | 11/11 |

---

## 6. Per-question scores, answerable questions (same judge: phase 3 → phase 4)

CP = Contextual Precision, CR = Contextual Recall, CRel = Contextual Relevancy, AR = Answer Relevancy, F = Faithfulness, Cor = Correctness.

| ID | CP | CR | CRel | AR | F | Cor | Answer length | Latency (s) |
|---|---|---|---|---|---|---|---|---|
| g01 | 1.00→1.00 | 1.00→0.80 | 0.87→0.91 | 1.00→0.97 | 0.93→0.96 | 0.50→0.60 | 1995→1958 | 19.1→12.1 |
| g02 | 0.61→0.81 | 0.67→1.00 | 0.30→0.20 | 0.88→1.00 | 0.14→0.75 | 0.70→0.70 | 623→645 | 24.4→10.2 |
| g03 | 0.82→0.81 | 1.00→1.00 | 0.41→0.42 | 1.00→1.00 | 1.00→0.75 | 0.40→0.60 | 802→813 | 29.1→14.3 |
| g04 | 0.92→1.00 | 0.50→0.50 | 0.23→0.24 | 1.00→1.00 | 1.00→1.00 | 0.60→0.60 | 170→330 | 13.2→7.2 |
| g05 | 0.70→0.96 | 1.00→1.00 | 0.39→0.47 | 1.00→1.00 | 0.86→0.80 | 0.90→0.70 | 1344→1043 | 27.4→9.5 |
| g06 | 0.89→0.89 | 1.00→1.00 | 0.43→0.42 | 1.00→1.00 | 1.00→0.75 | 0.60→0.60 | 779→644 | 27.7→10.6 |
| g08 | 0.87→0.91 | 1.00→1.00 | 0.34→0.38 | 1.00→1.00 | 0.33→0.60 | 0.50→0.40 | 1282→1144 | 23.3→9.5 |
| g09 | 0.89→1.00 | 1.00→1.00 | 0.44→0.43 | 1.00→1.00 | 0.60→0.83 | 0.90→0.90 | 978→1157 | 18.3→10.3 |
| g10 | 1.00→1.00 | 1.00→1.00 | 0.17→0.18 | 1.00→1.00 | 0.67→0.80 | 0.80→0.90 | 880→875 | 27.2→7.0 |
| g13 | 0.90→0.90 | 1.00→1.00 | 0.45→0.43 | 1.00→1.00 | 1.00→0.83 | 0.60→0.90 | 1238→1276 | 22.1→10.8 |
| g15 | 0.80→0.95 | 1.00→1.00 | 0.65→0.73 | 1.00→0.95 | 0.70→0.67 | 0.80→0.80 | 1777→1491 | 29.4→8.5 |
| g17 | 1.00→1.00 | 1.00→1.00 | 0.38→0.24 | 1.00→1.00 | 0.67→0.60 | 0.90→1.00 | 545→451 | 20.5→6.5 |
| g18 | 1.00→1.00 | 1.00→0.67 | 0.27→0.26 | 1.00→1.00 | 1.00→0.75 | 0.60→0.60 | 587→570 | 10.1→10.1 |
| g19 | 0.39→0.39 | 1.00→1.00 | 0.24→0.30 | 0.94→0.62 | 0.86→0.75 | 0.60→0.50 | 874→743 | 17.6→7.2 |
| g20 | 1.00→1.00 | 1.00→1.00 | 0.36→0.28 | 1.00→1.00 | 1.00→1.00 | 0.80→1.00 | 165→474 | 19.4→9.4 |
| g21 | 1.00→1.00 | 1.00→1.00 | 0.12→0.34 | 1.00→1.00 | 1.00→1.00 | 0.80→1.00 | 424→458 | 24.7→8.1 |
| g22 | 1.00→1.00 | 1.00→1.00 | 0.11→0.09 | 1.00→1.00 | 1.00→1.00 | 0.60→0.70 | 533→560 | 11.2→8.8 |
| g23 | 0.83→0.92 | 1.00→1.00 | 0.30→0.33 | 1.00→1.00 | 0.83→0.83 | 0.70→0.50 | 1146→1050 | 23.0→10.1 |
| g24 | 0.70→0.70 | 1.00→1.00 | 0.47→0.41 | 0.95→0.96 | 1.00→1.00 | 0.90→1.00 | 1355→1122 | 26.1→10.0 |
| g25 | 0.00→0.52 | 0.60→0.50 | 0.27→0.41 | 1.00→1.00 | 0.58→0.33 | 0.00→0.20 | 1366→887 | 23.6→12.8 |
| g26 | 0.53→0.48 | 1.00→1.00 | 0.40→0.61 | 1.00→1.00 | 0.00→0.00 | 0.60→0.60 | 1542→1153 | 18.4→9.2 |

Every question got faster: the answerable p50 is 9.5 s and the p95 12.8 s.

### 6.1 Other cases

| ID | Phase 3 (Kimi) → Phase 4 | Note |
|---|---|---|
| f01 | Correctness 0.00 → **0.70**; Faithfulness N/A → 0.75 | Now retrieves 6 chunks |
| f02 | 1.00 → 1.00 | — |
| f03 | Correctness 0.00 → **0.90**; Faithfulness N/A → 1.00 | Now retrieves 6 chunks |
| m01 | Correctness 0.50 → 0.60; Faithfulness 1.00 → **0.50** | Mentions "newstest2014". **Corrected 25 Dec 2026:** the term is in the chunks; the judge missed it (phase 5, step 3: m01 scores 1.00 when the claims are checked against the chunks themselves) |
| m02 | 1.00 → 1.00 | — |
| m03 | Correctness 0.60 → **0.90** | Now gives NVIDIA P100s and 300,000 steps |
| m04 | Correctness 0.90 → 1.00; Faithfulness 1.00 → 0.80 | — |
| m05 | Abstention 0.00 → **0.60** | Declines instead of quoting a web page |
| u01–u10 | Mean 0.71 → 0.72; 2 of 10 below 0.7 in both | u06 and u08 fail because they don't say what the report *does* say |

---

## 7. What still fails, and the next fix for each

| # | Problem | Evidence | Next fix | Risk |
|---|---|---|---|---|
| 1 | **Abstention 80% pass; m05 0.60.** The refusal is correct but says only "not found". | The judge's reason for u06, u08 and m05: "fails to mention what the report actually does say" (for example the "tens of thousands of deployments" estimate for u08). The rubric asks for this. | When declining, add one sentence on the closest related facts the document *does* contain, cited and clearly labelled as not the answer. | Low; must not read as an answer |
| 2 | **Correctness 0.70 (target 0.85).** | Answers still miss specific expected facts: g25 (0.20), g08 (0.40), g23 and g19 (0.50). Under Kimi, g25's chunks rank the user-feedback section poorly (Precision 0.52, Recall 0.50). | Retrieval for broad questions: search once per part of the question (query decomposition), and use smaller chunks (~500–800 characters) so the right section ranks first. Tune with the judge-free recall@k method (label the page or section of each expected answer) before using any judge quota. | Medium; changes every retrieval metric, so it needs a re-run |
| 3 | **Faithfulness 0.76 (target 0.88).** | Mostly "idk" verdicts (g25, g08). **g26 scores 0.00 with every verdict "idk" and no reason given**, which looks like a judge glitch, as in phases 1–3. *Corrected 25 Dec 2026:* this report first said m01 invented "newstest2014"; it did not, as the term is in its chunks. Most "idk" verdicts came from the metric itself, which checks claims against a judge-written summary of the chunks. Re-graded against the chunks themselves, the same answers score **0.92** (phase 5, step 3). | Tighten the qualifier rule to "only qualifiers stated in the sources", and check g26 by hand. | Low |
| 4 | **Routing 95%: r17.** | "Is it still true that BERT is state of the art on GLUE?" goes to `retrieve` (as in phase 3); it was correct in phase 2. | Add "is it still true / still state of the art" examples to the router prompt, or use gpt-oss-120b for routing (≈ +0.5 s). | Low |
| 5 | Contextual Relevancy 0.38 | Sentence-level metric with ~1,000-character chunks | Smaller chunks (same as #2) | — |

**How to proceed (the method agreed on 23 Dec):**
- Change one thing at a time.
- Run `python evaluate.py --concurrency 4 --compare 20261223-234150`. It takes about 15 minutes and costs about $0.46.
- Accept the change only if the regression gate passes.
- Pass the final bar on two runs in a row before calling the system final.

---

## 8. How much to trust these numbers

- **A single judge removes the biggest source of noise.** The judge is still an LLM: grading the same answers twice moves individual scores by about 0.1, and one question moves a mean by about 0.05.
- **Phase 4 used the in-memory Qdrant** (exact search) because the cloud cluster was suspended. Phase 3 used Qdrant Cloud. The difference should be negligible, but the next run on the cloud cluster will confirm it.
- **Several changes went into this one run** (§2.2: items 1–5), so their individual effects can't be fully separated. Only item 4 affects the answerable Correctness and Faithfulness numbers directly. Items 1 and 2 are bug fixes confirmed question by question.
- **The code under test is uncommitted** (`72fc563-dirty`).

---

## 9. How to reproduce

```bash
# Full run with the Bedrock judge (about 15 min, about $0.46)
python evaluate.py --concurrency 4 --compare 20261223-234150

# If Qdrant Cloud is unreachable: run the vector store in memory from the embedding cache
QDRANT_LOCATION=":memory:" python evaluate.py --concurrency 4

# Re-grade an old run's answers with the current judge (no new answers)
python evaluate.py --regrade 20261205-173513 --concurrency 4

# Bedrock spend this month (estimate)
cat logs/llm_spend.json
```

Use the conda env: `/opt/miniconda3/envs/.venv/bin/python`. `.env` needs `AWS_BEARER_TOKEN_BEDROCK`, `AWS_REGION` and `MONTHLY_LIMIT_USD`, plus FreeLLM for the embeddings.

## 10. Files

| File | What it is |
|---|---|
| `evals/runs/20261223-234150/` | Phase 4 run (answers, chunks, scores, judge reasons, cost) |
| `evals/runs/20261223-233028/` | Phase 3 answers re-graded by Kimi (the same-judge baseline) |
| `evals/runs/20261212-111727/` | Phase 3 run (Nemotron mix) |
| `backend/llm_config.py` | Bedrock provider, model defaults (old ones commented), spend cap |
| `backend/rag_graph.py` | Forced first search, web-search guard, refusal wording, answer rules |
| `backend/vector_store.py` | `QDRANT_LOCATION` option |
| `evaluate.py` | `--regrade`, `--compare` and the regression gate, Faithfulness N/A, cost per run |
| `logs/llm_spend.json` | Monthly Bedrock spend estimate (gitignored) |
