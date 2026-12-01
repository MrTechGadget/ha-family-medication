# Contributing

Pre-alpha project. Use issues for proposals and feature branches with pull requests for changes. Keep examples synthetic; never include personal health information, real locations, credentials or identifying logs. Include test cases for state transitions and failure modes. Contributions must be compatible with the applicable component license in [LICENSING.md](LICENSING.md). By submitting a contribution you agree to license it under that component’s license; identify any third-party material and its license.

When adding a component directory, include a README identifying the applicable SPDX license identifiers and linking to the license texts. Distinguish software or hardware design sources from standalone prose documentation, and preserve third-party license notices.

## Continuous integration

Run `python -m unittest discover -s tests -v` and the [static repository checks](tools/README.md) before opening a PR. CI runs Python 3.10, 3.13 and 3.14, plus YAML and repository validation. Checks are not evidence of live HAOS compatibility. Keep PRs unmerged until checks pass. The owner has configured a ruleset for main; require the three Python matrix checks and YAML and repository validation. Do not bypass failed or pending checks. The workflow has no deployment credentials or write permissions. Secret scanning, full HA schema validation and ESPHome compilation are follow-up work.

## Documentation governance

Every change to functionality, configuration, public interfaces or security controls must update relevant documentation and tests in the same PR. Record new approved decisions, update traceability and changelog, and distinguish reference tests from live integration evidence. Markdown remains canonical; D26 plans MkDocs Material on GitHub Pages. Never publish real household data. See [security policy](SECURITY.md).

## Native-first review (D27)

Favor built-in Home Assistant and ESPHome capabilities, reliable operation, maintainability and easy installation. Justify each custom runtime component by an approved functional requirement that native features cannot reasonably satisfy. Avoid new services, secrets, dependencies and enterprise-style security infrastructure for the trusted household deployment. Preserve regression tests for correctness and recovery. See [D27](docs/decisions.md) and [simplification review](docs/simplification-review.md).
