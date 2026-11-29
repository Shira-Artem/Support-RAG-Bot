# Publication of local manual-test fixes — 2026-11-29

The owner explicitly authorized committing and pushing the local fixes to the
GitHub main branches of both repositories. This is code publication for the
current foundation, not production deployment or answer-quality acceptance.

## Scope

- RAG: collect product context for error diagnosis rather than echo a vendor's
  symptom without confirmed applicability; matching regression tests; manual
  test reports, roadmap/journal, and the existing local HTTPS supervisor source.
- CRM: continued AI consultations after handoff, compact topic controls,
  customer-facing source formatting, current-turn Telegram replies, visible
  full-menu return from bot/Mini App, tests and release notes.
- The separate old CRM checkout's seven UI/timeline changes are preserved as
  an unapplied archive patch in CRM main. A reverse-apply check against that
  original checkout passed. They are not allowed to replace the current tested
  pilot without reconciliation. The old checkout remains untouched.
- Eight changed/untracked code/test/script files in the old RAG API checkout
  match the current main checkout byte-for-byte. Earlier changes are already
  published or included here; duplicate commits from the old branch are avoided.
- Private env files, credentials, databases, logs, runtime state and nested local
  worktrees are excluded. The `.worktrees/` directory is now explicitly ignored.
  Committed report JSON contains synthetic tests/nonsecret health evidence.

## Verification

- CRM profile:215 passed,17 subtests passed;5 focused MySQL regressions passed.
- RAG profile excluding previously diagnosed ProgressLedger/six-turn group:
  104 passed,4 xfailed,12 deselected. The prior full-profile ten baseline failures
  remain documented; exclusions do not count as repaired or passing tests.
- JavaScript syntax and Git whitespace checks pass. Unified-diff archive context
  lines require a leading space; the archive alone has `-text -whitespace`
  attributes to retain its exact bytes. Application files use normal checks.
- Prepared files were scanned against configured secret values, Telegram token
  patterns and session-credential patterns: no findings. The first overly broad
  token pattern matched a synthetic ticket identifier; the corrected Telegram
  secret-length check and exact configured-secret scan were clean.
- No runtime processes were restarted for publication; the current manual pilot
  keeps its state. Source identity receipts from the preceding reload remain
  evidence of loaded code, independent of later documentation commit hashes.

CRM fixes are committed as860ae55 and archive validation asca748ac. RAG code and
evidence are committed as4c6d23c. Both main pushes completed successfully; fresh
fetch and ls-remote independently confirmed these remote heads. A documentation
follow-up records this verified publication without changing runtime code.

Remaining limitations: factual usefulness, known RAG/MySQL baseline failures,
supplier OFD HTTP400, temporary HTTPS domain rotation, owner mobile UX acceptance,
real staff/MAX and production target remain open. Foundation IN PROGRESS;
production NO-GO. Next step after verifying both remote heads is owner manual
acceptance of menu return and continued dialogue across the two interfaces.
