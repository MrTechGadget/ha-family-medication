# Release gates

No production release is approved yet.

- [ ] All required CI checks pass on release commit.
- [ ] All D01–D25 runtime acceptance tests executed on HAOS 2026.10.x with synthetic data.
- [ ] Authorization, replay, freshness, failure and privacy negative tests pass.
- [ ] Archive path/lock unified; restart and backup restore demonstrated.
- [ ] Per-period escalation configuration matches D04.
- [ ] iOS and ESPHome integration verified; no false confirmation on failure.
- [ ] Installation, configuration, user guide and troubleshooting tested by a fresh installer.
- [ ] Hardware sources, BOM and electrical checks complete for hardware release.
- [ ] License notices, dependency review, artifact checksums and release notes complete.
- [ ] Documentation links and diagrams checked; MkDocs site publication planned separately (D26).

Record evidence, versions and unresolved risks. A passing unit suite alone is not release approval.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
