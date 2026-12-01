# Contributing

Planning-stage project. Use issues for proposals and pull requests for changes once published. Keep examples synthetic; never include personal health information, real locations, credentials or identifying logs. Include test cases for state transitions and failure modes. Contributions must be compatible with the applicable component license in [LICENSING.md](LICENSING.md). By submitting a contribution you agree to license it under that component’s license; identify any third-party material and its license.

When adding a component directory, include a README identifying the applicable SPDX license identifiers and linking to the license texts. Distinguish software or hardware design sources from standalone prose documentation, and preserve third-party license notices.

## Continuous integration

Run `python -m unittest discover -s tests -v` and the [static repository checks](tools/README.md) before opening a PR. CI runs Python 3.10, 3.13 and 3.14, plus YAML and repository validation. Checks are not evidence of live HAOS compatibility. Keep PRs unmerged until checks pass. Configure required checks in GitHub rulesets after the workflow is established. The workflow has no deployment credentials or write permissions. Secret scanning, full HA schema validation and ESPHome compilation are follow-up work.
