---
title: Building Resumes
description: Build from pasted job postings or generic role titles, manage versioned folders, and inspect build provenance.
---

## From a job posting

Pipe directly from the macOS clipboard or paste interactively:

```sh
pbpaste | make cv
pbpaste | make cv COMPANY=Stripe TEMPLATE=engineering PROVIDER=anthropic
```

Without a pipe, `make cv` prompts you to paste the job description and terminate with `EOF` on its own line. If `COMPANY` is omitted, Cvelio prompts on `/dev/tty` (even when stdin is piped) or infers the employer from the posting.

Every real posting analyzed is saved in `~/.config/cvelio/cvelio.db` (outside the repo and outside your Desktop folder, so `make clean` never touches it).

## From a role title (`ROLE=`)

When you only have a target title and no full job description, use `ROLE=` and optionally `MARKET=`:

```sh
make cv ROLE="Senior Backend Developer" MARKET="LATAM hybrid"
make cv ROLE="QA Lead" MARKET="Mexico City onsite" LANGUAGE=Spanish COMPANY=roles
```

In `ROLE=` mode, Cvelio:

1. Matches similar past postings in `~/.config/cvelio/cvelio.db` (ignoring generic words like *Senior* or *Engineer* when domain keywords are present).
2. Aggregates recurring keywords and requirements from up to 8 matching postings.
3. Synthesizes a realistic brief anchored to the current year, market/work mode, and language before tailoring your profile.

Synthetic runs are **not** written back into the `postings` table (only saved as comparison runs so you can review them later with `make report`).

## Multi-template runs and single-style rebuilds

When both `TEMPLATE` and `PROVIDER` are omitted, Cvelio drafts all three templates in parallel (`corporate`, `engineering`, `modern`), assigning each template a provider shuffled from the ones with active keys.

To rebuild just one style with a specific provider:

```sh
pbpaste | make cv COMPANY=Stripe TEMPLATE=engineering PROVIDER=gemini
```

## Output layout and dated versioning

PDFs are published with zero `.tex`, `.aux`, or `.log` clutter at:

```text
~/Desktop/cvelio/<company>/<template>/<your-name>-<role>.pdf
```

When no `COMPANY` is given in `ROLE=` mode, resumes are saved under `~/Desktop/cvelio/roles/`. On headless systems without a Desktop directory, Cvelio falls back to `~/cvelio/`. Override anytime with `OUT=`, `$CVELIO_OUT`, or `output_dir` in `~/.config/cvelio/config.yaml`.

- **First build**: written directly in the template folder.
- **Reused filename**: Cvelio atomically moves the previous PDF into a subfolder named after its file modification date (`YYYY-MM-DD/`) and saves the new PDF under today's date (`YYYY-MM-DD/` or `YYYY-MM-DD-2/`). Pass `OVERWRITE=1` (`--overwrite`) to replace the existing PDF in place instead.
- **Concurrent safety**: publication locks the target directory via `fcntl.flock`, preserving every PDF even during parallel runs.
- **`FILE_ROLE`**: if a new posting has a slightly different title than an earlier build for the same application, set `FILE_ROLE="Backend Engineer"` to keep the filename consistent while tailoring to the new posting.

## Build history & interview prep (`make report`)

Every completed build saves its full comparison run, scores (`Match`, `Grounded`, `Study gap`, `Baseline`), models, SHA-256 hashes, and bridged interview-prep claims into `~/.config/cvelio/cvelio.db` (never inside the shareable PDF, and leaving your Desktop output folder clean with PDFs only):

```sh
make report                                      # List recent runs, winners, scores, and models
make report ID=1                                 # Full table, guide, and bridged claims for Run #1
make report COMPANY=roles ROLE="Applied AI"      # Filter saved runs by folder or role
make report FILE=~/Desktop/cvelio/.../resume.pdf # Look up any PDF by SHA-256 even if renamed
```
