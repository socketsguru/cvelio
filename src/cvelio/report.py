"""Deterministic checks on a tailored resume: no model involved, so they can be trusted."""
import re
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path


def resume_text(resume: dict) -> str:
    parts = [resume["headline"]]
    for section in resume["sections"]:
        parts.append(section["heading"])
        parts += section["paragraphs"]
        for entry in section["entries"]:
            parts += [entry["title"], entry["subtitle"], *entry["bullets"]]
        for skill in section["skills"]:
            parts += [skill["label"], *skill["items"]]
    return "\n".join(parts)


def contains(text: str, term: str) -> bool:
    """Whole-term, case-insensitive match that tolerates a plural: 'Go' never matches 'Google'."""
    term = " ".join(term.lower().split())
    if not term:
        return False
    pattern = r"(?<![a-z0-9])" + re.escape(term).replace(r"\ ", r"\s+") + r"(?:s|es)?(?![a-z0-9])"
    return re.search(pattern, text.lower()) is not None


@dataclass(frozen=True)
class ComparisonResume:
    template: str
    path: Path
    text: str
    result: dict
    provider: str = ""
    model: str = ""
    pages: int = 0
    sha256: str = ""
    published_as: str = ""


def _model_label(provider: str, model: str) -> str:
    if provider and model:
        return f"{provider}/{model}"
    return model or provider


def styled(text: str, code: str, *, color: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if color else text


def _requirement_rules(analysis: dict, posting: str) -> dict:
    """Keep measurable must-haves whose groups can all be traced to the posting."""
    must_have = {term.casefold() for term in analysis["must_have"]}
    rules = {}
    seen = set()
    for signal in analysis.get("requirement_signals", []):
        label = signal["requirement"]
        if label.casefold() not in must_have:
            continue
        groups = [tuple(sorted({t.casefold() for t in group if contains(posting, t)}))
                  for group in signal["groups"]]
        groups = tuple(sorted(set(groups)))
        if groups and all(groups) and groups not in seen:
            rules[label] = groups
            seen.add(groups)
    return rules


def _requirement_points(rules: dict, matches) -> dict[str, int]:
    points = {}
    for label, groups in rules.items():
        matched = sum(any(matches(term) for term in group) for group in groups)
        points[label] = 2 if matched == len(groups) else int(matched > 0)
    return points


def evaluate(resumes: list[ComparisonResume], posting: str, profile: str, target: str, *,
             fill: float | None = None, synthetic: bool = False, draft: bool = False) -> dict | None:
    """Compute deterministic per-template scores and run-level metadata for storage and display."""
    if not resumes:
        return None

    strict = fill is not None and fill == 0
    target_pct = None if (fill is None or fill == 0) else round(fill * 100)
    analyses = [resume.result["analysis"] for resume in resumes]
    keywords = {}
    for analysis in analyses:
        for term in analysis["keywords"]:
            if contains(posting, term):
                keywords.setdefault(term.casefold(), term)
    rules = max((_requirement_rules(analysis, posting) for analysis in analyses), key=len)
    total = len(keywords)
    required = len(rules)
    source = "role brief" if synthetic else "job posting"
    title = "Draft comparison" if draft else "CV comparison"

    if not (total or required):
        return {
            "empty": True,
            "title": title,
            "target": target,
            "source": source,
            "target_pct": target_pct,
            "baseline": 0,
            "profile_reqs_full": 0,
            "profile_reqs_partial": 0,
            "reqs_total": 0,
            "keywords_total": 0,
            "leaders": [],
            "rows": [],
            "missed": {},
            "gaps": [],
            "bridged": [],
        }

    def backed_by_profile(term):
        return contains(profile, term)

    profile_points = _requirement_points(rules, backed_by_profile)
    profile_full = sum(points == 2 for points in profile_points.values())
    profile_partial = sum(points == 1 for points in profile_points.values())
    profile_terms = sum(backed_by_profile(term) for term in keywords.values())
    available_weight = (70 if required else 0) + (30 if total else 0)

    def alignment(points, terms, examples):
        fit = Fraction(sum(points.values()), 2 * required) if required else 0
        term_fit = Fraction(terms, total) if total else 0
        example_fit = Fraction(examples, total) if total else 0
        return 100 * (70 * fit + 20 * term_fit + 10 * example_fit) / available_weight

    ceiling = alignment(profile_points, profile_terms, profile_terms)
    rows = []
    for resume in resumes:
        additions = [entry["claim"] for entry in resume.result.get("added", [])]

        def backed(term):
            return (contains(resume.text, term) and backed_by_profile(term)
                    and not any(contains(claim, term) or contains(term, claim) for claim in additions))

        def in_pdf(term):
            return contains(resume.text, term)

        match_pred = backed if (strict or target_pct is None) else in_pdf
        matched_terms = [term for term in keywords.values() if match_pred(term)]
        backed_terms = [term for term in keywords.values() if backed(term)]
        ungrounded_terms = [term for term in matched_terms if not backed(term)]
        sections = resume.result.get("resume", {}).get("sections", [])
        examples = [paragraph for section in sections for paragraph in section["paragraphs"]]
        examples += [bullet for section in sections for entry in section["entries"] for bullet in entry["bullets"]]
        example_terms = [term for term in matched_terms if any(contains(line, term) for line in examples)]
        backed_examples = [term for term in backed_terms if any(contains(line, term) for line in examples)]
        points = _requirement_points(rules, match_pred)
        grounded_points = _requirement_points(rules, backed)
        score = alignment(points, len(matched_terms), len(example_terms))
        grounded_score = alignment(grounded_points, len(backed_terms), len(backed_examples))
        extra_terms = [
            term for term in ungrounded_terms
            if not any(contains(claim, term) or contains(term, claim) for claim in additions)
        ]
        all_bridged = list(dict.fromkeys([*additions, *extra_terms])) if target_pct is not None else []
        rows.append({
            "template": resume.template,
            "provider": resume.provider,
            "model": resume.model,
            "path": str(resume.path),
            "published_as": resume.published_as,
            "sha256": resume.sha256,
            "pages": resume.pages,
            "score": score,
            "match": round(score),
            "grounded_score": grounded_score,
            "grounded": round(grounded_score),
            "study_gap": max(0, round(score) - round(grounded_score)),
            "reqs_complete": sum(value == 2 for value in points.values()),
            "reqs_partial": sum(value == 1 for value in points.values()),
            "keywords_matched": len(matched_terms),
            "examples_matched": len(example_terms),
            "grounded_points": grounded_points,
            "bridged_claims": all_bridged,
        })

    rows.sort(key=lambda item: (item["match"], item["grounded"]), reverse=True)
    best = rows[0]["match"]
    leaders = [row["template"] for row in rows if row["match"] == best]
    for row in rows:
        row["is_recommended"] = row["template"] in leaders

    missed = {}
    for row in rows:
        for label, value in row["grounded_points"].items():
            if value < profile_points[label]:
                missed.setdefault(label, []).append(row["template"])

    gaps = [label for label, value in profile_points.items() if value < 2]
    bridged = list(dict.fromkeys(
        claim for row in rows if row["is_recommended"] for claim in row["bridged_claims"]
    )) if target_pct is not None else []

    return {
        "empty": False,
        "title": title,
        "target": target,
        "source": source,
        "target_pct": target_pct,
        "ceiling": ceiling,
        "baseline": round(ceiling),
        "profile_reqs_full": profile_full,
        "profile_reqs_partial": profile_partial,
        "reqs_total": required,
        "keywords_total": total,
        "leaders": leaders,
        "rows": rows,
        "missed": missed,
        "gaps": gaps,
        "bridged": bridged,
    }


def render_evaluation(data: dict | None, *, color: bool = False) -> str:
    """Format an evaluated (or hydrated from SQLite) comparison into terminal lines."""
    if not data:
        return ""
    lines = [styled(f"{data['title']} · {data['target']} ({data['source']})", "1;36", color=color)]
    if data.get("empty"):
        return "\n".join([*lines, "No comparable keywords or requirements were found in the source."])

    target_pct = data["target_pct"]
    required = data["reqs_total"]
    total = data["keywords_total"]
    ceiling = data.get("ceiling", data["baseline"])
    ceiling_int = data["baseline"]
    rows = data["rows"]
    leaders = data["leaders"]
    has_models = any(row.get("provider") or row.get("model") for row in rows)
    model_hdr = f"  {'Model'}" if has_models else ""

    profile_detail = (
        f" · {data['profile_reqs_full']}/{required} requirements, {data['profile_reqs_partial']} partial"
        if required else ""
    )
    if target_pct is not None:
        header_line = f"  Profile baseline {ceiling_int}/100{profile_detail} · Target FILL {target_pct}%"
        table_header = (
            f"  {'Template':<14}{'Match':>7}{'vs FILL':>10}{'Grounded':>10}{'Study gap':>11}"
            f"{'Reqs':>11}{'Keywords':>10}{'Examples':>10}{model_hdr}"
        )
    else:
        header_line = f"  Profile evidence ceiling {ceiling_int}/100{profile_detail}"
        table_header = (
            f"  {'Template':<14}{'Match':>7}{'Evidence used':>15}{'Reqs':>11}{'Backed':>9}{'Examples':>10}{model_hdr}"
        )
    lines += [header_line, "", styled(table_header, "1;36", color=color)]

    for row in rows:
        name = row["template"]
        requirements = f"{row['reqs_complete']}/{required}" if required else "—"
        if required and row["reqs_partial"]:
            requirements += f" +{row['reqs_partial']}"
        term_label = f"{row['keywords_matched']}/{total}" if total else "—"
        example_label = f"{row['examples_matched']}/{total}" if total else "—"
        match = f"{row['match']}/100"
        model_col = f"  {_model_label(row.get('provider', ''), row.get('model', ''))}" if has_models else ""
        if target_pct is not None:
            delta = row["match"] - target_pct
            vs_fill = f"{delta:+d}%" if delta else "hit"
            grounded = f"{row['grounded']}/100"
            study_gap = row["study_gap"]
            gap_label = f"+{study_gap} pts" if study_gap > 0 else "0"
            line = (
                f"  {name:<14}{match:>7}{vs_fill:>10}{grounded:>10}{gap_label:>11}"
                f"{requirements:>11}{term_label:>10}{example_label:>10}{model_col}"
            )
        else:
            score_val = row.get("score", row["match"])
            used = f"{score_val / ceiling:.0%}" if ceiling else "—"
            line = f"  {name:<14}{match:>7}{used:>15}{requirements:>11}{term_label:>9}{example_label:>10}{model_col}"
        lines.append(styled(line, "1;32", color=color and name in leaders))

    best = rows[0]["match"]
    best_grounded = rows[0]["grounded"]
    draft = data["title"].startswith("Draft")
    if len(rows) > 1:
        label = "Recommended draft" if draft else "Recommended"
        headline = "Tie on the measured criteria." if len(leaders) == len(rows) else f"{label} · {', '.join(leaders)}"
        if target_pct is not None:
            status = f"meets FILL {target_pct}% target" if best >= target_pct else f"below FILL {target_pct}% target ({best}/100)"
            headline += f" ({status})"
        lines += ["", "  " + styled(headline, "1;32", color=color)]
    elif target_pct is not None:
        status = f"Meets FILL {target_pct}% target ({best}/100)" if best >= target_pct else f"Below FILL {target_pct}% target ({best}/100)"
        lines += ["", "  " + styled(status, "1;32" if best >= target_pct else "33", color=color)]

    if target_pct is not None:
        if best < 75:
            match_note = (f"Match ({best}/100): Below 75 — consider another template, higher FILL, "
                          "or adding real evidence to profile.yaml.")
        elif best >= target_pct:
            match_note = f"Match ({best}/100): What recruiters & ATS see — strong fit, ready to send."
        else:
            match_note = (f"Match ({best}/100): Solid fit, slightly below FILL {target_pct}% target — "
                          "usable as-is or raise FILL.")
        used_pct = f"{best_grounded / ceiling:.0%}" if ceiling else "—"
        grounded_note = (f"Grounded ({best_grounded}/100): Literal profile evidence used ({used_pct} of baseline) — "
                         + ("solid real-evidence coverage." if not ceiling or best_grounded >= ceiling_int - 5
                            else "some real profile evidence was left out."))
        study_pts = max(0, best - best_grounded)
        study_note = (f"Study gap (+{study_pts} pts): Bridged portion (Match − Grounded) — prep the bridged items below before interviews."
                      if study_pts > 0 else
                      "Study gap (0 pts): Fully backed by your literal profile — no bridged claims to prep.")
        lines += [
            "",
            "  How to read these scores",
            f"    • {match_note}",
            f"    • Baseline ({ceiling_int}/100): Starting point from literal profile.yaml + evidence/ before FILL bridging.",
            f"    • {grounded_note}",
            f"    • {study_note}",
        ]
    else:
        match_note = (f"Match ({best}/100): Below 75 in strict mode — try FILL=0.8 or add real evidence to profile.yaml."
                      if best < 75 else
                      f"Match ({best}/100): Strong literal match — ready to send.")
        lines += [
            "",
            "  How to read these scores",
            f"    • {match_note}",
            f"    • Baseline ({ceiling_int}/100): Max literal match from profile.yaml + evidence/ (FILL=0 strict).",
        ]

    if data["missed"]:
        lines += ["", "  Available evidence to surface in the CV"]
        lines.extend(f"    • {label} ({', '.join(names)})" for label, names in data["missed"].items())

    if data["gaps"]:
        lines += ["", "  Profile needs more evidence for"]
        lines.extend(f"    • {label}" for label in data["gaps"])

    if target_pct is not None:
        if data["bridged"]:
            lines += ["", "  Bridged claims to prep for interviews (recommended)"]
            lines.extend(f"    • {claim}" for claim in data["bridged"])
        lines += ["", styled(
            f"  Match scores the compiled PDF (70% Reqs, 20% Keywords, 10% Examples). vs FILL compares Match with FILL={target_pct}%.\n"
            "  Grounded shows literal profile backing; Study gap = Match − Grounded.", "2", color=color)]
    else:
        lines += ["", styled("  Match uses literal evidence. In Reqs, +N partials earn half credit each.\n"
                              "  Evidence used compares Match with your profile's ceiling.", "2", color=color)]
    return "\n".join(lines)


def comparison(resumes: list[ComparisonResume], posting: str, profile: str, target: str, *,
               fill: float | None = None, synthetic: bool = False, draft: bool = False, color: bool = False) -> str:
    """Compare completed PDFs against shared text signals and the FILL target, with no extra model call."""
    data = evaluate(resumes, posting, profile, target, fill=fill, synthetic=synthetic, draft=draft)
    return render_evaluation(data, color=color)


def saved_run_view(run: dict, *, color: bool = False) -> str:
    """Re-render a stored SQLite run (with scores, guide, bridged claims, and PDF paths)."""
    builds = run.get("builds") or []
    target = run.get("role") or "Target role"
    if run.get("company"):
        target += f" at {run['company']}"
    source = "role brief" if run.get("source") == "synthetic" else "job posting"
    fill = run.get("fill")
    target_pct = None if (fill is None or fill == 0) else round(float(fill) * 100)
    scored = [b for b in builds if b.get("match_score") is not None]
    header = styled(f"Run #{run['id']} · {run['created_at'][:16].replace('T', ' ')}", "2", color=color)

    if scored:
        rows = [
            {
                "template": b["template"],
                "provider": b["provider"],
                "model": b["requested_model"],
                "match": b["match_score"],
                "grounded": b["grounded_score"] if b["grounded_score"] is not None else b["match_score"],
                "study_gap": b["study_gap"] or 0,
                "reqs_complete": b["reqs_complete"] or 0,
                "reqs_partial": b["reqs_partial"] or 0,
                "keywords_matched": b["keywords_matched"] or 0,
                "examples_matched": b["examples_matched"] or 0,
                "bridged_claims": b.get("bridged_claims") or [],
                "is_recommended": b.get("is_recommended", False),
            }
            for b in scored
        ]
        data = {
            "empty": False,
            "title": "Draft comparison" if run.get("draft") else "CV comparison",
            "target": target,
            "source": source,
            "target_pct": target_pct,
            "baseline": run.get("baseline", 0),
            "profile_reqs_full": run.get("profile_reqs_full", 0),
            "profile_reqs_partial": run.get("profile_reqs_partial", 0),
            "reqs_total": run.get("reqs_total", 0),
            "keywords_total": run.get("keywords_total", 0),
            "leaders": run.get("recommended_templates") or [rows[0]["template"]],
            "rows": rows,
            "missed": run.get("available_evidence") or {},
            "gaps": run.get("profile_gaps") or [],
            "bridged": run.get("bridged_claims") or [],
        }
        body = render_evaluation(data, color=color)
    else:
        body = run.get("report_text") or styled(f"CV comparison · {target} ({source})", "1;36", color=color)

    lines = [header, body]
    if builds:
        matched_id = run.get("matched_build_id")
        lines += ["", styled("  PDFs", "1;36", color=color)]
        for b in builds:
            pdf = Path(b["pdf_path"]) if b.get("pdf_path") else None
            marker = " ← matched file" if matched_id and b["id"] == matched_id else ""
            star = " ★" if b.get("is_recommended") else ""
            missing = " (moved/deleted)" if pdf and not pdf.is_file() else ""
            lines.append(f"    {b['template']:<12} {b.get('pdf_path') or b.get('published_as')}{star}{marker}{missing}")
    return "\n".join(lines)


def runs_summary_table(runs: list[dict], *, color: bool = False) -> str:
    """Compact overview of saved CV runs for `cvelio report`."""
    if not runs:
        return "No saved CV runs yet. Build a resume with `make cv` first."
    lines = [
        styled("Saved CV runs (newest first)", "1;36", color=color),
        "",
        styled(
            f"  {'ID':>3}  {'Date':<10}  {'Folder':<12}  {'Role':<26}  {'FILL':>4}  {'Base':>4}  "
            f"{'Match':>5}  {'Grnd':>4}  {'Gap':>4}  {'Winner (template · model)'}",
            "1;36", color=color,
        ),
    ]
    for run in runs:
        builds = run.get("builds") or []
        winner = next((b for b in builds if b.get("is_recommended")), builds[0] if builds else None)
        date_str = (run.get("created_at") or "")[:10]
        folder = (run.get("company_dir") or run.get("company") or "-")[:12]
        role = (run.get("role") or "-")[:26]
        fill_str = f"{round(float(run.get('fill', 0)) * 100)}%"
        base_str = str(run.get("baseline", 0))
        if winner and winner.get("match_score") is not None:
            match_str = str(winner["match_score"])
            grnd_str = str(winner["grounded_score"]) if winner.get("grounded_score") is not None else "—"
            gap_val = winner.get("study_gap")
            gap_str = f"+{gap_val}" if gap_val else "0"
            win_str = f"{winner['template']} · {_model_label(winner.get('provider', ''), winner.get('requested_model', ''))}"
            good = winner["match_score"] >= max(75, round(float(run.get("fill", 0)) * 100))
        else:
            match_str = grnd_str = gap_str = "—"
            win_str = winner["template"] if winner else "—"
            good = False
        row = (
            f"  {run['id']:>3}  {date_str:<10}  {folder:<12}  {role:<26}  {fill_str:>4}  {base_str:>4}  "
            f"{match_str:>5}  {grnd_str:>4}  {gap_str:>4}  {win_str}"
        )
        lines.append(styled(row, "1;32", color=color and good))
    lines += [
        "",
        styled("  Inspect any run in full: make report ID=<id> | make report COMPANY=<folder> | make report ROLE=\"...\" | make report FILE=<pdf>", "2", color=color),
    ]
    return "\n".join(lines)


def check(result: dict, profile_text: str) -> dict:
    """Compare the resume with the posting's keywords and with the profile.

    covered     posting keywords that appear in the resume
    missing     posting keywords that do not
    unverified  skills or keywords in the resume that never appear literally in the profile;
                usually a harmless rewording, occasionally an invented claim worth a look
    """
    text = resume_text(result["resume"])
    keywords = list(dict.fromkeys(result["analysis"]["keywords"]))
    covered = [k for k in keywords if contains(text, k)]
    added = result.get("added", [])
    covered_added = [k for k in covered if any(
        contains(claim["claim"], k) or contains(k, claim["claim"]) for claim in added
    )]
    skills = [i for s in result["resume"]["sections"] for skill in s["skills"] for i in skill["items"]]
    unverified = [t for t in dict.fromkeys(covered + skills) if not contains(profile_text, t)]
    statuses = [c["status"] for c in result["coverage"]]
    return {
        "covered": covered,
        "covered_added": covered_added,
        "missing": [k for k in keywords if k not in covered],
        "unverified": unverified,
        "keyword_coverage": len(covered) / len(keywords) if keywords else 0.0,
        "strong": statuses.count("strong"), "partial": statuses.count("partial"), "gap": statuses.count("gap"),
        "words": len(text.split()),
        "added": added,
    }


def markdown(result: dict, checks: dict, meta: dict) -> str:
    a = result["analysis"]
    lines = [
        f"# Fit report: {a['role'] or 'role'}" + (f" at {a['company']}" if a["company"] else ""),
        "",
        f"- Template: {meta['template']} · Gap filling: {meta.get('policy', 'strict')} · Model: {meta['provider']}/{meta['model']} · Pages: {meta['pages']} · Words: {checks['words']}",
        f"- Must-haves: {checks['strong']} strong, {checks['partial']} partial, {checks['gap']} gap",
        f"- Posting keywords in the resume: {len(checks['covered'])}/{len(checks['covered']) + len(checks['missing'])} ({checks['keyword_coverage']:.0%})",
        f"- Posting keywords that match declared additions: {len(checks['covered_added'])}",
        "",
        "## Must-have requirements",
        "",
        "| Requirement | Status | Evidence in your profile |",
        "| --- | --- | --- |",
    ]
    lines += [f"| {c['requirement']} | {c['status']} | {c['evidence'] or '-'} |".replace("\n", " ") for c in result["coverage"]]
    lines += ["", "## Keywords", "", "- In the resume: " + (", ".join(checks["covered"]) or "none"),
              "- Not in the resume: " + (", ".join(checks["missing"]) or "none")]
    if checks["unverified"]:
        lines += ["", "## Check these by hand", "",
                  "These terms are in the resume but not word for word in your profile. Most are "
                  "rewordings; make sure none is a claim you cannot back up.", "",
                  "- " + ", ".join(checks["unverified"])]
    if checks["added"]:
        if result.get("policy") == "strict":
            lines += ["", "## Excluded claims", "", "The model proposed these claims and the CV omits them.", ""]
        else:
            lines += ["", "## Added beyond your profile", "",
                      "Your profile does not state these. They were added under the gap-filling level "
                      "you chose. Remove any you could not discuss in an interview, or build with FILL=0.", ""]
        lines += [f"- **{a['claim']}**: {a['basis'] or 'no basis given'}" for a in checks["added"]]
    gaps = [c["requirement"] for c in result["coverage"] if c["status"] == "gap"]
    if gaps:
        lines += ["", "## Gaps", "",
                  "The posting asks for these and your profile shows no evidence. They were left "
                  "out on purpose. If you do have the experience, add it to your profile and rebuild.", ""]
        lines += [f"- {g}" for g in gaps]
    return "\n".join(lines) + "\n"
