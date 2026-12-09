# Cvelio

[![CI](https://github.com/socketsguru/cvelio/actions/workflows/ci.yml/badge.svg)](https://github.com/socketsguru/cvelio/actions/workflows/ci.yml)
[![Website](https://img.shields.io/badge/website-cvelio.durazno.org-7A1F2B)](https://cvelio.durazno.org)
[![Docs](https://img.shields.io/badge/docs-EN%20%7C%20ES-334155)](https://docs.cvelio.durazno.org)
[![Coverage](https://img.shields.io/badge/coverage-98%25-2ea44f)](https://docs.cvelio.durazno.org/architecture/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab)](pyproject.toml)
[![License: Unlicense](https://img.shields.io/badge/license-Unlicense-lightgrey.svg)](LICENSE)

**One local career profile, tailored LaTeX PDF resumes for every job posting.**

Cvelio keeps a single YAML source of truth in `~/.config/cvelio/profile.yaml`. For each posting (or role title), it redacts your identity locally, drafts targeted versions using Anthropic, Google Gemini, or OpenRouter, typesets clean **Latin Modern** PDFs via **Tectonic**, and compares every draft deterministically—with zero `.aux`/`.log` clutter.

**[Product Website](https://cvelio.durazno.org)** · **[Documentation (EN)](https://docs.cvelio.durazno.org)** · **[Documentación (ES)](https://docs.cvelio.durazno.org/es/)**

---

## Why Cvelio

- **Privacy-first by architecture** — filters known personal identifiers and `private_values` before remote import, enrichment, and drafting. Cvelio restores the contact header locally and keeps technical evidence from private GitHub repositories.
- **3 Latin Modern LaTeX templates** — `corporate`, `engineering`, and `academic`, with automatic font/margin page fitting and model-assisted trimming when needed.
- **Target-driven gap policy (`FILL=0..1`)** — bridges plausible skill gaps toward ~80% match by default (`0.8`) while logging bridged claims for interview prep, blocks weak *"Familiar with"* phrasing, and stamps aggressive drafts (`> 0.8`) with a `DRAFT / UNVERIFIED CLAIMS` watermark unless `FORCE=1`.
- **Deterministic local scoring** — extracts text straight from the compiled PDFs to compare Match directly against your `FILL` target alongside the literal profile-grounded baseline, with no extra LLM call.

---

## Quickstart

Requires **[uv](https://docs.astral.sh/uv/)**, **GNU Make**, **[Tectonic](https://tectonic-typesetting.github.io)** (`brew install tectonic` on macOS), and one API key (`ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, or `OPENROUTER_API_KEY`).

```sh
# 1. Clone and check prerequisites
git clone https://github.com/socketsguru/cvelio.git && cd cvelio
make doctor

# 2. Initialize settings and profile (from existing PDFs/notes or interactive paste)
make init FROM="resume.pdf notes.md"

# 3. Optional: pull GitHub repo metadata & LinkedIn posts into evidence/*.yaml
make enrich

# 4. Copy any job posting and build all 3 tailored PDFs
pbpaste | make cv COMPANY=Stripe
```

No full posting? Synthesize a market brief from a role title and your past posting history:

```sh
make cv ROLE="Senior Backend Engineer" MARKET="LATAM hybrid" LANGUAGE=Spanish
```

---

## Common commands

| Command | What it does |
| --- | --- |
| `make init` | Set voice, gender, key storage (`.env` / AWS SSM), and build `profile.yaml` |
| `make enrich` | Refresh GitHub (user + orgs, metadata/READMEs only) and LinkedIn evidence |
| `pbpaste \| make cv` | Build all 3 LaTeX PDF templates into `~/Desktop/cvelio/<company>/<template>/` |
| `make cv ROLE="..."` | Set the filename title and, without a piped posting, synthesize a role brief into `roles/` |
| `make report` | List saved CV runs from SQLite (`ID=`, `COMPANY=`, `ROLE=`, or `FILE=` for full scores & bridged claims) |
| `make show` | Inspect exact paths of profile, evidence, and local SQLite database (`FULL=1` dumps all) |
| `make templates` | List available LaTeX styles (`corporate`, `engineering`, `academic`) |
| `make doctor` | Verify Tectonic, profile validity, settings, output folder, SQLite DB, and configured API keys |
| `make test` | Run all 147 unit, integration, and E2E tests with HTML branch coverage |
| `make clean` | Clean caches, `.venv`, and `web/` + `docs-site/` build artifacts (never touches your resumes or `~/.config/cvelio/`) |

---

## Documentation

Full guides, options, providers, and architecture live at **[docs.cvelio.durazno.org](https://docs.cvelio.durazno.org)** (available in English and Spanish):

- [Quickstart](https://docs.cvelio.durazno.org/quickstart/) · [Inicio rápido](https://docs.cvelio.durazno.org/es/quickstart/)
- [Master Profile & Privacy](https://docs.cvelio.durazno.org/profile/) · [GitHub & LinkedIn Enrichment](https://docs.cvelio.durazno.org/enrichment/)
- [Building Resumes & Versioning](https://docs.cvelio.durazno.org/building/) · [Templates & Page Fitting](https://docs.cvelio.durazno.org/templates/)
- [Gap Policy & Fit Comparison](https://docs.cvelio.durazno.org/gap-policy/) · [Providers & Secrets](https://docs.cvelio.durazno.org/providers/)
- [Architecture & Testing](https://docs.cvelio.durazno.org/architecture/) · [CLI & Makefile Reference](https://docs.cvelio.durazno.org/cli-reference/)

---

Public domain under [the Unlicense](LICENSE). Built as a [Durazno](https://durazno.org) project.
