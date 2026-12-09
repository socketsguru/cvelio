---
title: Quickstart
description: Install prerequisites, initialize your profile, and generate your first tailored PDF resume.
---

## Requirements

- **[uv](https://docs.astral.sh/uv/)** (Python 3.10+ managed automatically)
- **GNU Make**
- **[Tectonic](https://tectonic-typesetting.github.io)** — modern XeTeX/LaTeX engine used to compile Latin Modern PDFs (macOS: `brew install tectonic`)
- At least one LLM API key: `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, or `OPENROUTER_API_KEY`

## 1. Clone and verify your setup

```sh
git clone https://github.com/socketsguru/cvelio.git
cd cvelio
make doctor
```

`make doctor` verifies Tectonic, your profile, evidence files, settings, configured LLM providers, and optional GitHub/Apify tokens.

## 2. Initialize preferences and profile

Import an existing resume or notes (PDF, TXT, or Markdown):

```sh
make init FROM="resume.pdf notes.md"
```

Or paste career notes interactively and type `EOF` on its own line:

```sh
make init
```

`make init` guides you through:

- **Voice**: `implied` (no pronouns, default) or `first` (`"I build..."` in the summary).
- **Grammatical gender**: optional, used only for languages requiring agreement (e.g., Spanish *Ingeniero* / *Ingeniera*).
- **API key storage**: skip to use environment variables or `.env`, or configure an AWS Parameter Store prefix.
- **Profile & enrichment**: writes `~/.config/cvelio/profile.yaml` and offers to pull GitHub/LinkedIn evidence if tokens are present.

## 3. Build your first tailored resume

Copy a job posting to your clipboard and pipe it into Cvelio:

```sh
pbpaste | make cv COMPANY=Stripe
```

Or generate from a role title without a posting:

```sh
make cv ROLE="Senior Backend Engineer" MARKET="US Remote"
```

When `TEMPLATE` and `PROVIDER` are omitted, Cvelio drafts all three templates (`corporate`, `engineering`, `modern`), compiles clean PDFs under `~/Desktop/cvelio/<company>/<template>/`, and prints a deterministic comparison table in your terminal.
