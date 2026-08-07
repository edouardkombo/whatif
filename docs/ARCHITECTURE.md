# WhatIF V2 Architecture

```text
Jira/specs + Git diff + source + tests + optional QScript
                         |
                         v
                  Change anchors
                         |
                         v
             Dependency / blast radius
                         |
              +----------+----------+
              |                     |
              v                     v
      deterministic operators     AI provider
              |                     |
              +----------+----------+
                         v
                Scenario normalizer
                         |
                 evidence validation
                         |
                         v
                  WhatIF report
                         |
                testability gate
                         |
             +-----------+-----------+
             |                       |
             v                       v
       pytest HTTP/browser      review-only finding
```

## Design laws

1. **Evidence before imagination.** A finding must cite repository evidence.
2. **Change-aware, repository-wide.** The changed feature is the anchor; the surrounding codebase is the blast radius.
3. **QScript is evidence, not a dependency.** WhatIF may read `.qscript`; it never requires or emits QScript.
4. **AI reasons; deterministic code maps relationships.** Import/dependency discovery is not delegated to a model.
5. **Generated does not mean trusted.** Test plans pass a structural validator before code generation.
6. **Analysis never executes generated tests.** Execution is a separate explicit command.
7. **Provider boundary is explicit.** Hosted/remote AI requires operator opt-in and is printed before analysis.
8. **Execution boundaries are constrained.** Generated probes stay on HTTP(S) targets and repository-relative routes; output paths cannot escape the repository.
