# WhatIF

> **WhatIF is an adversarial requirements and regression engine that discovers the failure cases your acceptance criteria forgot to specify, and the existing behaviour your change might accidentally break.**

A feature can pass every acceptance test and still damage something outside the ticket.

WhatIF starts from the **change** and deliberately looks beyond it. It reads the Git diff, source code, tests, specifications, dependency relationships, and optionally QScript contracts, then asks two separate questions:

1. **What did we forget to consider or test in the feature itself?**
2. **What existing behaviour elsewhere in the repository could this change regress?**

WhatIF produces an evidence-grounded report and, only when a finding contains enough concrete information to be safely translated, a normal **pytest** probe.

```text
Jira / spec / Git diff
          +
      source code
          +
    existing tests
          +
 optional QScript
          |
          v
     Change anchors
          |
          v
 dependency / blast radius
          |
     +----+----+
     |         |
 deterministic  AI reasoning
 operators      Ollama / OpenAI / Claude
     |         |
     +----+----+
          |
          v
   WhatIF scenarios
          |
    evidence gate
          |
     +----+------------------+
     |                       |
     v                       v
 validated pytest        review-only
 HTTP/browser probe      architectural/manual risk
```

## WhatIF and QScript are deliberately different

[QScript](https://github.com/edouardkombo/qscript) is a separate repository and solves a different problem.

| | QScript | WhatIF |
|---|---|---|
| Primary question | Did the feature do what we explicitly said it must do? | What did we forget, and what else could this change break? |
| Scope | The feature / acceptance contract | The feature **plus its repository blast radius** |
| Input | Human-written executable acceptance criteria | Git change, code, tests, specs, dependency graph, optional QScript |
| Output | PASS / FAIL of declared behaviour | Counterfactual risks, regression risks, test candidates |
| Runtime | QScript adapters | pytest for validated generated probes |
| Relationship | Independent project | Can **read** QScript as coverage evidence, but never requires or generates it |

A `.qscript` file tells WhatIF, "this behaviour is already explicitly covered." WhatIF can then spend its attention on the gaps around and beyond that contract.

**QScript tests what you intended to build. WhatIF searches the surrounding system for what you did not intend to break.**

---

## Why pytest?

WhatIF does not introduce another test DSL or another test runner.

The V2 execution target is intentionally small:

- **HTTP/API finding** → ordinary pytest + `httpx`
- **Browser finding** → ordinary pytest + Playwright
- **Python/internal finding** → reported for developer review by default
- **CLI/process finding** → reported for developer review by default
- **Architectural or insufficiently provable finding** → report only

This keeps WhatIF focused on reasoning and change impact instead of maintaining a second testing ecosystem.

---

## Core design laws

1. **Evidence before imagination.** High-confidence findings must point to real repository files.
2. **Change-aware, repository-wide.** The ticket/change is the anchor, not the boundary.
3. **Static analysis maps relationships; AI reasons about consequences.** The model is not asked to invent the dependency graph.
4. **QScript is optional evidence.** WhatIF has no QScript runtime dependency.
5. **Generated does not mean trusted.** AI-proposed test plans pass deterministic structural validation before pytest is emitted.
6. **Analysis never executes generated tests.** `whatif analyze` only writes artifacts. Execution requires an explicit `whatif test`.
7. **No arbitrary AI shell/Python execution.** V2 only auto-emits constrained HTTP/browser probes. Python and CLI plans are review-only.
8. **Privacy is explicit.** Remote/hosted providers are blocked unless you pass `--allow-hosted` or set `WHATIF_ALLOW_HOSTED=1`; the CLI also tells you when repository context may leave the machine.

---

## Installation

Python 3.11+ is required.

### Recommended for a global `whatif` command

From the repository checkout:

```bash
pipx install .
```

The `whatif` command is installed by the package entry point and can then be used from any project.

For development:

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
python -m pip install -U pip
python -m pip install -e '.[dev]'
```

For generated pytest execution:

```bash
python -m pip install -e '.[test]'
```

For browser probes as well:

```bash
python -m pip install -e '.[test,browser]'
playwright install chromium
```

Verify the package:

```bash
./scripts/verify.sh
```

---

## 60-second start

Inside the application repository you want to analyse:

```bash
whatif init
whatif analyze .
```

Artifacts:

```text
.whatif/
├── report.json
├── report.md
├── logs/
└── tests/
    ├── generated_manifest.json
    └── test_whatif_generated.py   # only when an AUTO plan passed validation
```

Read the report first:

```bash
cat .whatif/report.md
```

If executable probes were generated, point them at an **isolated test/staging environment**:

```bash
export WHATIF_BASE_URL='http://localhost:8000'
whatif test
```

State-changing HTTP probes are blocked unless you explicitly enable them:

```bash
export WHATIF_ALLOW_MUTATIONS=1
whatif test
```

Browser probes are also opt-in:

```bash
export WHATIF_ALLOW_BROWSER=1
whatif test
```

> **Do not aim generated probes at production by default.** POST/PUT/PATCH/DELETE and browser interactions can change real state. The environment guards exist deliberately.

---

## Example: the feature passes, the system still breaks

Ticket:

```text
Allow users to change their email address.
```

The feature tests may prove:

```text
PATCH /users/123
new email is stored
response is 200
```

WhatIF maps consumers outside the changed feature and may find evidence that:

```text
auth/login.py          uses email as login identity
billing/invoice.py     reads user.email
notifications/reset.py sends password reset to user.email
crm/sync.py            exports user.email
```

The report can then ask:

```text
WHATIF-003 · HIGH · regression

What if changing a user's email updates the user record but leaves an
existing authentication or downstream synchronization assumption stale?

Evidence:
- auth/login.py depends on the changed user model
- crm/sync.py depends on the changed user model

Suggested action:
Preserve the intended existing behaviour with regression coverage.
```

That is the purpose of WhatIF: **the changed feature is the starting point; the blast radius is the hunting ground.**

---

## Git-aware change detection

By default WhatIF resolves the change base in this order:

1. `--base` if supplied;
2. GitHub Actions `GITHUB_BASE_REF` when available;
3. `HEAD~1`;
4. if no base can be resolved, a full-repository analysis fallback.

When the local working tree contains staged or unstaged edits, WhatIF compares the base against the working tree so current development changes are not silently ignored. Untracked files are also included as change anchors.

Examples:

```bash
whatif analyze . --base origin/main
whatif analyze . --base v2.3.0 --head HEAD
```

The dependency mapper currently has stronger import understanding for Python and relative JavaScript/TypeScript imports, plus generic fallbacks for other supported languages. See **Known limits** below.

---

## QScript reading

QScript is optional.

If `.qscript` files exist in the scanned repository, WhatIF extracts test names, actions and assertions as **declared coverage evidence**.

Example:

```qscript
Test: Create User

POST "/users"
JSON {
  "email": "john@example.com"
}

Assert response.status is 201
Assert response.json.email is "john@example.com"

End
```

WhatIF should not waste a finding merely rediscovering that exact happy path. It should challenge what surrounds it, for example duplicates, retries, downstream ownership, auth/session state, persistence invariants, or unrelated consumers in the blast radius when repository evidence supports them.

WhatIF does **not** invoke QScript and does **not** translate findings into QScript.

---

## AI providers

WhatIF works without AI. Deterministic change/dependency operators still produce findings when the provider is disabled or unavailable.

### Ollama: local-first default

`whatif.toml`:

```toml
[ai]
provider = "ollama"
model = "qwen3"
base_url = "http://localhost:11434"
require_ai = false
```

Use any model tag available in your local Ollama installation.

Check it:

```bash
whatif doctor --provider ollama
```

If local Ollama is unavailable and `require_ai = false`, WhatIF keeps deterministic results and records the provider failure in the report instead of crashing the analysis.

### OpenAI

```bash
export OPENAI_API_KEY='...'
whatif analyze . --provider openai --model 'YOUR_AVAILABLE_MODEL_ID' --allow-hosted
```

Or configure it in `whatif.toml`:

```toml
[ai]
provider = "openai"
model = "YOUR_AVAILABLE_MODEL_ID"
```

WhatIF uses JSON-constrained provider output where supported and always validates the returned structure with Pydantic before accepting findings.

### Anthropic / Claude

```bash
export ANTHROPIC_API_KEY='...'
whatif analyze . --provider anthropic --model 'YOUR_AVAILABLE_CLAUDE_MODEL_ID' --allow-hosted
```

Or:

```toml
[ai]
provider = "anthropic"
model = "YOUR_AVAILABLE_CLAUDE_MODEL_ID"
```

Hosted providers receive selected repository context. They are **blocked by default** even when configured in `whatif.toml`; enable them for a run with `--allow-hosted` or set `WHATIF_ALLOW_HOSTED=1` in a trusted CI environment. Review your organization's source-code and data-handling policy before enabling them. A non-loopback Ollama endpoint is treated as hosted too.

### No AI

```bash
whatif analyze . --provider none
```

Nothing is sent to an AI provider.

---

## Configuration

Create `whatif.toml`:

```bash
whatif init
```

A fuller reference is included as [`whatif.toml.example`](whatif.toml.example).

Important controls:

```toml
[analysis]
blast_radius_depth = 2
max_file_bytes = 250000
max_context_chars = 180000
max_findings = 30

[ai]
provider = "ollama"
model = "qwen3"
timeout_seconds = 120
retries = 2
require_ai = false

[tests]
generate = true
output_dir = ".whatif/tests"
allow_browser = true
```

Environment overrides:

```text
WHATIF_PROVIDER
WHATIF_MODEL
WHATIF_AI_BASE_URL
WHATIF_TIMEOUT
WHATIF_MAX_FINDINGS
OPENAI_API_KEY
OPENAI_BASE_URL
ANTHROPIC_API_KEY
ANTHROPIC_BASE_URL
WHATIF_ALLOW_HOSTED=1       explicit opt-in for hosted/remote AI context transmission
```

Generated-test runtime variables:

```text
WHATIF_BASE_URL             target test/staging application
WHATIF_HTTP_TIMEOUT         HTTP timeout, default 20 seconds
WHATIF_ALLOW_MUTATIONS=1    allow generated POST/PUT/PATCH/DELETE probes
WHATIF_ALLOW_BROWSER=1      allow generated browser probes
```

---

## What gets scanned

Default source/spec formats include:

```text
Python, JavaScript, TypeScript, Go, Java, Kotlin, PHP, Ruby,
C#, Rust, SQL, GraphQL, Markdown, RST, text, JSON, YAML, TOML,
and QScript.
```

Common generated/vendor/secret-bearing paths are excluded by default. Before AI context is assembled, WhatIF also redacts common inline API-key/token/password/Authorization patterns:

```text
.git, .whatif, virtualenvs, node_modules, dist, build, coverage,
.env files, private keys, and obvious secret/credential-named files.
```

This is **not a secret scanner**. Inline redaction is a defensive layer, not a guarantee. With hosted providers, your own include/exclude policy remains the final control. WhatIF also refuses to follow repository symlinks while scanning, reducing the risk of reading files outside the selected repository.

---

## Finding model

Every V2 finding has explicit semantics:

```json
{
  "id": "WHATIF-017",
  "type": "regression",
  "title": "Password reset still assumes email is always present",
  "what_if": "What if ...?",
  "consequence": "...",
  "impact": "high",
  "confidence": 0.91,
  "evidence": [
    {
      "file": "auth/reset.py",
      "line_start": 44,
      "excerpt": "...",
      "relation": "depends on changed user model"
    }
  ],
  "testability": "auto",
  "test_plan": {
    "strategy": "http",
    "method": "POST",
    "path": "/password-reset",
    "expected_status": 200
  }
}
```

### Finding types

- `forgotten_acceptance_criterion`
- `regression`
- `architectural_regression`
- `security`
- `resilience`
- `data_integrity`
- `compatibility`
- `observability`

### Testability

| Value | Meaning |
|---|---|
| `auto` | Enough evidence exists for a constrained validated HTTP/browser pytest probe |
| `semi_auto` | Useful test idea, but a developer must complete or verify the plan |
| `manual` | Human validation is the appropriate mechanism |
| `architectural` | The correct response may be a design change, not merely another test |
| `insufficient_evidence` | WhatIF refuses to fabricate an executable assertion |

That last state is intentional. A meaningless automated test is worse than an explicit unknown.

---

## Generated pytest

WhatIF only auto-generates code from a narrow structured plan.

HTTP plans must satisfy all of the following before code generation:

- supported HTTP method;
- relative path only;
- path is observed in repository/spec/QScript evidence;
- deterministic expected status and/or JSON assertion;
- real repository evidence attached to the scenario.

Browser plans are similarly constrained to observed relative paths, four actions (`goto`, `click`, `fill`, `press`) and three assertion kinds (`visible`, `text`, `url_contains`). Generated execution also validates `WHATIF_BASE_URL` as HTTP(S), and generated `goto` operations cannot use absolute, protocol-relative, `file:`, or `javascript:` destinations.

WhatIF does **not** turn free-form model output into `exec()`, `eval()`, `shell=True`, or arbitrary generated Python. It also verifies AI-cited line/excerpt evidence against the actual repository before allowing an `auto` plan, and deletes stale generated probes when a later analysis produces none.

Run generated tests explicitly:

```bash
WHATIF_BASE_URL=http://localhost:8000 whatif test
```

Forward pytest options:

```bash
whatif test --pytest-arg=-q --pytest-arg=-x
```

---

## CI / release gating

The package includes a GitHub Actions workflow for its own tests/build.

For an application repository, a simple change-risk job can be:

```yaml
- name: WhatIF analysis
  run: whatif analyze . --base "origin/${{ github.base_ref }}" --provider none --fail-on critical
```

With a configured AI provider:

```yaml
- name: WhatIF analysis
  env:
    OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
    WHATIF_ALLOW_HOSTED: "1"
  run: whatif analyze . --provider openai --model "$WHATIF_MODEL" --fail-on critical
```

Then, against an isolated test environment:

```yaml
- name: Execute generated safe probes
  env:
    WHATIF_BASE_URL: http://127.0.0.1:8000
  run: whatif test --pytest-arg=-q
```

Choose your gate deliberately. Failing every PR on a low-confidence AI hypothesis creates alert fatigue and teaches teams to ignore the tool. A sensible initial policy is to report everything, triage high-confidence findings, and only gate on the impact/confidence rules your team has validated in practice.

---

## Commands

```text
whatif analyze [PATH]     recommended V2 analysis command
whatif test [PATH]        explicitly execute generated pytest probes
whatif doctor [PATH]      check Git/provider/test dependencies
whatif init [PATH]        create whatif.toml
whatif scenario QUERY     search a saved report for a hypothesis
whatif scan [PATH]        backward-compatible 0.1.x alias
```

Examples:

```bash
whatif analyze . --provider none
whatif analyze . --provider ollama --model qwen3
whatif analyze . --provider openai --model YOUR_MODEL --base origin/main --allow-hosted
whatif analyze . --provider anthropic --model YOUR_MODEL --fail-on critical --allow-hosted
whatif doctor --provider none
```

---

## Backward compatibility

The old command:

```bash
whatif scan ./ --llm on --timeout 300
```

is accepted as a compatibility path. V2 writes the new report schema and pytest artifacts rather than the old `.logic_map.v1` layout.

See [`MIGRATION.md`](MIGRATION.md).

---

## Known limits

WhatIF is designed for production workflows, but that does not make its hypotheses infallible.

- **AI findings can still be wrong.** Evidence gating reduces hallucination; it does not eliminate reasoning error.
- **Dependency mapping is not a compiler.** Python import analysis is stronger than generic language fallbacks. Dynamic imports, reflection, runtime service discovery, event buses, database coupling, generated code, and cross-repository dependencies can escape the static blast-radius map.
- **No runtime traffic knowledge.** Unless provided in specs/code, WhatIF does not know which endpoint, queue, table, or feature flag is actually exercised in production.
- **Generated tests are probes, not automatically permanent regression tests.** Review valuable tests and move them into the project's owned test suite when appropriate.
- **Browser probes are intentionally conservative.** A UI can be changed through selectors and workflows that static code alone cannot safely infer.
- **Full-scan fallback is noisier.** Give WhatIF a meaningful Git base whenever possible.
- **Hosted AI has a data boundary.** Selected source context leaves the machine when OpenAI, Anthropic, or a remote Ollama endpoint is explicitly enabled. Hosted use requires opt-in.

The correct standard is not "WhatIF found no scenarios, therefore release is safe." The correct standard is "WhatIF exposed additional evidence-grounded questions for the engineering team to decide."

---

## Development

```bash
python -m pip install -e '.[dev]'
ruff check .
python -m pytest
python -m build
```

One-command verification:

```bash
./scripts/verify.sh
```

Architecture details: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)

Security/data-boundary guidance: [`SECURITY.md`](SECURITY.md)

Release history: [`CHANGELOG.md`](CHANGELOG.md)

---

## License

Proprietary. All rights reserved.
