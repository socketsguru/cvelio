"""Persistent job posting analyses and local PDF build records."""
import datetime
import fcntl
import json
import re
from collections import Counter
from pathlib import Path

from . import config

GENERIC_ROLE_TOKENS = frozenset({
    "engineer", "developer", "programmer", "specialist", "architect", "consultant",
    "senior", "sr", "junior", "jr", "mid", "staff", "principal", "lead", "head",
    "software", "the", "and", "of", "for", "in", "a", "an",
})


def path() -> Path:
    return config.home() / "history.jsonl"


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9+#]+", text.lower()))


def record(analysis: dict, company: str = "", market: str = "", source: str = "posting") -> Path:
    """Append one real posting analysis to history.jsonl (kept outside output/)."""
    entry = {
        "date": str(datetime.date.today()),
        "company": (company or analysis.get("company") or "").strip(),
        "role": str(analysis.get("role") or "").strip(),
        "seniority": str(analysis.get("seniority") or "").strip(),
        "market": market.strip(),
        "source": source,
        "must_have": list(analysis.get("must_have") or []),
        "nice_to_have": list(analysis.get("nice_to_have") or []),
        "keywords": list(analysis.get("keywords") or []),
    }
    target = path()
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return target


def load() -> list[dict]:
    """Load saved posting analyses; skip blank or malformed lines."""
    target = path()
    if not target.is_file():
        return []
    entries = []
    for line in target.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict) and item.get("role"):
            entries.append(item)
    return entries


def record_build(output: Path, entry: dict) -> Path:
    """Keep model provenance outside the shareable PDF, keyed by its content hash."""
    target = output / ".cvelio-builds.jsonl"
    line = json.dumps({"generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                       **entry}, ensure_ascii=False)
    with target.open("a", encoding="utf-8") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        fh.write(line + "\n")
    return target


def _score(query_tokens: set[str], domain_tokens: set[str], entry_role: str) -> float:
    entry_tokens = _tokens(entry_role)
    if domain_tokens:
        shared_domain = domain_tokens & entry_tokens
        if not shared_domain:
            return 0.0
        shared_generic = (query_tokens - domain_tokens) & entry_tokens
        return len(shared_domain) + 0.25 * len(shared_generic)
    shared = query_tokens & entry_tokens
    return float(len(shared)) if shared else 0.0


def match(role: str, entries: list[dict] | None = None, limit: int = 8) -> dict:
    """Aggregate recurring keywords and must-haves from past postings similar to `role`."""
    entries = load() if entries is None else entries
    query_tokens = _tokens(role)
    domain_tokens = query_tokens - GENERIC_ROLE_TOKENS
    scored = []
    for idx, entry in enumerate(entries):
        score = _score(query_tokens, domain_tokens, str(entry.get("role") or ""))
        if score > 0:
            scored.append((score, idx, entry))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    selected = [item[2] for item in scored[:limit]]

    kw_counts: Counter[str] = Counter()
    kw_display: dict[str, str] = {}
    req_counts: Counter[str] = Counter()
    req_display: dict[str, str] = {}

    for entry in selected:
        for kw in dict.fromkeys(entry.get("keywords") or []):
            clean = " ".join(str(kw).split())
            if not clean:
                continue
            low = clean.lower()
            kw_display.setdefault(low, clean)
            kw_counts[low] += 1
        for req in dict.fromkeys((entry.get("must_have") or []) + (entry.get("nice_to_have") or [])):
            clean = " ".join(str(req).split())
            if not clean:
                continue
            low = clean.lower()
            req_display.setdefault(low, clean)
            req_counts[low] += 1

    return {
        "matched_count": len(selected),
        "matched_roles": [
            f"{e.get('role', '')}" + (f" ({e['company']})" if e.get("company") else "")
            for e in selected
        ],
        "top_keywords": [(kw_display[k], count) for k, count in kw_counts.most_common(20)],
        "top_requirements": [(req_display[k], count) for k, count in req_counts.most_common(12)],
    }
