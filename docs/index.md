---
title: Cvelio Documentation
description: Turn one local career profile into tailored LaTeX PDF resumes for every job posting.
---

Cvelio turns a single career profile (`~/.config/cvelio/profile.yaml`) into tailored, print-ready LaTeX PDF resumes for each job posting or target role.

## Core workflow

1. **[Quickstart](/quickstart/)** — Install `uv` and Tectonic, run `make init`, and build your first resume.
2. **[Master Profile & Privacy](/profile/)** — Structure your career facts once; Cvelio redacts your identity before calling any model and restores it locally at render time.
3. **[GitHub & LinkedIn Enrichment](/enrichment/)** — Pull repository metadata, READMEs, and LinkedIn posts into separate `evidence/*.yaml` files without touching your profile.
4. **[Building Resumes](/building/)** — Paste a job posting (`pbpaste | make cv`) or synthesize a brief from a role title (`make cv ROLE="..." MARKET="..."`).
5. **[Templates & Page Fitting](/templates/)** — Typeset in Latin Modern across `corporate`, `engineering`, and `academic` styles with automatic font/margin fitting.
6. **[Gap Policy & Fit Comparison](/gap-policy/)** — Control transferable-skill framing (`FILL=0..1`), aspirational watermarks, and deterministic local resume scoring.

## Reference

- **[Providers & Secrets](/providers/)** — Configure `anthropic`, `gemini`, and `openrouter` via environment variables, `.env`, or AWS Parameter Store.
- **[Architecture & Testing](/architecture/)** — Inspect the end-to-end pipeline, local privacy boundary, and test suite.
- **[CLI & Makefile Reference](/cli-reference/)** — Complete list of commands, flags, environment variables, and diagnostics (`make doctor`).
