---
title: Master Profile & Privacy
description: How profile.yaml stores your career facts and how Cvelio redacts personal identity before calling any model.
---

Your career source of truth lives outside the repository at `~/.config/cvelio/profile.yaml` (override with `PROFILE=path` or `CVELIO_PROFILE`). Because it stays outside the repo, `make clean` never touches it.

## Structure of `profile.yaml`

A valid profile requires `name` and at least one entry in `experience` or `education`.

```yaml
name: Ana Torres
headline: Senior Software Engineer
contact:
  email: ana@example.com
  phone: "+52 55 5555 0101"
  location: Guadalajara, Mexico
  links:
    - github.com/anadev
    - linkedin.com/in/ana-torres
summary: Backend engineer focused on distributed Go and Python systems.
experience:
  - company: Rutalia
    title: Tech Lead
    start: Mar 2022
    end: Present
    highlights:
      - Built Go microservices and REST APIs handling 40k req/min.
    tech: [Go, PostgreSQL, Docker]
education:
  - school: UNAM
    degree: B.Sc. Computer Science
    end: "2018"
skills:
  Languages: [Go, Python, Rust]
private_values:
  - Internal Project North
notes:
  - Always note when a certification has expired.
```

## Importing existing documents

You can bootstrap or regenerate `profile.yaml` from existing PDFs, text files, or Markdown notes:

```sh
make init FROM="old-cv.pdf linkedin.txt" FORCE=1
```

Cvelio extracts text locally (`pypdf` for PDFs), asks your configured LLM to structure every fact without inventing numbers or embellishing, and writes a clean YAML file you can edit by hand.

## Local identity redaction

During `make cv`, Cvelio keeps personal identifiers on your machine:

1. **Removed before the LLM call**: `name`, `contact`, and `private_values` are stripped from the serialized profile sent to the model.
2. **Masked everywhere in profile and evidence**:
   - Your name, location, email, phone (including punctuation/formatting variants for numbers with 7+ digits), and contact URLs.
   - Personal handles extracted from `github.com/<user>` and `linkedin.com/in/<handle>`.
   - Any additional email address found anywhere in the profile or evidence.
   - Every string listed in `private_values` (such as confidential client or codename strings).
3. **Re-injected locally**: the model writes with `"Candidate"` and an empty contact list; Cvelio injects your real `name` and `contact` locally right before LaTeX compilation.

> Redaction applies to resume tailoring (`make cv`). Profile import (`make init FROM=...`) and evidence enrichment (`make enrich`) are separate operations.
