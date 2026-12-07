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

Cvelio reads the document header locally (`pypdf` for PDFs) and sends redacted document text to your configured model. It restores the name and contact in the YAML on your machine. If the header has no recognizable name, use `CVELIO_IMPORT_NAME="Your Name" make init FROM="old-cv.pdf"` or `cvelio init --name "Your Name" old-cv.pdf`. The name and source filenames stay local.

## Local identity redaction

During `make cv`, Cvelio keeps personal identifiers on your machine:

1. **Removed before the LLM call**: `name`, `contact`, and `private_values` are stripped from the serialized profile sent to the model.
2. **Masked everywhere in profile and evidence**:
   - Your name, location, email, phone (including punctuation/formatting variants for numbers with 7+ digits), and contact URLs.
   - Personal handles extracted from `github.com/<user>` and `linkedin.com/in/<handle>`.
   - Any additional email address found anywhere in the profile or evidence.
   - Every string listed in `private_values` (such as confidential client or codename strings).
3. **Re-injected locally**: the model writes with `"Candidate"` and an empty contact list; Cvelio injects your real `name` and `contact` locally right before LaTeX compilation.

The filter also covers `make init`, `make enrich`, pasted postings, context from saved postings, and model drafts sent for shortening. GitHub enrichment keeps technical evidence from private repositories and uses placeholders for their names during model calls. Employers, dates, technical details, and other career facts can still identify someone indirectly. Put alternate names or other sensitive strings written in free-form notes in `private_values` so the filter can recognize them.
