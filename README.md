# WHATIF

> “You have **X**. **What if** **Y** happens? → Then **Z** (realistic consequence).”

`whatif` scans your code/docs and produces a **single What-If report** per folder that highlights concrete risks and downstream consequences — not just summaries. It works offline with local models (Ollama) or with hosted providers (OpenAI, Qwen, DeepSeek, Grok, etc.) and is built to survive messy LLM outputs.

---

## Highlights

- **One report per folder** – a clear, human-readable markdown with **only What-If scenarios** (no raw propositions).
- **Realistic, domain-aware scenarios** – uniqueness, routing/lanes, clamping/bands, restyling drift, required schema, etc.
- **Robust extraction** – chunked prompting, strict JSON sentinels, auto-repair, and soft-fail (no crash on bad LLM output).
- **Fallback without LLM** – AST-based hints (asserts/docstrings) and **file-presence heuristics** still produce valuable scenarios.
- **Model-agnostic** adapter – switch between Ollama/Qwen/OpenAI/DeepSeek/Grok without touching core logic.

---

## Quick Start

```bash
# optional: per-folder config
cp whatif.toml.example whatif.toml

# scan a directory recursively → one JSON + one human What-If report
whatif scan ./ --llm on --timeout 300
```

You’ll see:

```
Summary (JSON)  .whatif/summaries/<folder>.logic_map.v1.json
Summary (Human) .whatif/summaries/<folder>.logic_map.v1.md
Run log:        .whatif/logs/scan_YYYYMMDDTHHMMSSZ.log
```

Ask targeted scenarios anytime later:

```bash
whatif scenario "duplicates in external_id/thread_id"   --summary .whatif/summaries/<folder>.logic_map.v1.json
```

---

## Installation

From your checkout:

```bash
pip install -e .
```

> If you previously hit *“Multiple top-level packages discovered”*, we now use explicit package discovery. Make sure you’re on the latest commit.

---

## Configuration

Create a `whatif.toml` **in the folder you scan**:

```toml
[ingest]
include = ["**/*.py", "**/*.md", "**/*.yaml", "**/*.yml", "**/*.json"]
exclude = ["**/.whatif/**", "**/.git/**", "**/__pycache__/**"]

[llm]
# switch freely: ollama | openai | qwen | deepseek | grok  (adapters must be configured)
provider = "ollama"
model = "qwen2:7b-instruct"
temperature = 0.0
top_p = 1.0
max_tokens = 1536
seed = 0
timeout_seconds = 300
```

Environment knobs:

```bash
export WHATIF_LLM_RETRIES=5
export WHATIF_LLM_BACKOFF=1.5
export OLLAMA_USE_CHAT=1   # if your daemon only exposes /api/chat
```

Per-run overrides:

- `--timeout` → `llm.timeout_seconds`
- `--max-chars` and `--overlap` → chunking size/overlap

---

## Usage

### Scan

```bash
whatif scan PATH... [--llm on|off] [--timeout SEC] [--max-chars N] [--overlap M]
```

- **Single DIR** → **one** folder summary (JSON) + **one** human report (Markdown).
- **Single FILE** → writes a per-file map (tooling) and contributes to a folder summary when scanning a dir.
- **Multiple paths** → per-file maps only.

During the run you’ll see a live loader with each step logged.

### Scenario (ad-hoc Q&A)

```bash
whatif scenario "your hypothesis here"   --summary .whatif/summaries/<folder>.logic_map.v1.json
```

- Routes your hypothesis through the consequence engine.
- If keywords don’t match, it falls back to inferred risks from the saved summary.

---

## Output

### Machine (JSON)

`.whatif/summaries/<folder>.logic_map.v1.json`

```json
{
  "schema": "logic_map.v1",
  "kind": "folder_summary",
  "folder": "/abs/path",
  "stats": { "files": 8, "propositions": 14 },
  "generated_at": "2025-09-27T20:00:22Z",
  "propositions": [ { "text": "...", "provenance": { "file": "..." }, ... } ],
  "scanned_files": [ "/abs/path/a.py", "/abs/path/b.py", "..."],
  "notes": []
}
```

### Human (Markdown — What-If only)

`.whatif/summaries/<folder>.logic_map.v1.md`

```markdown
# What-If Report
- **Folder**: /abs/path
- **Files scanned**: 8
- **Generated at**: 2025-09-27T20:00:22Z

## What-If Consequences
- **[CRITICAL]** What if `(external_id, thread_id)` isn’t unique? → ...
  law: `non_contradiction` • witness: `/path/tools.py`
- **[MAJOR]** What if HANDOFF flags are set while `lane != HANDOFF`? → ...
  law: `non_contradiction` • witness: `/path/orchestrator.py`
...
```

> The report intentionally excludes raw propositions. WHATIF is scenario-first.

---

## How It Works

1. **Chunked extraction** – large files are split with overlap; each chunk is prompted via `extract_props.v2` (strict JSON sentinels).
2. **Parse/repair/soft-fail** – strict JSON parse → sentinel block → first-JSON extraction; if all fail, we return `{propositions: []}` (no crash).
3. **AST fallback** – for Python files that still yield nothing, we synthesize minimal signals from `assert` and docstrings.
4. **Folder summary** – flattens propositions and records **every scanned file** (even those with no LLM output).
5. **Consequence engine** – infers realistic “What-If → Then” scenarios from (a) props, (b) scanned files, and (c) domain heuristics (uniqueness, HANDOFF invariants, price clamping/bands, restyling drift, required schema).

---

## Provider / Model Switching

You can swap models without changing core logic. Set in `whatif.toml`:

- **Ollama** (local): `provider="ollama"`, `model="qwen2:7b-instruct"` (or your local tag)  
  - Tip: `export OLLAMA_USE_CHAT=1` if `/api/generate` isn’t supported.
- **OpenAI / Qwen Cloud / DeepSeek / Grok**: configure your adapter’s credentials via env vars or a provider-specific block (see `whatif_core/llm/providers/*`).

Keep `temperature=0.0` for deterministic extraction.

---

## Logging & Artifacts

- Run log: `.whatif/logs/scan_<timestamp>.log`
- Per-file errors: `.whatif/errors/*.err.txt` (raw LLM or parsing issues)
- Ledger: `.whatif/ledger.sqlite` (maps and summaries registry)
- Maps (multi-path runs): `.whatif/maps/<relative_path>.logic_map.v1.json`

---

## Troubleshooting

- **Non-JSON LLM output**  
  Handled automatically. The run continues; check `.whatif/errors/...` for the offending file.

- **Only a few scenarios show**  
  Confirm your `include` patterns capture key files (e.g., `tools.py`, `orchestrator.py`, `templates.py`, `contracts.py`).  
  The engine also considers `scanned_files` to emit file-based scenarios when props are sparse.

- **Timeouts (Ollama)**  
  Increase `--timeout` or `llm.timeout_seconds`. Ensure the daemon is reachable; set `OLLAMA_USE_CHAT=1` if needed.

- **Run finishes but Markdown is empty**  
  Extremely aggressive excludes or empty tree; relax `ingest.include` / `exclude`.

---

## Security / Privacy

- No source code leaves your machine unless you configure a hosted provider.
- Logs and summaries are written locally under `.whatif/`.
- For hosted LLMs, set provider env vars according to your compliance policies.

---

## License

Proprietary. All rights reserved.
