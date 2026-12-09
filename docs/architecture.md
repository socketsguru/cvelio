---
title: Architecture & Testing
description: How Cvelio processes profiles, isolates personal identity, renders PDFs, and verifies correctness with a 99% coverage suite.
---

## Build pipeline

```mermaid
flowchart TD
    subgraph LOCAL_IN["1 · Local Sources (~/.config/cvelio/)"]
        P[("profile.yaml\n+ evidence/*.yaml")]:::store
        H[("cvelio.db\n(SQLite)")]:::store
        J(["Job Posting or ROLE= Brief"]):::input
    end

    subgraph PRIVACY["2 · Local Privacy Boundary"]
        R{{"Local PII Redaction\nstrip name, contact, handles -> [withheld]"}}:::privacy
    end

    subgraph MODEL["3 · External Model Layer (Zero PII)"]
        T["Parallel LLM Tailoring\nAnthropic · Gemini · OpenRouter"]:::llm
        V("Normalize JSON\n+ Reject Weak Wording"):::validate
    end

    subgraph RENDER["4 · Local Typesetting, Fit & Audit"]
        I{{"Restore Real Name & Contact"}}:::privacy
        L[["Tectonic LaTeX Engine\nLatin Modern PDF"]]:::render
        FIT{"Fits target pages?"}:::decision
        S("Shorten pass\nmax 2x, anonymous"):::trim
        PUB[("Atomic flock Publish\n~/Desktop/cvelio/company/template/*.pdf")]:::output
        CMP(["Deterministic PDF Comparison\n70% Reqs · 20% Keywords · 10% Examples\n-> Saved in cvelio.db"]):::output
    end

    P ==> R
    H -. "ROLE= history match" .-> J
    J ==> T
    R ==>|"redacted text"| T
    T ==> V
    V ==> I
    I ==> L
    L --> FIT
    FIT -. "No · shrink/trim" .-> S
    S -.-> I
    FIT ==>|"Yes · clean fit"| PUB
    PUB ==>|"pypdf text extract"| CMP

    classDef store fill:#272017,stroke:#F59E0B,color:#FEF3C7,stroke-width:1.8px
    classDef input fill:#1E2436,stroke:#60A5FA,color:#DBEAFE,stroke-width:1.8px
    classDef privacy fill:#38161E,stroke:#F43F5E,color:#FFE4E6,stroke-width:2px
    classDef llm fill:#1F1D36,stroke:#A78BFA,color:#EDE9FE,stroke-width:1.8px
    classDef validate fill:#1B2632,stroke:#38BDF8,color:#E0F2FE,stroke-width:1.6px
    classDef render fill:#16292B,stroke:#2DD4BF,color:#CCFBF1,stroke-width:1.8px
    classDef decision fill:#2E2216,stroke:#FB923C,color:#FFEDD5,stroke-width:1.8px
    classDef trim fill:#2A1F2D,stroke:#E879F9,color:#FAE8FF,stroke-width:1.5px,stroke-dasharray:4 3
    classDef output fill:#132A20,stroke:#34D399,color:#D1FAE5,stroke-width:2px
```

## Module breakdown

- **`src/cvelio/cli.py`** — Argument parsing, interactive prompts (`init`, `enrich`, `build`, `report`, `show`, `templates`, `doctor`), parallel variant orchestration, and SQLite run logging.
- **`src/cvelio/profile.py`** — Profile YAML validation, PDF/text source import (`pypdf`), and local identity/PII redaction (`for_tailoring`).
- **`src/cvelio/enrich.py`** — GitHub REST pagination/metadata fetching, Apify LinkedIn profile & post fetching, JSON pruning, batched digestion, and evidence loading.
- **`src/cvelio/llm.py`** — Zero-SDK HTTP clients for Anthropic, Gemini, and OpenRouter with backoff retries and JSON extraction.
- **`src/cvelio/tailor.py`** — Prompts, gap policies, synthetic role-brief generation, JSON normalization, weak-wording enforcement, and resume shortening.
- **`src/cvelio/render.py`** — LaTeX escaping, template rendering, Tectonic compilation, automatic font/margin fit loop, and atomic `fcntl.flock` versioned publishing.
- **`src/cvelio/report.py`** — Deterministic whole-term matching, unverified-term auditing, Markdown fit reports, and multi-PDF comparison scoring.
- **`src/cvelio/history.py`** — Local WAL-mode SQLite store (`~/.config/cvelio/cvelio.db`) for job postings, CV comparison runs, scored PDF builds (with SHA-256 lookup), and token-based role matching.
- **`src/cvelio/config.py`** — User settings (`~/.config/cvelio/config.yaml`), AWS SSM Parameter Store secret resolution, and GitHub token fallback chain.

## Testing & coverage

Run the full test suite (unit, integration, and subprocess E2E with a local HTTP mock provider) and generate an HTML branch-coverage report:

```sh
make test
```

Run individual test tiers:

```sh
make test TEST_ARGS="-m unit"
make test TEST_ARGS="-m integration"
make test TEST_ARGS="-m e2e"
```

Tests are organized by module under `tests/` (`test_cli.py`, `test_cli_e2e.py`, `test_config.py`, `test_enrich.py`, `test_history.py`, `test_llm.py`, `test_profile.py`, `test_render.py`, `test_report.py`, `test_tailor.py`) with automatic config cache isolation in `tests/conftest.py`.
