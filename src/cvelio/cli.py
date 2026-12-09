"""Cvelio command line. The Makefile wraps these commands; `make help` lists them."""
import argparse
import datetime
import hashlib
import os
import random
import re
import shutil
import sqlite3
import sys
import tempfile
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import __version__, config, enrich, history, profile, render, report
from .llm import PROVIDERS, LLMError, available, pick_model, pick_provider
from .tailor import DEFAULT_FILL, gap_policy, shorten, synthesize_job, tailor
from .templates import DEFAULT_TEMPLATE, TEMPLATES


def say(message: str = "") -> None:
    print(message, file=sys.stderr, flush=True)


def load_dotenv(path: Path = Path(".env")) -> None:
    """Read KEY=VALUE lines from ./.env without overriding the real environment."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.strip().removeprefix("export ").partition("=")
        if sep and key and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def slug(text: str, fallback: str = "resume") -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")[:60].strip("-") or fallback


def role_without_market(role: str, market: str) -> str:
    if not market:
        return role
    suffix = r"\s+".join(re.escape(part) for part in market.split())
    return re.sub(rf"\s*(?:\(\s*{suffix}\s*\)|(?:[,|–—-]\s*|\s+){suffix})$",
                  "", role, flags=re.IGNORECASE).strip() or role


def profile_path(args) -> Path:
    return Path(args.profile).expanduser() if args.profile else profile.default_path()


def ask(question: str, default: str, choices: tuple[str, ...] = ()) -> str:
    """Ask on the terminal; Enter keeps the default. Unattended runs keep the default too."""
    if not sys.stdin.isatty():
        return default
    hint = f" ({'/'.join(c or 'skip' for c in choices)})" if choices else ""
    while True:
        answer = input(f"{question}{hint} [{default or 'skip'}]: ").strip()
        if not answer:
            return default
        if answer == "skip" and (not choices or "" in choices):
            return ""
        if not choices or answer in choices:
            return answer
        say(f"  Please answer one of: {', '.join(c or 'skip' for c in choices)}")


def ask_tty(question: str, default: str = "") -> str:
    """Prompt on the controlling terminal even when stdin is piped (e.g. `pbpaste | make cv`)."""
    if sys.stdin.isatty():
        answer = input(f"{question}: ").strip()
        return answer or default
    try:
        with open("/dev/tty", "r", encoding="utf-8") as tty:
            sys.stderr.write(f"{question}: ")
            sys.stderr.flush()
            return tty.readline().strip() or default
    except OSError:
        return default


def read_pasted_block(prompt: str) -> str:
    """Read multi-line text from stdin until a standalone `EOF` line (or pipe EOF)."""
    if sys.stdin.isatty():
        say(prompt)
        lines = []
        for line in sys.stdin:
            if line.strip() == "EOF":
                break
            lines.append(line)
        return "".join(lines).strip()
    return sys.stdin.read().strip()


def _run_enrich(path: Path, provider, model: str, only: str | None = None, linkedin_url: str = "") -> None:
    data, combined = profile.load(path)
    privacy = profile.Redaction(data, combined)
    contact = data.get("contact") if isinstance(data.get("contact"), dict) else {}
    url = linkedin_url or next((str(l) for l in contact.get("links") or [] if "linkedin.com/in/" in str(l)), "")
    sources = {"github": enrich.github}
    if url:
        sources["linkedin"] = lambda: enrich.linkedin(url if url.startswith("http") else "https://" + url)
    if only:
        sources = {k: v for k, v in sources.items() if k == only}
        if not sources:
            raise LLMError("No LinkedIn address. Pass LINKEDIN=https://www.linkedin.com/in/you or add it to your profile's links.")
    done = 0
    for name, fetch in sources.items():
        say(f"Reading {name}...")
        try:
            material = fetch()
            target, found = enrich.digest(name, material, privacy, path, provider, model)
        except LLMError as error:
            say(f"  skipped: {error}")
            continue
        done += 1
        say(f"  {', '.join(f'{len(v)} {k}' for k, v in found.items()) or 'nothing new'} -> {target}")
    if not done:
        raise SystemExit("Nothing was gathered.")
    say("\nReview those files (`make show`): every build reads them alongside your profile.")


def cmd_init(args) -> None:
    settings = dict(config.load())
    if sys.stdin.isatty():
        say("A few questions. Press Enter to keep the value in brackets.\n")
    settings["voice"] = ask(
        "Voice of the summary: 'implied' has no pronouns (\"Engineer with 12 years...\"), 'first' says \"I\"",
        settings.get("voice") or "implied", config.VOICES)
    gender = ask("Your grammatical gender, used only where a language needs it (Spanish: Ingeniero/Ingeniera)",
                 settings.get("gender") or "", config.GENDERS)
    settings.pop("gender", None)
    if gender:
        settings["gender"] = gender
    ssm = dict(settings.get("aws_ssm") or {})
    prefix = ask("AWS Parameter Store path holding your API keys (skip if you use env vars or .env)", ssm.get("prefix") or "")
    settings.pop("aws_ssm", None)
    if prefix:
        ssm["prefix"] = prefix
        region = ask("AWS region of that path", ssm.get("region") or os.getenv("AWS_REGION") or "")
        if region:
            ssm["region"] = region
        settings["aws_ssm"] = ssm
    settings.setdefault("watermark_fill", config.DEFAULT_WATERMARK_FILL)
    config.save(settings)
    say(f"Settings written to {config.path()}")

    target = profile_path(args)
    if target.exists() and not args.force:
        say(f"Profile kept as it is: {target} (pass FORCE=1 to replace it)")
    else:
        identity = {
            "name": args.name or os.getenv("CVELIO_IMPORT_NAME", ""),
            "existing": profile.existing_identity(target),
        }
        if args.sources:
            sources = [Path(s).expanduser() for s in args.sources]
            provider = pick_provider(args.provider)
            model = pick_model(provider, args.model)
            say(f"Structuring {len(sources)} redacted document(s) with {provider.name} ({model})...")
            content = profile.import_from(sources, provider, model, **identity)
        else:
            pasted = read_pasted_block(
                "\nPaste your current resume, LinkedIn export, or career notes.\n"
                "Type EOF on a line of its own and press Enter (or just EOF to create a blank file)."
            ) if sys.stdin.isatty() else ""
            if pasted:
                provider = pick_provider(args.provider)
                model = pick_model(provider, args.model)
                say(f"Structuring your career notes with {provider.name} ({model})...")
                content = profile.import_text(pasted, provider, model, **identity)
            else:
                content = profile.skeleton()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        say(f"Profile written to {target}")

    if sys.stdin.isatty() and target.exists():
        has_gh = bool(config.github_token())
        has_apify = bool(config.secret("APIFY_TOKEN", "apify"))
        if has_gh or has_apify:
            run_now = ask("\nEnrich your profile with GitHub/LinkedIn evidence now?", "yes", ("yes", "no"))
            if run_now == "yes":
                linkedin_url = ""
                if has_apify:
                    linkedin_url = ask("LinkedIn profile URL (optional, Enter to use profile links)", "")
                provider = pick_provider(args.provider)
                model = pick_model(provider, args.model)
                try:
                    _run_enrich(target, provider, model, linkedin_url=linkedin_url)
                except (profile.ProfileError, SystemExit, LLMError) as error:
                    say(f"  enrichment skipped: {error}")
        else:
            say("\nTip: sign in with `gh auth login` (or set GITHUB_TOKEN / APIFY_TOKEN) and run `make enrich` to add project evidence.")


def cmd_enrich(args) -> None:
    path = profile_path(args)
    provider = pick_provider(args.provider)
    model = pick_model(provider, args.model)
    _run_enrich(path, provider, model, only=args.only, linkedin_url=args.linkedin or "")


def plan(args) -> list[tuple]:
    """Which (template, provider, model) combinations to build.

    Naming a template or a provider builds exactly that one. Naming neither builds every
    template, each written by a provider drawn at random from the ones that have a key.
    """
    if args.template or args.provider or args.model:
        provider = pick_provider(args.provider)
        return [(TEMPLATES[args.template or DEFAULT_TEMPLATE], provider, pick_model(provider, args.model))]
    providers = available()
    if not providers:
        pick_provider()  # raises the helpful "no key" error
    random.shuffle(providers)
    return [(t, providers[i % len(providers)], pick_model(providers[i % len(providers)]))
            for i, t in enumerate(TEMPLATES.values())]


def cmd_build(args) -> None:
    settings = config.load()
    policy = gap_policy(args.fill)
    profile_data, combined = profile.load(profile_path(args))
    privacy = profile.Redaction(profile_data, combined)
    identity, profile_text = privacy.header, privacy.career_text()
    role_input = (args.role or os.getenv("ROLE") or "").strip()
    market_input = (args.market or os.getenv("MARKET") or "").strip()
    company_input = (args.company or os.getenv("COMPANY") or "").strip()
    variants = plan(args)

    prompt = "Paste the job posting. To finish, type EOF on a line of its own and press Enter."
    job = read_pasted_block(prompt) if not role_input or not sys.stdin.isatty() else ""
    synthetic = not job and bool(role_input)
    color = sys.stderr.isatty() and not os.getenv("NO_COLOR") and os.getenv("TERM") != "dumb"

    def paint(text: str, code: str) -> str:
        return report.styled(text, code, color=color)

    if synthetic:
        prior = history.match(role_input)
        year = datetime.date.today().year
        if prior["matched_count"]:
            say(f"Building {year} role brief from {prior['matched_count']} saved posting(s)…")
        else:
            say(f"Building {year} role brief · {market_input or 'Global / Remote'} · No saved postings")
        synth_provider, synth_model = variants[0][1], variants[0][2]
        job = synthesize_job(privacy.text(role_input), privacy.text(market_input), privacy.text(args.lang),
                             synth_provider, synth_model, privacy.scrub(prior))
        if not company_input:
            company_input = ask_tty("Target company folder (Enter for 'roles')", "roles") if sys.stdin.isatty() else "roles"
    else:
        if not job:
            raise SystemExit("The job posting is empty.")
        if not company_input:
            company_input = ask_tty("Target company name (Enter to infer from posting)")

    watermark = args.fill > config.watermark_fill() and not args.force
    voice = settings.get("voice") if settings.get("voice") in config.VOICES else "implied"
    gender = settings.get("gender") if settings.get("gender") in config.GENDERS else ""
    shared_job = privacy.text(job)
    shared_language = privacy.text(args.lang)

    policy_label = {
        "strict": "Profile facts only",
        "bridge": f"Target {round(args.fill * 100)}% match",
        "free": f"Aspirational draft ({round(args.fill * 100)}%)",
    }
    source = "Role brief" if synthetic else "Job posting"
    say(paint(f"Building {len(variants)} CV{'s' if len(variants) > 1 else ''}", "1;36")
        + f" · {source} · FILL={args.fill:g} ({policy_label[policy]})")

    def write(variant):
        template, provider, model = variant
        try:
            result = tailor(profile_text, shared_job, template, provider, model, lang=shared_language,
                            pages=args.pages or template.pages, fill=args.fill, voice=voice, gender=gender)
            return privacy.scrub(result)
        except (LLMError, KeyError, IndexError, TypeError) as error:
            return error

    with ThreadPoolExecutor(max_workers=len(variants)) as pool:
        results = list(pool.map(write, variants))
    first = next((r for r in results if isinstance(r, dict)), None)
    if first is None:
        raise LLMError("; ".join(f"{v[1].name}: {r}" for v, r in zip(variants, results)))
    if not synthetic:
        history.record(first["analysis"], company=company_input or first["analysis"]["company"], market=market_input)
    company = company_input or first["analysis"]["company"]
    company_dir = slug(company, fallback="roles" if synthetic else "application")
    inferred_role = next((result["analysis"]["role"] for result in results
                          if isinstance(result, dict) and result["analysis"]["role"]), "")
    role = role_without_market(role_input or inferred_role, market_input)
    name_slug = slug(identity["name"], fallback="resume")
    role_slug = slug(args.file_role or role, fallback="")
    filename = f"{name_slug}-{role_slug}.pdf" if role_slug else f"{name_slug}.pdf"
    output = Path(args.out).expanduser() if args.out else config.default_output_dir()
    completed = []

    for (template, provider, model), result in zip(variants, results):
        if not isinstance(result, dict):
            say(f"  {paint('Failed', '1;31')} · {template.name} · {provider.name} ({result})")
            continue
        pages = args.pages or template.pages
        pdf = output / company_dir / template.name / filename
        try:
            pdf.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=pdf.parent, prefix=".cvelio-") as temporary:
                staged = Path(temporary) / filename
                built = render.build_pdf({**result["resume"], **identity}, template, staged, "letter", pages, watermark)
                if not built.fits:
                    say(f"  {paint('Trimming', '33')} · {template.name} · target {pages} page{'s' if pages > 1 else ''}")
                for keep in (0.92, 0.8):  # models rarely cut enough the first time
                    if built.fits:
                        break
                    result = privacy.scrub(shorten(result, int(built.room * keep), provider, model))
                    built = render.build_pdf({**result["resume"], **identity}, template, staged, "letter", pages, watermark)
                digest = hashlib.sha256(staged.read_bytes()).hexdigest()
                pdf = render.publish_pdf(staged, pdf, overwrite=args.overwrite)
        except (LLMError, OSError, RuntimeError) as error:
            say(f"  {paint('Failed', '1;31')} · {template.name} · {provider.name} ({error})")
            continue
        completed.append(report.ComparisonResume(
            template.name, pdf, built.text, result,
            provider=provider.name, model=model, pages=built.pages,
            sha256=digest, published_as=pdf.relative_to(output).as_posix(),
        ))
        length = f"{built.pages} page{'s' if built.pages != 1 else ''}"
        if built.pages > pages:
            length += paint(f" (target {pages})", "33")
        say(f"  {paint(template.name, '1')} · {length} · {provider.name} ({model})")
        if result["added"]:
            label = "Excluded" if policy == "strict" else "Bridged" if policy == "bridge" else "Added"
            say(f"    {paint(label, '33')} {len(result['added'])} claim(s) beyond profile: "
                f"{', '.join(a['claim'] for a in result['added'])[:110]}")
        if not sys.stdout.isatty():
            print(pdf, flush=True)
    if not completed:
        raise LLMError("No PDF was generated. See the errors above.")
    if watermark:
        say(paint("  Draft watermark applied · Pass FORCE=1 to omit it", "33"))
    target = role or "Target role"
    if company:
        target += f" at {company}"
    draft = watermark or policy == "free"
    eval_data = report.evaluate(completed, shared_job, profile_text, target, fill=args.fill,
                                synthetic=synthetic, draft=draft)
    summary = report.render_evaluation(eval_data, color=color)
    plain_summary = report.render_evaluation(eval_data, color=False)
    eval_rows = {row["template"]: row for row in (eval_data or {}).get("rows", [])}
    build_records = []
    for item in completed:
        row = eval_rows.get(item.template) or {}
        rec = {
            "sha256": item.sha256,
            "pdf_path": str(item.path.resolve()),
            "published_as": item.published_as,
            "template": item.template,
            "provider": item.provider,
            "requested_model": item.model,
            "pages": item.pages,
            "source": "synthetic" if synthetic else "posting",
            "language": args.lang,
            "fill": args.fill,
            "match_score": row.get("match"),
            "grounded_score": row.get("grounded"),
            "study_gap": row.get("study_gap"),
            "reqs_complete": row.get("reqs_complete"),
            "reqs_partial": row.get("reqs_partial"),
            "keywords_matched": row.get("keywords_matched"),
            "examples_matched": row.get("examples_matched"),
            "bridged_claims": row.get("bridged_claims") or [],
            "is_recommended": row.get("is_recommended", False),
        }
        if synthetic:
            rec.update(brief_provider=synth_provider.name, brief_requested_model=synth_model)
        build_records.append(rec)
    run_record = {
        "company": company,
        "company_dir": company_dir,
        "role": role,
        "market": market_input,
        "source": "synthetic" if synthetic else "posting",
        "language": args.lang,
        "fill": args.fill,
        "policy": policy,
        "draft": draft,
        "baseline": (eval_data or {}).get("baseline", 0),
        "profile_reqs_full": (eval_data or {}).get("profile_reqs_full", 0),
        "profile_reqs_partial": (eval_data or {}).get("profile_reqs_partial", 0),
        "reqs_total": (eval_data or {}).get("reqs_total", 0),
        "keywords_total": (eval_data or {}).get("keywords_total", 0),
        "recommended_templates": (eval_data or {}).get("leaders") or [],
        "available_evidence": (eval_data or {}).get("missed") or {},
        "profile_gaps": (eval_data or {}).get("gaps") or [],
        "bridged_claims": (eval_data or {}).get("bridged") or [],
        "report_text": plain_summary,
    }
    try:
        run_id = history.record_run(run_record, build_records)
    except (OSError, sqlite3.Error) as error:
        run_id = None
        say(f"  Could not record build report in SQLite: {error}")
    if summary:
        say(f"\n{summary}")
        if run_id is not None:
            say(paint(f"  Saved as Run #{run_id} · View anytime with: make report ID={run_id}", "2"))
    if sys.stdout.isatty():
        say("\n" + paint("PDFs", "1;36"))
        for item in completed:
            print(item.path, flush=True)


def cmd_report(args) -> None:
    color = sys.stdout.isatty() and not os.getenv("NO_COLOR") and os.getenv("TERM") != "dumb"
    if args.file:
        run = history.find_by_file(Path(args.file))
        if not run:
            raise SystemExit(f"cvelio: No saved build found for {args.file}")
        print(report.saved_run_view(run, color=color))
        return
    detailed = any((args.id is not None, args.company, args.role))
    runs = history.list_runs(
        run_id=args.id,
        company=args.company or "",
        role=args.role or "",
        limit=args.limit or (5 if detailed else 15),
    )
    if not runs:
        print("No matching CV runs found in ~/.config/cvelio/cvelio.db." if detailed
              else report.runs_summary_table([], color=color))
        return
    if detailed:
        divider = "\n" + ("─" * 72) + "\n"
        print(divider.join(report.saved_run_view(run, color=color) for run in runs))
    else:
        print(report.runs_summary_table(runs, color=color))


def cmd_show(args) -> None:
    path = profile_path(args)
    ev_dir = enrich.folder(path)
    cfg = config.path()
    db = history.path()
    files = [("config", cfg), ("profile", path)]
    if ev_dir.is_dir():
        files += [(f"evidence/{p.stem}", p) for p in sorted(ev_dir.glob("*.yaml"))]
    files.append(("database", db))
    print("Cvelio source files (fed into resume builds):\n")
    for label, file in files:
        if file.is_file():
            size = file.stat().st_size
            if label == "database":
                c = history.counts()
                print(f"  {label:<20} {file}  ({size} B, {c['postings']} postings, {c['runs']} runs, {c['builds']} builds)")
            else:
                lines = len(file.read_text(encoding="utf-8").splitlines())
                print(f"  {label:<20} {file}  ({lines} lines, {size} B)")
        else:
            note = "none yet (populated as you run make cv)" if label == "database" else "missing"
            print(f"  {label:<20} {file}  ({note})")
    if args.full:
        _, combined = profile.load(path)
        print("\n--- Combined profile + evidence sent to models ---\n")
        print(combined)


def cmd_templates(_args) -> None:
    for t in TEMPLATES.values():
        default = "  (default)" if t.name == DEFAULT_TEMPLATE else ""
        print(f"{t.name:<12} {t.audience}. {t.pages} page{'s' if t.pages > 1 else ''}.{default}")


def cmd_doctor(args) -> None:
    ok = True

    def line(good: bool, label: str, detail: str, required: bool = True) -> None:
        nonlocal ok
        ok = ok and (good or not required)
        print(f"  {'ok ' if good else ('MISSING' if required else '-  ')}  {label:<10} {detail}")

    settings = config.load()
    tectonic = shutil.which("tectonic")
    line(bool(tectonic), "tectonic", tectonic or "not found. macOS: brew install tectonic. Others: https://tectonic-typesetting.github.io")
    path = profile_path(args)
    try:
        data, _ = profile.load(path)
        files = sorted(p.stem for p in enrich.folder(path).glob("*.yaml")) if enrich.folder(path).is_dir() else []
        line(True, "profile", f"{path} ({data['name']}, {len(data.get('experience') or [])} roles)")
        line(bool(files), "evidence", ", ".join(files) if files else "none yet (optional: make enrich)", required=False)
    except profile.ProfileError as error:
        line(False, "profile", str(error))
    ssm = settings.get("aws_ssm") or {}
    line(True, "settings", f"voice: {settings.get('voice') or 'implied'}, gender: {settings.get('gender') or 'not set'}, "
                           f"watermark_fill: {config.watermark_fill():g}, "
                           f"keys: {'AWS Parameter Store ' + ssm['prefix'] if ssm.get('prefix') else 'environment / .env'}")
    line(True, "output", str(config.default_output_dir()))
    db = history.path()
    c = history.counts()
    line(db.is_file(), "database",
         f"{db} ({c['postings']} postings, {c['runs']} runs, {c['builds']} builds)"
         if db.is_file() else f"{db} (created on first build)", required=False)
    ready = available()
    line(bool(ready), "providers", ", ".join(f"{p.name} ({os.getenv(p.name.upper() + '_MODEL') or p.default_model})" for p in ready)
         or "no API key found. Set one in the environment or .env, or run: make init")
    apify, github = bool(config.secret("APIFY_TOKEN", "apify")), bool(config.github_token())
    line(apify, "apify", "token found (LinkedIn for make enrich)" if apify else "no token (only needed to read LinkedIn)", required=False)
    line(github, "github", "token found (repositories for make enrich)" if github else "no token (only needed to read GitHub)", required=False)
    print("\nReady to build." if ok else "\nFix the MISSING items above, then run: make doctor")
    if not ok:
        raise SystemExit(1)


def fill_level(value: str) -> float:
    level = float(value)
    if not 0 <= level <= 1:
        raise argparse.ArgumentTypeError("must be between 0 and 1")
    return level


def parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--profile", help="path to your profile (default: ~/.config/cvelio/profile.yaml or $CVELIO_PROFILE)")
    common.add_argument("--provider", choices=list(PROVIDERS), help="model provider")
    common.add_argument("--model", help="model name (default: the provider's default)")

    main = argparse.ArgumentParser(prog="cvelio", description="Turn one profile into a resume aimed at each job posting.")
    main.add_argument("--version", action="version", version=f"cvelio {__version__}")
    sub = main.add_subparsers(dest="command", required=True, metavar="command")

    p = sub.add_parser("init", parents=[common], help="set your preferences, create your profile, and optionally enrich",
                       description="Ask preference questions, create your profile from files or pasted notes, "
                                   "and optionally gather GitHub/LinkedIn evidence.")
    p.add_argument("sources", nargs="*", metavar="FILE", help="existing resume or notes to import (pdf, txt, md)")
    p.add_argument("--name", help="candidate name kept locally when the document header is unclear")
    p.add_argument("--force", action="store_true", help="replace an existing profile")
    p.set_defaults(run=cmd_init)

    p = sub.add_parser("enrich", parents=[common], help="gather evidence from GitHub and LinkedIn",
                       description="Read your GitHub repositories (descriptions and READMEs, never source code) and "
                                   "your LinkedIn profile and posts, and save what they show as evidence files.")
    p.add_argument("--linkedin", metavar="URL", help="LinkedIn profile address (default: the one in your profile's links)")
    p.add_argument("--only", choices=["github", "linkedin"], help="read just one source")
    p.set_defaults(run=cmd_enrich)

    p = sub.add_parser("build", parents=[common], help="write resumes from stdin, clipboard, or a role title",
                       description="Write PDF resumes aimed at one job posting (stdin) or a generic role title (--role).")
    p.add_argument("-c", "--company", help="target company name for the output folder")
    p.add_argument("--role", help="target role title and PDF filename; synthesizes a brief if stdin has no posting")
    p.add_argument("--file-role", help="role to use in the PDF filename, independent of the posting title")
    p.add_argument("--market", help="target market, location, or work mode for --role (e.g. 'LATAM hybrid', 'US Remote')")
    p.add_argument("-t", "--template", choices=list(TEMPLATES), help="build only this style (see: cvelio templates)")
    p.add_argument("--fill", type=fill_level, default=DEFAULT_FILL, metavar="0..1",
                   help="target match / gap-filling level: 0 is strict (profile facts only), "
                        "0.8 (default) bridges plausible skill gaps toward ~80%% match, "
                        "and above 0.8 drafts an aspirational resume with watermark")
    p.add_argument("--force", action="store_true", help="above watermark_fill: omit the watermark")
    p.add_argument("--overwrite", action="store_true", help="replace an existing PDF in place instead of versioning into dated folders")
    p.add_argument("--lang", default="English", help="language of the resume (default: English)")
    p.add_argument("--pages", type=int, choices=[1, 2], help="target length (default: the template's)")
    p.add_argument("-o", "--out", default=None,
                   help="output folder (default: ~/Desktop/cvelio on desktop OSes, or $CVELIO_OUT)")
    p.set_defaults(run=cmd_build)

    p = sub.add_parser("report", help="inspect saved CV comparison tables, winners, models, and bridged claims",
                       description="Query ~/.config/cvelio/cvelio.db to review saved CV runs, scores, models, and interview prep claims.")
    p.add_argument("--id", type=int, help="show full report for a specific run ID")
    p.add_argument("-c", "--company", help="filter saved runs by company or folder name (e.g. 'roles', 'Stripe')")
    p.add_argument("--role", help="filter saved runs by role title")
    p.add_argument("--file", help="look up a specific generated PDF by SHA-256 hash or path")
    p.add_argument("--limit", type=int, help="maximum number of runs to show")
    p.set_defaults(run=cmd_report)

    p = sub.add_parser("show", parents=[common], help="show the raw profile and evidence file locations")
    p.add_argument("--full", action="store_true", help="also print the combined profile + evidence text")
    p.set_defaults(run=cmd_show)

    p = sub.add_parser("templates", help="list the available styles")
    p.set_defaults(run=cmd_templates)

    p = sub.add_parser("doctor", parents=[common], help="check that everything is set up")
    p.set_defaults(run=cmd_doctor)
    return main


def main(argv: list[str] | None = None) -> None:
    load_dotenv()
    args = parser().parse_args(argv)
    try:
        args.run(args)
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("\nCancelled.") from None
    except (LLMError, profile.ProfileError, RuntimeError, OSError) as error:
        raise SystemExit(f"cvelio: {error}") from None
