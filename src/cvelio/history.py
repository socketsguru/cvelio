"""Persistent SQLite store for job postings, CV comparison runs, and PDF build records."""
import contextlib
import datetime
import hashlib
import json
import re
import sqlite3
import time
from collections import Counter
from pathlib import Path

from . import config

GENERIC_ROLE_TOKENS = frozenset({
    "engineer", "developer", "programmer", "specialist", "architect", "consultant",
    "senior", "sr", "junior", "jr", "mid", "staff", "principal", "lead", "head",
    "software", "the", "and", "of", "for", "in", "a", "an",
})

SCHEMA = """\
CREATE TABLE IF NOT EXISTS postings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    company TEXT NOT NULL DEFAULT '',
    role TEXT NOT NULL,
    seniority TEXT NOT NULL DEFAULT '',
    market TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'posting',
    must_have TEXT NOT NULL DEFAULT '[]',
    nice_to_have TEXT NOT NULL DEFAULT '[]',
    keywords TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    company TEXT NOT NULL DEFAULT '',
    company_dir TEXT NOT NULL DEFAULT '',
    role TEXT NOT NULL DEFAULT '',
    market TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'posting',
    language TEXT NOT NULL DEFAULT 'English',
    fill REAL NOT NULL DEFAULT 0.8,
    policy TEXT NOT NULL DEFAULT 'bridge',
    draft INTEGER NOT NULL DEFAULT 0,
    baseline INTEGER NOT NULL DEFAULT 0,
    profile_reqs_full INTEGER NOT NULL DEFAULT 0,
    profile_reqs_partial INTEGER NOT NULL DEFAULT 0,
    reqs_total INTEGER NOT NULL DEFAULT 0,
    keywords_total INTEGER NOT NULL DEFAULT 0,
    recommended_templates TEXT NOT NULL DEFAULT '[]',
    available_evidence TEXT NOT NULL DEFAULT '{}',
    profile_gaps TEXT NOT NULL DEFAULT '[]',
    bridged_claims TEXT NOT NULL DEFAULT '[]',
    report_text TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS builds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER REFERENCES runs(id) ON DELETE CASCADE,
    generated_at TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    pdf_path TEXT NOT NULL DEFAULT '',
    published_as TEXT NOT NULL DEFAULT '',
    template TEXT NOT NULL,
    provider TEXT NOT NULL DEFAULT '',
    requested_model TEXT NOT NULL DEFAULT '',
    pages INTEGER NOT NULL DEFAULT 0,
    source TEXT NOT NULL DEFAULT 'posting',
    language TEXT NOT NULL DEFAULT 'English',
    fill REAL NOT NULL DEFAULT 0.8,
    brief_provider TEXT,
    brief_requested_model TEXT,
    match_score INTEGER,
    grounded_score INTEGER,
    study_gap INTEGER,
    reqs_complete INTEGER,
    reqs_partial INTEGER,
    keywords_matched INTEGER,
    examples_matched INTEGER,
    bridged_claims TEXT NOT NULL DEFAULT '[]',
    is_recommended INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_builds_sha256 ON builds(sha256);
CREATE INDEX IF NOT EXISTS idx_builds_run_id ON builds(run_id);
CREATE INDEX IF NOT EXISTS idx_runs_company_role ON runs(company_dir, role);
"""


def path() -> Path:
    return config.home() / "cvelio.db"


@contextlib.contextmanager
def connect(db_path: Path | None = None):
    target = db_path or path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, timeout=15.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout=15000")
        conn.execute("PRAGMA foreign_keys=ON")
        for attempt in range(5):
            try:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("BEGIN IMMEDIATE")
                for stmt in SCHEMA.strip().split(";"):
                    if stmt.strip():
                        conn.execute(stmt)
                conn.execute("COMMIT")
                break
            except sqlite3.OperationalError:
                with contextlib.suppress(sqlite3.Error):
                    conn.execute("ROLLBACK")
                if attempt == 4:
                    raise
                time.sleep(0.05 * (attempt + 1))
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except Exception:
        with contextlib.suppress(sqlite3.Error):
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9+#]+", text.lower()))


def _loads(raw: str | None, fallback):
    if not raw:
        return fallback
    try:
        data = json.loads(raw)
        return data if isinstance(data, type(fallback)) else fallback
    except json.JSONDecodeError:
        return fallback


def record(analysis: dict, company: str = "", market: str = "", source: str = "posting") -> Path:
    """Save one real job posting analysis in SQLite."""
    target = path()
    with connect(target) as conn:
        conn.execute(
            """INSERT INTO postings
               (date, company, role, seniority, market, source, must_have, nice_to_have, keywords)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(datetime.date.today()),
                (company or analysis.get("company") or "").strip(),
                str(analysis.get("role") or "").strip(),
                str(analysis.get("seniority") or "").strip(),
                market.strip(),
                source,
                json.dumps(list(analysis.get("must_have") or []), ensure_ascii=False),
                json.dumps(list(analysis.get("nice_to_have") or []), ensure_ascii=False),
                json.dumps(list(analysis.get("keywords") or []), ensure_ascii=False),
            ),
        )
    return target


def load() -> list[dict]:
    """Load saved posting analyses in chronological order."""
    target = path()
    if not target.is_file():
        return []
    with connect(target) as conn:
        rows = conn.execute("SELECT * FROM postings WHERE role != '' ORDER BY id ASC").fetchall()
    return [
        {
            "date": row["date"],
            "company": row["company"],
            "role": row["role"],
            "seniority": row["seniority"],
            "market": row["market"],
            "source": row["source"],
            "must_have": _loads(row["must_have"], []),
            "nice_to_have": _loads(row["nice_to_have"], []),
            "keywords": _loads(row["keywords"], []),
        }
        for row in rows
    ]


def record_run(run: dict, builds: list[dict]) -> int:
    """Store one CV comparison run and all of its built PDFs atomically in SQLite."""
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    with connect() as conn:
        cur = conn.execute(
            """INSERT INTO runs
               (created_at, company, company_dir, role, market, source, language, fill, policy, draft,
                baseline, profile_reqs_full, profile_reqs_partial, reqs_total, keywords_total,
                recommended_templates, available_evidence, profile_gaps, bridged_claims, report_text)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                run.get("created_at") or now,
                run.get("company", ""),
                run.get("company_dir", ""),
                run.get("role", ""),
                run.get("market", ""),
                run.get("source", "posting"),
                run.get("language", "English"),
                float(run.get("fill", 0.8)),
                run.get("policy", "bridge"),
                int(bool(run.get("draft", False))),
                int(run.get("baseline", 0)),
                int(run.get("profile_reqs_full", 0)),
                int(run.get("profile_reqs_partial", 0)),
                int(run.get("reqs_total", 0)),
                int(run.get("keywords_total", 0)),
                json.dumps(list(run.get("recommended_templates") or []), ensure_ascii=False),
                json.dumps(dict(run.get("available_evidence") or {}), ensure_ascii=False),
                json.dumps(list(run.get("profile_gaps") or []), ensure_ascii=False),
                json.dumps(list(run.get("bridged_claims") or []), ensure_ascii=False),
                run.get("report_text", ""),
            ),
        )
        run_id = int(cur.lastrowid)
        for item in builds:
            conn.execute(
                """INSERT INTO builds
                   (run_id, generated_at, sha256, pdf_path, published_as, template, provider,
                    requested_model, pages, source, language, fill, brief_provider, brief_requested_model,
                    match_score, grounded_score, study_gap, reqs_complete, reqs_partial,
                    keywords_matched, examples_matched, bridged_claims, is_recommended)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    run_id,
                    item.get("generated_at") or now,
                    item.get("sha256", ""),
                    str(item.get("pdf_path", "")),
                    item.get("published_as", ""),
                    item.get("template", ""),
                    item.get("provider", ""),
                    item.get("requested_model", ""),
                    int(item.get("pages", 0)),
                    item.get("source", run.get("source", "posting")),
                    item.get("language", run.get("language", "English")),
                    float(item.get("fill", run.get("fill", 0.8))),
                    item.get("brief_provider"),
                    item.get("brief_requested_model"),
                    item.get("match_score"),
                    item.get("grounded_score"),
                    item.get("study_gap"),
                    item.get("reqs_complete"),
                    item.get("reqs_partial"),
                    item.get("keywords_matched"),
                    item.get("examples_matched"),
                    json.dumps(list(item.get("bridged_claims") or []), ensure_ascii=False),
                    int(bool(item.get("is_recommended", False))),
                ),
            )
    return run_id


def _hydrate_run(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    build_rows = conn.execute(
        """SELECT * FROM builds WHERE run_id = ?
           ORDER BY COALESCE(match_score, -1) DESC, COALESCE(grounded_score, -1) DESC, id ASC""",
        (row["id"],),
    ).fetchall()
    builds = [
        {
            "id": b["id"],
            "run_id": b["run_id"],
            "generated_at": b["generated_at"],
            "sha256": b["sha256"],
            "pdf_path": b["pdf_path"],
            "published_as": b["published_as"],
            "template": b["template"],
            "provider": b["provider"],
            "requested_model": b["requested_model"],
            "pages": b["pages"],
            "source": b["source"],
            "language": b["language"],
            "fill": b["fill"],
            "brief_provider": b["brief_provider"],
            "brief_requested_model": b["brief_requested_model"],
            "match_score": b["match_score"],
            "grounded_score": b["grounded_score"],
            "study_gap": b["study_gap"],
            "reqs_complete": b["reqs_complete"],
            "reqs_partial": b["reqs_partial"],
            "keywords_matched": b["keywords_matched"],
            "examples_matched": b["examples_matched"],
            "bridged_claims": _loads(b["bridged_claims"], []),
            "is_recommended": bool(b["is_recommended"]),
        }
        for b in build_rows
    ]
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "company": row["company"],
        "company_dir": row["company_dir"],
        "role": row["role"],
        "market": row["market"],
        "source": row["source"],
        "language": row["language"],
        "fill": row["fill"],
        "policy": row["policy"],
        "draft": bool(row["draft"]),
        "baseline": row["baseline"],
        "profile_reqs_full": row["profile_reqs_full"],
        "profile_reqs_partial": row["profile_reqs_partial"],
        "reqs_total": row["reqs_total"],
        "keywords_total": row["keywords_total"],
        "recommended_templates": _loads(row["recommended_templates"], []),
        "available_evidence": _loads(row["available_evidence"], {}),
        "profile_gaps": _loads(row["profile_gaps"], []),
        "bridged_claims": _loads(row["bridged_claims"], []),
        "report_text": row["report_text"],
        "builds": builds,
    }


def list_runs(*, run_id: int | None = None, company: str = "", role: str = "", limit: int = 15) -> list[dict]:
    """Query saved CV runs with optional filters, newest first."""
    target = path()
    if not target.is_file():
        return []
    clauses, params = [], []
    if run_id is not None:
        clauses.append("id = ?")
        params.append(run_id)
    if company:
        like = f"%{company.strip().lower()}%"
        clauses.append("(LOWER(company) LIKE ? OR LOWER(company_dir) LIKE ?)")
        params.extend([like, like])
    if role:
        clauses.append("LOWER(role) LIKE ?")
        params.append(f"%{role.strip().lower()}%")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"SELECT * FROM runs {where} ORDER BY id DESC LIMIT ?"
    params.append(max(1, limit))
    with connect(target) as conn:
        rows = conn.execute(sql, params).fetchall()
        return [_hydrate_run(conn, row) for row in rows]


def find_by_file(pdf_file: Path) -> dict | None:
    """Locate the saved run & build matching a PDF file by SHA-256 (works even if renamed) or path."""
    target = path()
    if not target.is_file():
        return None
    resolved = pdf_file.expanduser().resolve()
    digest = hashlib.sha256(resolved.read_bytes()).hexdigest() if resolved.is_file() else ""
    with connect(target) as conn:
        row = None
        if digest:
            row = conn.execute("SELECT * FROM builds WHERE sha256 = ? ORDER BY id DESC LIMIT 1", (digest,)).fetchone()
        if row is None:
            row = conn.execute(
                "SELECT * FROM builds WHERE pdf_path = ? OR published_as = ? ORDER BY id DESC LIMIT 1",
                (str(resolved), str(pdf_file)),
            ).fetchone()
        if row is None or row["run_id"] is None:
            return None
        run_row = conn.execute("SELECT * FROM runs WHERE id = ?", (row["run_id"],)).fetchone()
        if run_row is None:
            return None
        run = _hydrate_run(conn, run_row)
        run["matched_build_id"] = row["id"]
        return run


def counts() -> dict[str, int]:
    """Return row counts for postings, runs, and builds (0s if database does not exist yet)."""
    target = path()
    if not target.is_file():
        return {"postings": 0, "runs": 0, "builds": 0}
    with connect(target) as conn:
        return {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("postings", "runs", "builds")
        }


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
        "top_requirements": [(req_display[req], count) for req, count in req_counts.most_common(12)],
    }
