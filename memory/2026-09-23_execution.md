# Original-program execution delivery

Runner defaults to fail-closed Bubblewrap: separate namespaces, cleared environment,
read-only copied SUT/test/harness, writable output and tmp only, resource/time/output
limits, process-group cleanup, source hash checks before and after. SlipCover 1.1.0
uses original relative line and branch coordinates. Failure/skip/xfail/unstable
coverage cannot enter accepted-suite metrics. Final metrics require fresh stable
whole-suite replay. Trusted-process backend is explicitly unsafe diagnostic-only.

Verification: 20 integration tests under actual Bubblewrap, including line/branch
universe, syntax/import/collection/runtime/assertion, strict XPASS, no tests, skipped,
network and credential isolation, source write prevention, child timeout cleanup and
suite instability. Scoped Ruff and mypy pass. Original references remain unchanged.

Limits: no cgroup aggregate resource control; no guarantee against a deliberately
malicious test forging in-process measurement. Real Python fixtures prove the tested
isolation policy, not arbitrary hostile-code security. See docs/execution.md.

This delivers the runner portion of M1. Pure aggregation and full end-to-end gate
remain separate checks. Next: engine integration and audited result reporting.
