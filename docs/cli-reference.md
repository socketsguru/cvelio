---
title: CLI & Makefile Reference
description: Complete reference of Makefile commands, cvelio subcommands, flags, and environment variables.
---

## Makefile targets

| Target | Purpose |
| --- | --- |
| `make help` | Print command summary and all options |
| `make init` | Configure preferences, create `profile.yaml`, and optionally enrich |
| `make init FROM="cv.pdf notes.md"` | Import existing documents into `profile.yaml` (`FORCE=1` overwrites) |
| `make enrich` | Refresh GitHub and LinkedIn evidence under `~/.config/cvelio/evidence/` |
| `pbpaste \| make cv` | Tailor all 3 templates from clipboard posting |
| `make cv ROLE="..." MARKET="..."` | Tailor from a synthesized role brief using local SQLite history |
| `make report` | List saved CV runs, winners, models, and scores (`ID=`, `COMPANY=`, `ROLE=`, or `FILE=`) |
| `make show` | List paths and sizes of config, profile, evidence, and SQLite DB (`FULL=1` prints combined text) |
| `make templates` | List available LaTeX templates |
| `make doctor` | Check Tectonic, profile validity, settings, API keys, and optional tokens |
| `make test` | Run unit, integration, and E2E tests with line + branch HTML coverage |
| `make clean` | Delete caches, `.venv`, and `web/` + `docs-site/` build artifacts (preserves resumes and `~/.config/cvelio/`) |

## Build options

| Makefile var | CLI flag | Default | Description |
| --- | --- | --- | --- |
| `COMPANY` | `-c`, `--company` | prompted / inferred (`roles` in `ROLE=` mode) | Target folder name under the output directory |
| `ROLE` | `--role` | none | Target title for the PDF filename. Without a pasted posting, use it to synthesize a role brief. |
| `FILE_ROLE` | `--file-role` | `ROLE` or inferred title | Override the role portion of the PDF filename |
| `MARKET` | `--market` | `Global / Remote` | Region, city, or work mode for `ROLE=` |
| `TEMPLATE` | `-t`, `--template` | all 3 | `corporate`, `engineering`, or `modern` |
| `PROVIDER` | `--provider` | shuffled available | `anthropic`, `gemini`, or `openrouter` |
| `MODEL` | `--model` | provider default | Override model name |
| `FILL` | `--fill` | `0.8` | Target match / gap-filling policy (`0` strict, `0.01–0.8` bridge toward target, `>0.8` aspirational draft) |
| `FORCE=1` | `--force` | off | Omit `DRAFT` watermark when `FILL > watermark_fill` |
| `OVERWRITE=1` | `--overwrite` | off | Replace an existing PDF in place instead of creating dated folders |
| `LANGUAGE` | `--lang` | `English` | Resume and analysis language |
| `PAGES` | `--pages` | template default (`2`) | Target page count (`1` or `2`) |
| `OUT` | `-o`, `--out` | `~/Desktop/cvelio` (fallback `~/cvelio`) | Output root directory |
| `PROFILE` | `--profile` | `~/.config/cvelio/profile.yaml` | Alternate profile YAML path |

A posting piped to stdin takes precedence over the role brief even when `ROLE` is set. The PDF filename omits the `MARKET` suffix unless you explicitly include it in `FILE_ROLE`.

## Environment variables

| Variable | Purpose |
| --- | --- |
| `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` | Provider API keys |
| `ANTHROPIC_MODEL`, `GEMINI_MODEL`, `OPENROUTER_MODEL`, `CVELIO_MODEL` | Persistent model overrides |
| `ANTHROPIC_BASE_URL`, `GEMINI_BASE_URL`, `OPENROUTER_BASE_URL` | Custom API endpoint base URLs |
| `CVELIO_PROVIDER` | Default provider for single-variant runs |
| `CVELIO_PROFILE` | Default profile path override |
| `CVELIO_OUT` | Default output root directory override |
| `CVELIO_SSM_PREFIX`, `CVELIO_SSM_REGION` | AWS Parameter Store secret lookup overrides |
| `GITHUB_TOKEN`, `APIFY_TOKEN` | Tokens for `make enrich` |
| `XDG_CONFIG_HOME` | Base directory for `cvelio/` config, profile, evidence, and history |
