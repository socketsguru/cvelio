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
               synthetic: bool = False, draft: bool = False) -> str:
    """Compare completed PDFs against shared text signals, with no additional model call."""
    if not resumes:
        return ""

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
    lines = [f"{title} · {target} ({source})"]

    def ratio(numerator, denominator):
        return f"{numerator}/{denominator} ({numerator / denominator:.0%})" if denominator else "n/a"

    if not (total or required):
        return "\n".join([*lines, "No comparable keywords or requirements were found in the source."])

    profile_points = _requirement_points(rules, lambda term: contains(profile, term))
    profile_full = sum(points == 2 for points in profile_points.values())
    profile_partial = sum(points == 1 for points in profile_points.values())
    if required:
        lines.append(f"Profile evidence · {profile_full}/{required} tracked requirements complete, "
                     f"{profile_partial} partial")
    lines += [
        f"{'Template':<14}{'ATS terms':<15}{'Backed terms':<15}{'In examples':<13}{'Requirements':<18}Match",
    ]
    scores = []
    for resume in resumes:
        additions = [entry["claim"] for entry in resume.result.get("added", [])]

        def backed(term):
            return (contains(resume.text, term) and contains(profile, term)
                    and not any(contains(claim, term) or contains(term, claim) for claim in additions))

        covered_terms = [term for term in keywords.values() if contains(resume.text, term)]
        backed_terms = [term for term in covered_terms if backed(term)]
        sections = resume.result.get("resume", {}).get("sections", [])
        examples = [paragraph for section in sections for paragraph in section["paragraphs"]]
        examples += [bullet for section in sections for entry in section["entries"] for bullet in entry["bullets"]]
        example_terms = [term for term in backed_terms if any(contains(line, term) for line in examples)]
        points = _requirement_points(rules, backed)
        full = [label for label, value in points.items() if value == 2]
        partial = sum(value == 1 for value in points.values())
        uncovered = [label for label, value in points.items() if value < 2]
        fit = Fraction(sum(points.values()), 2 * required) if required else 0
        term_fit = Fraction(len(backed_terms), total) if total else 0
        example_fit = Fraction(len(example_terms), total) if total else 0
        available_weight = (70 if required else 0) + (30 if total else 0)
        score = round(100 * (70 * fit + 20 * term_fit + 10 * example_fit) / available_weight)
        requirements = f"{len(full)}/{required} + {partial} partial" if required else "n/a"
        scores.append((score, resume, full, uncovered, backed_terms, len(covered_terms), requirements, example_terms))

    scores.sort(key=lambda item: item[0], reverse=True)
    for score, resume, _, _, backed_terms, covered, requirements, examples in scores:
        lines.append(f"{resume.template:<14}{ratio(covered, total):<15}"
                     f"{ratio(len(backed_terms), total):<15}{ratio(len(examples), total):<13}"
                     f"{requirements:<18}{score}/100")

    if len(scores) > 1:
        high, low = scores[0][0], scores[-1][0]
        if high == low:
            lines.append("Tie on the measured criteria.")
        else:
            for label, boundary in (("Recommended draft" if draft else "Recommended", high),
                                    ("Lowest match", low)):
                group = [item for item in scores if item[0] == boundary]
                for score, resume, full, uncovered, _, _, _, examples in group:
                    terms = ", ".join(examples[:3])
                    reason = ", ".join((full if boundary == high else uncovered)[:2])
                    details = []
                    if reason:
                        details.append(("Shows " if boundary == high else "Incomplete: ") + reason)
                    if total:
                        details.append(f"{len(examples)}/{total} backed terms in examples" + (f" ({terms})" if terms else ""))
                    summary = " · ".join(details)
                    lines.append(f"{label}{' (tie)' if len(group) > 1 else ''} · {resume.template} · {score}/100"
                                 + (f" · {summary}" if summary else ""))
                    lines.append(f"  {resume.path}")

    lines.append("Match uses literal terms in the PDF and profile. Requirements get half credit for partial matches.")
    if required and total:
        lines.append("Weights: 70% tracked requirements, 20% backed terms, 10% terms in summary or bullets.")
    lines.append("Scores measure text alignment. ATS-pass and interview probabilities are unavailable.")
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
        if result.get("policy") in ("strict", "adjacent"):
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
