# Changelog

## 2.0.0 - 2026-08-07

### Changed
- Repositioned WhatIF as an adversarial requirements **and regression** engine.
- Replaced project-specific consequence heuristics with generic change-impact and failure operators.
- Added Git-aware changed-file discovery and repository blast-radius mapping.
- Added optional `.qscript` reading as coverage evidence without depending on QScript.
- Added swappable Ollama, OpenAI, Anthropic, and no-AI providers.
- Added strict scenario schemas, evidence requirements, AI-evidence grounding, confidence, impact, and testability gates.
- Added inline secret redaction before AI context assembly, symlink-safe scanning, hosted-provider opt-in, output-path confinement, and stale-generated-test cleanup.
- Added pytest generation for validated HTTP and browser probes with HTTP(S)/relative-navigation runtime guards.
- Added `whatif analyze`, `whatif test`, `whatif doctor`, and backward-compatible `whatif scan`.
- Added CI workflow, verification script, security guidance, architecture documentation, and migration notes.

### Removed
- Removed assumptions tied to the original `ai_email_agent` domain such as HANDOFF, pricing-band, restyling, and hard-coded filename semantics.
