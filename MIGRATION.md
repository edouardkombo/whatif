# Migrating from WhatIF 0.1.x to 2.0

## CLI

Old:

```bash
whatif scan ./ --llm on
```

Still supported as a compatibility alias, but the recommended command is:

```bash
whatif analyze .
```

AI providers are now configured by `--provider` / `--model` or `whatif.toml` rather than the old `--llm on|off` switch.

## Output

Old folder summaries such as `.logic_map.v1.json` are replaced by:

```text
.whatif/report.json
.whatif/report.md
.whatif/tests/test_whatif_generated.py
.whatif/logs/<run>.log
```

## Reasoning model

2.0 removes domain-specific assumptions from the core engine. Findings must be grounded in repository evidence and are categorized as forgotten acceptance criteria, regressions, architecture/resilience concerns, security/data-integrity concerns, compatibility, or observability gaps.

## QScript

QScript remains a separate repository and is **not** required by WhatIF. If `.qscript` files exist, WhatIF reads them as explicit coverage evidence so it can focus on risks outside the declared feature contract.
