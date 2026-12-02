---
title: Gap Policy & Fit Comparison
description: Control how missing skills are handled (FILL=0..1), understand the Pareto watermark, and read the deterministic CV comparison rubric.
---

## Gap policy (`FILL=0..1`)

Cvelio maps the `FILL` dial onto three explicit policies:

| `FILL` range | Policy | Behavior |
| --- | --- | --- |
| `0` – `0.24` | `strict` | Includes only facts directly stated in your profile and evidence. |
| `0.25` – `0.8` *(default `0.8`)* | `adjacent` | Highlights demonstrated transferable experience using the real tools you used and the outcomes achieved. Unsupported tools are kept out of the resume and marked `partial` in coverage. |
| `0.81` – `1` | `free` | Generates an aspirational draft adding missing posting skills to summary, bullets, and skills, while logging every single addition in `added`. |

Under **every** policy, employers, job titles, dates, degrees, certifications, and numbers come strictly from your profile.

### Weak wording enforcement

Cvelio actively rejects weak phrasing such as *"Familiar with"*, *"Familiarity with"*, *"Familiaridad con"*, *"Notions de"*, or *"Grundkenntnisse in"* across skill headings, items, and prose. Under `strict` and `adjacent`, any claim the model lists in `added` is stripped from skills or rejected if embedded in prose.

## Pareto watermark (`FORCE=1`)

Whenever `FILL` exceeds `watermark_fill` (default **`0.8`**, configurable in `~/.config/cvelio/config.yaml`), generated PDFs carry a diagonal **`DRAFT / UNVERIFIED CLAIMS`** watermark so aspirational drafts are never sent accidentally.

Pass `FORCE=1` after reviewing the terminal summary to omit the watermark:

```sh
pbpaste | make cv FILL=1 FORCE=1
```

## Deterministic CV comparison

At the end of every build, Cvelio extracts the real text from each compiled PDF (`pypdf`) and evaluates all completed variants locally against the same posting — **with no extra LLM call**:

- **ATS terms**: posting keywords found literally (whole-term, case-insensitive, plural-tolerant) in the final PDF text.
- **Backed terms**: the subset of ATS terms also present in your profile/evidence and not listed as an unverified addition.
- **In examples**: backed terms demonstrated inside summary paragraphs or experience bullets (not just listed in a skills block).
- **Requirements**: complete (`2 pts`) and partial (`1 pt`) matches across must-have requirement signal groups grounded in the posting.

### Scoring weights

When both tracked requirements and posting keywords are present:

- **70%** tracked must-have requirements
- **20%** backed posting terms
- **10%** backed terms used inside examples (summary or bullets)

If either requirements or keywords are absent from the source, weights renormalize cleanly over the available criteria. When multiple PDFs succeed, Cvelio prints the **Recommended** and **Lowest match** variants (or notes a tie) with concrete reasons.

> Scores measure deterministic text alignment between your PDF, profile, and posting. They do not estimate ATS-pass or interview probabilities.
