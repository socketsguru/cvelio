---
title: GitHub & LinkedIn Enrichment
description: Pull project evidence from GitHub repositories and LinkedIn posts without editing profile.yaml.
---

`make enrich` gathers concrete evidence from your public and private GitHub repositories and your LinkedIn profile and posts. Results are digested into separate YAML files under `~/.config/cvelio/evidence/` (`github.yaml`, `linkedin.yaml`).

Your master `profile.yaml` is **never modified** by enrichment. You can inspect, edit, or delete any evidence file freely.

## Running enrichment

```sh
make enrich
make enrich ONLY=github
make enrich ONLY=linkedin LINKEDIN="https://www.linkedin.com/in/your-handle"
```

## GitHub evidence

Cvelio reads repository metadata — descriptions, languages, topics, and README excerpts (up to 2,500 characters per repository, up to 40 most recently pushed non-fork repositories across your personal account and organizations, including archived projects). **Source code is never read.**

Token resolution order:

1. `GITHUB_TOKEN` (environment variable, `.env`, or AWS Parameter Store `github` secret)
2. `gh auth token` (if the GitHub CLI is installed and signed in)
3. `git credential fill` for `github.com` (non-interactive, `GIT_TERMINAL_PROMPT=0`)

Repositories are digested in batches of 5. Cvelio removes identified personal data and uses placeholders for private repository names in prompts, while still sending their filtered README excerpts and technical metadata. It restores the repository names locally in `~/.config/cvelio/evidence/github.yaml`.

## LinkedIn evidence

LinkedIn enrichment fetches your public profile and up to 30 recent posts (excluding reposts) through [Apify](https://apify.com) actors (`harvestapi~linkedin-profile-scraper` and `harvestapi~linkedin-profile-posts`).

- Set `APIFY_TOKEN` in your environment, `.env`, or AWS Parameter Store.
- Add your `linkedin.com/in/...` URL under `contact.links` in `profile.yaml`, or pass `LINKEDIN=...`.
- The public profile URL is used for the Apify lookup. Cvelio removes detected names, handles, contact details, and tracking fields before sending the career text to the model for digestion into `~/.config/cvelio/evidence/linkedin.yaml`.

## Inspecting combined inputs

Run `make show` to see exact file paths, line counts, byte sizes, and saved posting count:

```sh
make show           # list paths and sizes
make show FULL=1    # print the combined profile + evidence text
```
