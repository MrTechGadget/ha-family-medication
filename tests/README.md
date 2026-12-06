# Tests

See the [acceptance test plan](acceptance.md), [decision traceability](traceability.md), and [HAOS validation record](haos-validation.md). Reference engine unit tests: run `python -m unittest discover -s tests -v` from the repository root (Python 3.10+). These are not Home Assistant integration tests.

For disposable real Home Assistant and browser testing, see [manual live tests](live-ha.md). This resource-intensive suite is not part of automatic CI.

## Security checks

The existing required YAML and repository validation job now gates merges and Pages publishing on:

- Gitleaks 8.30.1 (immutable amd64 image digest) over all fetched Git history including the checked-out revision, using full-depth checkout, a read-only mount and fully redacted findings. No GitHub Advanced Security license or repository secret is required.
- pip-audit 2.10.1 against the resolved Python CI/docs and live-test environments, including transitive registry dependencies.
- npm audit against the resolved Mermaid CLI dependency graph, failing on any reported severity.

Scanner failures or findings fail the existing required CI job. Investigate findings, rotate any real leaked credentials even if removed from HEAD, and update affected dependencies; do not suppress findings merely to make CI pass. These checks run on PRs, pushes to main, and manual CI runs. No vulnerability finding is automatically fixed or ignored.

The exact pinned ha-testcontainer Git revision is not a registry artifact and is explicitly excluded from the registry audit (its transitive registry dependencies are audited); review that source separately. The Home Assistant container image, browser/OS packages, Actions themselves and scanner bootstrap dependencies are not covered by this dependency gate. Resolved graphs are not retained as lockfiles and subsequent independent installs can resolve different transitives. Image/SBOM scanning and lockfile enforcement remain separate release-assurance tasks. Secret scanning is detection, not proof that no secrets exist or prevention of a push.

## Licensing

- Original executable tests, scripts and test code: **[GPL-3.0-or-later](../LICENSES/GPL-3.0-or-later.txt)**.
- Prose test plans and documentation: **[CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt)**.

Third-party material retains its own license. See [LICENSING.md](../LICENSING.md).
