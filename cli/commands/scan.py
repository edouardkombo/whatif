# cli/commands/scan.py
import json, os, traceback
from pathlib import Path

import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn, TimeRemainingColumn

from whatif_core.util.config import load_config
from whatif_core.ingest.detector import iter_files
from whatif_core.llm.client import generate_json
from whatif_core.llm.schemas import PropsResponse, ValidationError
from whatif_core.util.hashing import sha256_text, lmh_from_payload
from whatif_core.store.ledger import init_db, save_logic_map
from whatif_core.mapping.summarize import build_folder_summary
from whatif_core.util.logging import RunLogger
from whatif_core.parse.adapters.python_ast import python_ast_hints

console = Console()
PROMPT_V2 = Path(__file__).resolve().parents[2] / "whatif_core" / "llm" / "prompts" / "extract_props.v2.txt"

# ---------- helpers ----------

def chunk_text(text: str, max_chars: int = 8000, overlap: int = 500):
    if len(text) <= max_chars:
        yield 0, text
        return
    start = 0
    idx = 0
    while start < len(text):
        end = min(len(text), start + max_chars)
        yield idx, text[start:end]
        if end == len(text):
            break
        start = end - overlap
        idx += 1

def dedupe_props(props: list[dict]) -> list[dict]:
    seen = set()
    out = []
    for p in props:
        key = (p.get("text","").strip().lower(), p.get("subject") or "", p.get("relation") or "", p.get("object") or "")
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return out

def lang_hint_for_path(p: Path) -> str:
    suf = p.suffix.lower()
    return {
        ".py": "python", ".md": "markdown", ".yaml": "yaml", ".yml": "yaml",
        ".json": "json", ".js": "javascript", ".ts": "typescript",
    }.get(suf, "text")

def props_from_hints(hints: dict, file_path: str, max_items: int = 12) -> list[dict]:
    """Fallback: synthesize minimal propositions from asserts/docstrings for non-empty map and better what-if coverage."""
    props: list[dict] = []
    for idx, a in enumerate(hints.get("asserts", [])[:max_items]):
        expr = (a.get("expr") or "").strip()
        if not expr:
            continue
        props.append({
            "pid": f"FA{idx+1:03d}",
            "text": f"Assert: {expr}",
            "subject": None, "relation": None, "object": None,
            "negated": False, "scope": "file", "confidence": 0.40
        })
    for jdx, d in enumerate(hints.get("docstrings", [])[:max_items - len(props)]):
        owner = d.get("owner") or "module"
        text = (d.get("text") or "").splitlines()[0][:200]
        if not text:
            continue
        props.append({
            "pid": f"FD{jdx+1:03d}",
            "text": f"Docstring({owner}): {text}",
            "subject": None, "relation": None, "object": None,
            "negated": False, "scope": "file", "confidence": 0.35
        })
    return props

def write_folder_markdown(summary_json: dict, md_path):
    """
    Render the human-readable WHAT-IF report (Markdown) ONLY.
    Propositions are not listed; we surface inferred consequences directly.
    """
    # Lazy import to avoid hard dependency
    try:
        from whatif_core.verdicts.whatif_engine import infer_consequences
    except Exception:
        def infer_consequences(props, files_idx=None):  # type: ignore
            return []

    folder = summary_json.get("folder", "")
    stats = summary_json.get("stats", {}) or {}
    props = summary_json.get("propositions", []) or []
    files_idx = summary_json.get("scanned_files", []) or []
    generated = summary_json.get("generated_at", "")

    whatifs = infer_consequences(props, files_idx)

    lines: list[str] = []
    lines.append("# What-If Report\n")
    lines.append(f"- **Folder**: {folder}")
    lines.append(f"- **Files scanned**: {stats.get('files', 0)}")
    lines.append(f"- **Generated at**: {generated}\n")

    lines.append("## What-If Consequences\n")
    if not whatifs:
        lines.append("_(none inferred)_\n")
    else:
        for v in whatifs:
            sev = (v.get("severity") or "minor").upper()
            headline = (v.get("headline") or "").strip()
            law = v.get("law_ref", "")
            witnesses = ", ".join([w for w in v.get("witness", []) if w])
            lines.append(f"- **[{sev}]** {headline}")
            meta = []
            if law:
                meta.append(f"law: `{law}`")
            if witnesses:
                meta.append(f"witness: `{witnesses}`")
            if meta:
                lines.append("  " + " • ".join(meta))
        lines.append("")

    md_path = Path(md_path)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text("\n".join(lines), encoding="utf-8")

# ---------- command ----------

@click.command(help="Scan files. Single DIR → ONE summary; single FILE → one map; multiple paths → per-file maps.")
@click.argument("paths", nargs=-1, type=click.Path(exists=True))
@click.option("--llm", type=click.Choice(["on","off"]), default="on")
@click.option("--config", "config_path", type=click.Path(exists=False, dir_okay=False), default=None)
@click.option("--timeout", default=None, type=int, help="LLM timeout seconds")
@click.option("--retries", default=None, type=int, help="LLM retries (env WHATIF_LLM_RETRIES)")
@click.option("--fail-fast/--no-fail-fast", default=False)
@click.option("--max-chars", default=8000, type=int, help="Max chars per LLM call")
@click.option("--overlap", default=500, type=int, help="Overlap chars between chunks")
def cmd_scan(paths, llm, config_path, timeout, retries, fail_fast, max_chars, overlap):
    cfg = load_config(config_path)
    include = cfg["ingest"]["include"]
    exclude = cfg["ingest"]["exclude"]
    provider = cfg["llm"]["provider"]
    model = cfg["llm"]["model"]
    if timeout is not None:
        cfg["llm"]["timeout_seconds"] = timeout
    if retries is not None:
        os.environ["WHATIF_LLM_RETRIES"] = str(retries)

    work_root = Path(".whatif")
    maps_dir = work_root / "maps"
    sums_dir = work_root / "summaries"
    err_dir  = work_root / "errors"
    for d in (work_root, maps_dir, sums_dir, err_dir):
        d.mkdir(parents=True, exist_ok=True)
    db_path = work_root / "ledger.sqlite"
    conn = init_db(str(db_path))

    prompt_template = PROMPT_V2.read_text(encoding="utf-8")
    p_list = [Path(p).resolve() for p in paths]
    single_dir_mode = (len(p_list) == 1 and p_list[0].is_dir())
    base_dir = p_list[0] if single_dir_mode else None

    # Build targets
    targets: list[tuple[Path | None, Path]] = []
    if single_dir_mode:
        for f in iter_files(base_dir, include, exclude):
            targets.append((base_dir, f.resolve()))
    else:
        for p in p_list:
            if Path(p).is_file():
                targets.append((None, Path(p).resolve()))
            else:
                for f in iter_files(Path(p), include, exclude):
                    targets.append((Path(p).resolve(), f.resolve()))

    collected_maps: list[dict] = []
    created = 0
    errors = 0
    logger = RunLogger()
    logger.line(f"START scan paths={paths} llm={llm} provider={provider} model={model} timeout={cfg['llm']['timeout_seconds']}")

    def extract_for_file(base_root: Path | None, f: Path) -> dict | None:
        nonlocal created, errors
        logger.line(f"READ {f}")
        try:
            text = f.read_text(encoding="utf-8", errors="ignore")
        except Exception as e:
            errors += 1
            msg = f"FILE READ ERROR {f}: {e}"
            logger.line(msg)
            (err_dir / (f"{f.as_posix().replace('/','_')}.err.txt")).write_text(msg + "\n" + traceback.format_exc(), encoding="utf-8")
            if fail_fast: raise
            return None

        file_sha = sha256_text(text)
        language = lang_hint_for_path(f)
        hints = python_ast_hints(text) if language == "python" else {"asserts": [], "docstrings": []}

        # LLM extraction (chunked + reprompt). Returns normalized dict.
        props_all: list[dict] = []
        if llm == "on":
            chunks = list(chunk_text(text, max_chars=max_chars, overlap=overlap))
            total_chunks = len(chunks) or 1
            for idx, chunk in chunks:
                preface = (
                    f"FILE: {f.name}\nPATH: {f.as_posix()}\nLANGUAGE: {language}\n"
                    f"HINTS:\n{json.dumps(hints, ensure_ascii=False)}\n\nSOURCE:\n"
                )
                prompt = f"{prompt_template.strip()}\n\n{preface}{chunk}"
                try:
                    logger.line(f"LLM REQUEST {f} chunk {idx+1}/{total_chunks} model={model}")
                    out = generate_json(
                        provider_name=provider,
                        model=model,
                        prompt=prompt,
                        params_overrides=dict(
                            temperature=cfg["llm"]["temperature"],
                            top_p=cfg["llm"]["top_p"],
                            max_tokens=cfg["llm"]["max_tokens"],
                            seed=cfg["llm"]["seed"],
                            timeout_seconds=cfg["llm"]["timeout_seconds"],
                            stream=False,
                        ),
                        metadata={"prompt_version": "extract_props.v2", "file_sha": file_sha, "path": str(f), "chunk_index": idx},
                        soft_fail=True,
                    )
                except Exception as e:
                    errors += 1
                    msg = f"LLM ERROR {f} chunk {idx}: {e}"
                    logger.line(msg)
                    (err_dir / (f"{f.as_posix().replace('/','_')}.err.txt")).write_text(msg + "\n" + traceback.format_exc(), encoding="utf-8")
                    if fail_fast: raise
                    continue

                if not out.get("propositions"):
                    reprompt = (
                        "You returned no propositions. Try again strictly.\n"
                        "Return 3-15 atomic claims if present. Keep BEGIN_JSON/END_JSON and schema.\n"
                    )
                    out = generate_json(
                        provider_name=provider,
                        model=model,
                        prompt=(reprompt + "\n" + prompt),
                        params_overrides=dict(
                            temperature=cfg["llm"]["temperature"],
                            top_p=cfg["llm"]["top_p"],
                            max_tokens=cfg["llm"]["max_tokens"],
                            seed=cfg["llm"]["seed"],
                            timeout_seconds=cfg["llm"]["timeout_seconds"],
                            stream=False,
                        ),
                        metadata={"prompt_version": "extract_props.v2_reprompt", "file_sha": file_sha, "path": str(f), "chunk_index": idx},
                        soft_fail=True,
                    )

                for p in out.get("propositions", []):
                    if "text" in p and p["text"]:
                        props_all.append(p)

        # Fallback from AST hints if nothing extracted
        if not props_all:
            synthesized = props_from_hints(hints, str(f))
            if synthesized:
                logger.line(f"FALLBACK from AST hints for {f}: {len(synthesized)} props")
                props_all.extend(synthesized)

        # Dedupe & validate
        props_all = dedupe_props(props_all)
        normalized = {"propositions": props_all}

        try:
            resp = PropsResponse(**normalized)
        except ValidationError as e:
            errors += 1
            msg = f"SCHEMA ERROR {f}: {e}"
            logger.line(msg)
            (err_dir / (f"{f.as_posix().replace('/','_')}.err.txt")).write_text(
                msg + "\n\nNormalized object:\n" + json.dumps(normalized, indent=2),
                encoding="utf-8",
            )
            if fail_fast: raise
            return None

        payload = {
            "schema": "logic_map.v1",
            "file": {"path": str(f), "sha256": file_sha},
            "extraction": {"tooling": {"llm": {"provider": provider, "model": model, "prompt": "extract_props.v2"}}},
            "propositions": [p for p in resp.propositions],  # pydantic objects OK; saved as json via model_dump in ledger
            "notes": [],
        }
        # Convert pydantic models to plain dicts for JSON write/ledger save
        payload["propositions"] = [p.model_dump() for p in payload["propositions"]]
        lmh = lmh_from_payload(payload)

        if not single_dir_mode:
            rel = f if base_root is None else f.relative_to(base_root)
            out_path = maps_dir / (str(rel) + ".logic_map.v1.json")
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            logger.line(f"WRITE MAP {out_path}")
            console.log(f"[green]OK[/] {f} → {out_path}  [dim]{lmh}[/]")

        save_logic_map(conn, lmh, str(f), payload)
        created += 1
        return payload

    # Progress + run
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), BarColumn(),
                  TextColumn("{task.completed}/{task.total}"), TimeElapsedColumn(), TimeRemainingColumn(),
                  console=console, transient=False) as progress:
        task = progress.add_task("Scanning files", total=len(targets))
        for base, f in targets:
            progress.update(task, description=f"Extracting: {f.name}")
            try:
                m = extract_for_file(base, f)
                if single_dir_mode and m:
                    collected_maps.append(m)
            except Exception:
                errors += 1
                logger.line("FATAL:\n" + traceback.format_exc())
                if fail_fast: raise
            finally:
                progress.advance(task)

    # Folder summary (JSON + Markdown) and visible paths
    if single_dir_mode:
        summary = build_folder_summary(str(base_dir), collected_maps)
        base_name = base_dir.name or Path.cwd().name or "root"
        summary_json_path = sums_dir / (base_name + ".logic_map.v1.json")
        summary_md_path   = sums_dir / (base_name + ".logic_map.v1.md")
        summary_json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        write_folder_markdown(summary, summary_md_path)

        logger.line(f"WRITE SUMMARY JSON {summary_json_path} files={summary['stats']['files']} props={summary['stats']['propositions']}")
        logger.line(f"WRITE SUMMARY MD   {summary_md_path}")
        console.log(f"[bold green]Summary (JSON)[/] {summary_json_path}")
        console.log(f"[bold green]Summary (Human)[/] {summary_md_path}")

    logger.line(f"END processed={len(targets)} maps={created} errors={errors} ledger={db_path}")
    logger.close()
    console.print(f"[bold]Scan[/] paths={paths} llm={llm} provider={provider} model={model}")
    console.print(f"Processed files: {len(targets)}, maps written: {created}, errors: {errors}, db: {db_path}")
    if single_dir_mode:
        console.print(f"Folder summary JSON: {summary_json_path}")
        console.print(f"Folder summary MD:   {summary_md_path}")
    console.print("Run log: " + str(logger.path))

