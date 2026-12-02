# Cvelio

Cvelio writes a resume aimed at one job posting. You keep a single career profile in `~/.config/cvelio/profile.yaml`; for each posting, a language model selects and reframes the facts that matter for that role, and LaTeX typesets a clean PDF in Latin Modern.

## Requirements

You need [uv](https://docs.astral.sh/uv/), GNU Make, and [Tectonic](https://tectonic-typesetting.github.io) (on macOS, `brew install tectonic`).

Set at least one LLM API key (`ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, or `OPENROUTER_API_KEY`) in your environment, in a local `.env` file, or in AWS Parameter Store during `make init`.

## Commands

| Command | What it does |
| --- | --- |
| `make init` | Configures preferences, builds your profile from docs or pasted notes, and optionally runs GitHub/LinkedIn enrichment |
| `make enrich` | Refreshes evidence from your GitHub repositories (personal + organizations) and LinkedIn |
| `pbpaste \| make cv` | Builds tailored PDF resumes from your clipboard |
| `make cv` | Lets you paste a job posting directly in the terminal (end with `EOF`) |
| `make cv ROLE="..."` | Builds for a generic role title when no posting exists (uses saved posting history + market context) |
| `make show` | Lists the exact paths of your raw profile, evidence, and saved posting history (`FULL=1` prints profile + evidence) |
| `make doctor` | Checks Tectonic, your profile, evidence, and API keys |
| `make test` | Runs unit, integration, and end-to-end tests and prints a link to the HTML coverage report |
| `make clean` | Deletes `output/`, caches, and `.venv`; keeps `~/.config/cvelio/` intact |

### Tests and coverage

Run `make test` to measure line and branch coverage, including CLI subprocesses. The command prints the local URL for `htmlcov/index.html`. Open it to see executed lines and branches by source file.

Run an individual group with `make test TEST_ARGS="-m unit"`, `make test TEST_ARGS="-m integration"`, or `make test TEST_ARGS="-m e2e"`. Each run refreshes the report for the selected tests. The end-to-end tests use a local HTTP provider and isolated sample profiles. Tests that compile PDFs require Tectonic.

### 1. Set up your profile

```sh
make init FROM="resume.pdf notes.txt"   # convert existing documents into your profile
make init                               # or paste career notes interactively (end with EOF)
```

`make init` walks you through:

- **Voice:** `implied` writes without pronouns ("Software engineer with 12+ years..."), while `first` writes the summary with "I".
- **Grammatical gender:** used only where a language requires agreement (such as "Ingeniero" or "Ingeniera" in Spanish).
- **API key storage:** skip if using environment variables or `.env`, or point Cvelio at an AWS Parameter Store prefix (e.g. `/myteam/keys/`) to read `<prefix>/anthropic`, `<prefix>/gemini`, `<prefix>/openrouter`, and `<prefix>/apify`.
- **Profile & enrichment:** builds `~/.config/cvelio/profile.yaml` and offers to pull evidence from GitHub and LinkedIn right away.

### 2. Refresh evidence from GitHub and LinkedIn

```sh
make enrich
```

Cvelio writes evidence files under `~/.config/cvelio/evidence/` without modifying your main `profile.yaml`:

- **GitHub:** reads descriptions, languages, topics, and READMEs (never source code) across your personal repositories and organizations you belong to, including archived repositories. Uses `GITHUB_TOKEN`, the `gh` CLI, or git's credential helper.
- **LinkedIn:** fetches your profile and recent posts via [Apify](https://apify.com) (requires `APIFY_TOKEN` and a LinkedIn URL in your profile's `links` or `LINKEDIN=...`).

Use `make show` anytime to see the exact file paths feeding your builds and inspect or edit them with `less` or `cat`.

### 3. Build resumes for a posting (or a generic role)

```sh
pbpaste | make cv
pbpaste | make cv COMPANY=Stripe TEMPLATE=engineering PROVIDER=gemini
```

Or run `make cv`, paste the job description, and type `EOF` on its own line to finish. Every real posting analyzed is also saved to `~/.config/cvelio/history.jsonl` (outside `output/`, so `make clean` keeps it).

When an employer only gives a title without listing technologies, pass `ROLE=` (and optionally `MARKET=`):

```sh
make cv ROLE="Senior Backend Developer" MARKET="LATAM hybrid"
make cv ROLE="Senior Data Analyst" MARKET="US Remote" COMPANY=General
make cv ROLE="Quality Assurance Engineer" MARKET="Mexico City onsite" LANGUAGE=Spanish
```

In `ROLE=` mode, Cvelio aggregates recurring technologies and requirements from matching past postings in `history.jsonl` (if any exist) and uses the model to complete a realistic brief for the current year, market, and language before tailoring your profile.

When `TEMPLATE` and `PROVIDER` are omitted, Cvelio builds all three templates (`corporate`, `engineering`, `academic`), each drafted by a provider drawn at random from those with keys configured. Output PDFs are saved cleanly with no `.tex` or `.md` clutter at:

```text
output/<company>/<template>/<your-name>-<role>.pdf
```

The first PDF goes directly in the template folder. When the filename is reused, Cvelio moves the original into a subfolder named after its file modification date and saves the new PDF in a subfolder named after the local build date. Every PDF keeps the same filename, for example `2026-12-01/ana-torres-backend-engineer.pdf` and `2026-12-02/ana-torres-backend-engineer.pdf`. Further versions on the same day use folder names such as `2026-12-02-2`. Builds also move matching PDFs saved with the previous dated filename format into these subfolders.

If the posting title differs from the title in an existing PDF filename for the same application, set `FILE_ROLE` to the original title. Cvelio uses it for the filename and still tailors the new PDF to the pasted posting.

The output root also contains a local `.cvelio-builds.jsonl` log with the provider, requested model, template, and generation time for each successful PDF. Match the SHA-256 hash to find a record after the PDF is renamed. Provider aliases are recorded as requested, and the log is kept outside the PDF.

At the end of the build, Cvelio compares the finished PDFs against the same posting. **ATS terms** measures posting keywords found in the extracted PDF text. **Backed terms** counts the subset also found in your profile and evidence. **In examples** counts backed terms used in paragraphs or experience bullets. **Requirements** shows complete and partial matches for must-haves with concrete text signals. The match score weights tracked requirements at 70%, backed terms at 20%, and their presence in examples at 10%, adjusting the weights when either requirements or keywords are unavailable. The terminal shows the highest and lowest matches with reasons, or reports a tie. This comparison runs locally and measures text alignment. It provides no calibrated estimate of interview or ATS outcomes.

During `make cv`, Cvelio adds your name, location, email, phone, and contact links locally when it renders the PDF. It removes those fields before sending the profile and masks matching text in the profile and evidence. To mask additional values such as internal project names, add a `private_values` list of strings to your profile. The model still receives the remaining career history, evidence, and job posting. This applies to CV generation, while profile import and evidence enrichment are separate operations.

If `COMPANY=` is not passed, Cvelio prompts for the company name on the terminal (or infers it from the posting if run non-interactively).

| Option | Meaning | Default |
| --- | --- | --- |
| `COMPANY` | Target company folder name | prompted / inferred |
| `ROLE` | Role title when building without a job posting | none (reads stdin) |
| `FILE_ROLE` | Role title to use in the PDF filename | title from the analysis |
| `MARKET` | Market, region, or work mode for `ROLE=` (e.g. `"LATAM hybrid"`, `"US Remote"`) | `Global / Remote` |
| `TEMPLATE` | `corporate`, `engineering`, or `academic` | all three |
| `PROVIDER` | Model provider: `anthropic`, `gemini`, or `openrouter` (uses default model) | random per template |
| `MODEL` | Optional override for the provider's default model (rarely needed) | provider default |
| `FILL` | Gap-filling policy from `0` to `1` (see below) | `0.8` |
| `FORCE=1` | Omit the watermark even when `FILL > 0.8` (80%) | off |
| `LANGUAGE` | Language of the resume (e.g. `Spanish`) | `English` |
| `PAGES` | Target length (`1` or `2`) | template default |
| `OUT` | Output root folder | `./output` |
| `PROFILE` | Alternate profile YAML path | `~/.config/cvelio/profile.yaml` |

### Filling gaps & watermark (`FORCE=1`)

| `FILL` | Policy | What it does |
| --- | --- | --- |
| `0` | strict | Adds nothing outside your profile and evidence. |
| `0.25–0.8` | adjacent | Highlights demonstrated transferable experience. When a related tool is applicable, the CV names the tool actually used and what it achieved. The fit assessment marks specific missing requirements with supported equivalents as partial. |
| `1` | aspirational | Drafts a full aspirational resume adding missing skills to summary and bullets. |

Whenever `FILL` exceeds **`0.8` (80% Pareto threshold**, configurable via `watermark_fill` in `~/.config/cvelio/config.yaml`), generated PDFs carry a `DRAFT / UNVERIFIED CLAIMS` watermark so unverified drafts are not sent by accident. Pass **`FORCE=1`** (`pbpaste | make cv FILL=1 FORCE=1`) to remove the watermark after reviewing the terminal summary. Employers, job titles, dates, degrees, certifications, and numbers always come strictly from your profile.

## Templates

| Template | Best for | Look & writing |
| --- | --- | --- |
| `corporate` | Enterprises, banks, consultancies, government | Latin Modern serif, black ink, ruled uppercase headings; formal tone emphasizing scale, compliance, and cross-team delivery |
| `engineering` | Tech companies, AI labs, product engineering teams | Latin Modern high-signal layout, slate rules; direct tone emphasizing systems architecture, metrics, ownership, and projects |
| `academic` | Universities, research labs, graduate programmes | Latin Modern serif, small caps, burgundy rules; education first, methods, research, and publications |

## Models

When you specify `PROVIDER=`, Cvelio automatically uses that provider's best model. You **do not** need to specify `MODEL=` unless you want to override it with a different model:

| Provider | Key | Default model | Notes |
| --- | --- | --- | --- |
| `anthropic` | `ANTHROPIC_API_KEY` | `claude-opus-5-5` | Top reasoning & writing for corporate & engineering resumes |
| `gemini` | `GEMINI_API_KEY` | `gemini-3.8-flash` | Ultra-fast drafting via Vertex AI or Google AI Studio |
| `openrouter` | `OPENROUTER_API_KEY` | `~openai/gpt-terra-latest` | Dynamic rolling alias; automatically routes to latest GPT Terra |

### Examples with Providers

```sh
# Draft using Anthropic's Claude Opus 5.5 (no MODEL needed):
make cv ROLE="AWS Cloud Engineer" COMPANY="Qualtop" PROVIDER=anthropic TEMPLATE=corporate

# Draft in Spanish for a Mexican fintech using Opus 5.5:
make cv ROLE="DevOps Lead" COMPANY="BMV" MARKET="Mexico City Hybrid" PROVIDER=anthropic LANGUAGE=Spanish

# Draft using OpenRouter's latest GPT Terra:
make cv ROLE="Senior Backend Engineer" COMPANY="Stripe" PROVIDER=openrouter TEMPLATE=engineering

# Draft using Google Gemini:
make cv ROLE="Solutions Architect" COMPANY="Google" PROVIDER=gemini TEMPLATE=engineering

# Only pass MODEL= if you explicitly want to test a different model:
make cv ROLE="Cloud Architect" PROVIDER=openrouter MODEL="anthropic/claude-3.5-sonnet"
```

To persist a custom model per provider, set `<PROVIDER>_MODEL` (e.g. `OPENROUTER_MODEL=...`) in your environment, `.env`, or under `env:` in `~/.config/cvelio/config.yaml`.

## Develop

```sh
make test
```

## License

Public domain, under [the Unlicense](LICENSE).
