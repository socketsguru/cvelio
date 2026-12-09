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


def comparison(resumes: list[ComparisonResume], posting: str, profile: str, target: str, *,
               fill: float | None = None, synthetic: bool = False, draft: bool = False, color: bool = False) -> str:
    """Compare completed PDFs against shared text signals and the FILL target, with no extra model call."""
    if not resumes:
        return ""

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
    lines = [styled(f"{title} · {target} ({source})", "1;36", color=color)]

    if not (total or required):
        return "\n".join([*lines, "No comparable keywords or requirements were found in the source."])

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
    profile_detail = f" · {profile_full}/{required} requirements, {profile_partial} partial" if required else ""
    if target_pct is not None:
        header_line = f"  Profile baseline {round(ceiling)}/100{profile_detail} · Target FILL {target_pct}%"
        table_header = f"  {'Template':<14}{'Match':>7}{'vs FILL':>10}{'Grounded':>10}{'Study gap':>11}{'Reqs':>11}{'Keywords':>10}{'Examples':>10}"
    else:
        header_line = f"  Profile evidence ceiling {round(ceiling)}/100{profile_detail}"
        table_header = f"  {'Template':<14}{'Match':>7}{'Evidence used':>15}{'Reqs':>11}{'Backed':>9}{'Examples':>10}"
    lines += [header_line, "", styled(table_header, "1;36", color=color)]

    scores = []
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
        scores.append((score, grounded_score, resume.template, points, grounded_points,
                       len(matched_terms), len(example_terms), additions, ungrounded_terms))

    scores.sort(key=lambda item: (round(item[0]), round(item[1])), reverse=True)
    best = round(scores[0][0])
    best_grounded = round(scores[0][1])
    leaders = [name for score, _, name, *_ in scores if round(score) == best]
    for score, grounded_score, name, points, _, term_count, example_count, _, _ in scores:
        complete = sum(value == 2 for value in points.values())
        partial = sum(value == 1 for value in points.values())
        requirements = f"{complete}/{required}" if required else "—"
        if partial:
            requirements += f" +{partial}"
        term_label = f"{term_count}/{total}" if total else "—"
        example_label = f"{example_count}/{total}" if total else "—"
        match = f"{round(score)}/100"
        if target_pct is not None:
            delta = round(score) - target_pct
            vs_fill = f"{delta:+d}%" if delta else "hit"
            grounded = f"{round(grounded_score)}/100"
            study_gap = round(score) - round(grounded_score)
            gap_label = f"+{study_gap} pts" if study_gap > 0 else "0"
            row = f"  {name:<14}{match:>7}{vs_fill:>10}{grounded:>10}{gap_label:>11}{requirements:>11}{term_label:>10}{example_label:>10}"
        else:
            used = f"{score / ceiling:.0%}" if ceiling else "—"
            row = f"  {name:<14}{match:>7}{used:>15}{requirements:>11}{term_label:>9}{example_label:>10}"
        lines.append(styled(row, "1;32", color=color and name in leaders))

    if len(scores) > 1:
        label = "Recommended draft" if draft else "Recommended"
        headline = "Tie on the measured criteria." if len(leaders) == len(scores) else f"{label} · {', '.join(leaders)}"
        if target_pct is not None:
            status = f"meets FILL {target_pct}% target" if best >= target_pct else f"below FILL {target_pct}% target ({best}/100)"
            headline += f" ({status})"
        lines += ["", "  " + styled(headline, "1;32", color=color)]
    elif target_pct is not None:
        status = f"Meets FILL {target_pct}% target ({best}/100)" if best >= target_pct else f"Below FILL {target_pct}% target ({best}/100)"
        lines += ["", "  " + styled(status, "1;32" if best >= target_pct else "33", color=color)]

    # Actionable interpretation guide for every build
    ceiling_int = round(ceiling)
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

    missed = {}
    for _, _, name, _, grounded_points, _, _, _, _ in scores:
        for label, value in grounded_points.items():
            if value < profile_points[label]:
                missed.setdefault(label, []).append(name)
    if missed:
        lines += ["", "  Available evidence to surface in the CV"]
        lines.extend(f"    • {label} ({', '.join(names)})" for label, names in missed.items())

    gaps = [label for label, value in profile_points.items() if value < 2]
    if gaps:
        lines += ["", "  Profile needs more evidence for"]
        lines.extend(f"    • {label}" for label in gaps)

    if target_pct is not None:
        declared = [claim for _, _, name, *_, adds, _ in scores if name in leaders for claim in adds]
        extra_terms = [
            term for _, _, name, *_, _, ungrounded in scores if name in leaders for term in ungrounded
            if not any(contains(claim, term) or contains(term, claim) for claim in declared)
        ]
        bridged = list(dict.fromkeys([*declared, *extra_terms]))
        if bridged:
            lines += ["", "  Bridged claims to prep for interviews (recommended)"]
            lines.extend(f"    • {claim}" for claim in bridged)
        lines += ["", styled(
            f"  Match scores the compiled PDF (70% Reqs, 20% Keywords, 10% Examples). vs FILL compares Match with FILL={target_pct}%.\n"
            "  Grounded shows literal profile backing; Study gap = Match − Grounded.", "2", color=color)]
    else:
        lines += ["", styled("  Match uses literal evidence. In Reqs, +N partials earn half credit each.\n"
                              "  Evidence used compares Match with your profile's ceiling.", "2", color=color)]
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
