---
title: Gap Policy & Fit Comparison
description: Control how missing skills are handled (FILL=0..1), understand the Pareto watermark, and read the deterministic CV comparison rubric.
---

## Gap policy (`FILL=0..1`)

Cvelio maps the `FILL` dial onto three explicit policies:

| `FILL` range | Policy | Behavior |
| --- | --- | --- |
| `0` | `strict` | Includes only facts directly stated in your profile and evidence. Declared additions are stripped or rejected. |
| `0.01` – `0.8` *(default `0.8`)* | `bridge` | Prioritizes profile facts first and bridges plausible skill, tool, and methodology gaps to bring the resume toward `FILL` (e.g. ~80% match) so you stand out for interviews, while logging every bridged claim in `added` for interview prep. |
| `0.81` – `1` | `free` | Generates an aggressive aspirational draft targeting `FILL` coverage, logging every addition in `added`. |

Under **every** policy, employers, clients, job titles, dates, degrees, certifications, and numbers come strictly from your profile.

### Weak wording enforcement

Cvelio actively rejects weak phrasing such as *"Familiar with"*, *"Familiarity with"*, *"Familiaridad con"*, *"Notions de"*, or *"Grundkenntnisse in"* across skill headings, items, and prose. Under `strict` (`FILL=0`), any claim the model lists in `added` is stripped from skills or rejected if embedded in prose.

## Pareto watermark (`FORCE=1`)

Whenever `FILL` exceeds `watermark_fill` (default **`0.8`**, configurable in `~/.config/cvelio/config.yaml`), generated PDFs carry a diagonal **`DRAFT / UNVERIFIED CLAIMS`** watermark so aspirational drafts are never sent accidentally.

Pass `FORCE=1` after reviewing the terminal summary to omit the watermark:

```sh
pbpaste | make cv FILL=1 FORCE=1
```

## Deterministic CV comparison

At the end of every build, Cvelio extracts the real text from each compiled PDF (`pypdf`) and evaluates all completed variants locally against the same posting — **with no extra LLM call**:

- **Match** measures deterministic alignment of the compiled PDF against the posting (`0–100`). When `FILL > 0`, bridged skills present in the PDF count toward `Match`; when `FILL=0`, only literal profile-backed terms count.
- **vs FILL** compares each PDF's `Match` directly against your `FILL` target (e.g. `+4%`, `hit`, or `-6%` vs `80%`).
- **Grounded** shows the literal profile-backed baseline score (`profile.yaml` + `evidence/`) so you always see what is already verified vs. what was bridged for interview prep.
- **Study gap** (`Match − Grounded`) shows how many points came from bridged terms that you should review before interviews.
- **Keywords** counts posting terms found in the PDF (whole-term, case-insensitive, tolerates plurals).
- **Examples** counts matched terms backed by summary paragraphs or experience bullets.
- **Reqs** counts complete (`2 pts`) and partial (`1 pt`) must-have matches. `+N` shows partial matches.

### How to read the scores

| Signal | What it means |
| --- | --- |
| **`Match ≥ 80`** | Strong alignment — ready to send and win interviews. |
| **`Baseline`** | Literal starting point from `profile.yaml` + `evidence/` before `FILL` bridging (a lower baseline just reflects strict literal keyword matching, not a weak career). |
| **`Grounded ≈ Baseline`** | Healthy — the CV surfaced nearly all of your real profile evidence. |
| **`Study gap` (`Match − Grounded`) > 0** | Review the **Bridged claims to prep for interviews** list before interviewing; add any skill you truly own to `profile.yaml` to raise future baselines. |
| **`Match < 75`** | Worth adjusting — try another template, increase `FILL`, or add missing real evidence to `profile.yaml`. |

### Scoring weights

When both tracked requirements and posting keywords are present:

- **70%** tracked must-have requirements
- **20%** matched posting terms
- **10%** matched terms used inside examples (summary or bullets)

If either requirements or keywords are absent, the remaining weights are rescaled. The comparison highlights the highest-scoring templates, checks whether they meet your `FILL` target, lists unused profile evidence, and prints any bridged claims to prepare before interviews.

> Scores measure deterministic text alignment between your PDF, profile, and posting. They do not estimate ATS-pass or interview probabilities.
