# Release gates

No production release is approved. A software-only candidate for fictional-data testing is distinct from a validated release. ESPHome and physical hardware are deferred until the software phase is complete.

## Proposed candidate: v0.1.0-rc.1

Software only, fictional data only. Version is provisional until the maintainer approves publication. The tested baseline is commit `44eb25d3c13b57e86a371a478f677610cdbf4582`: [standard CI](https://github.com/MrTechGadget/ha-family-medication/actions/runs/47676015852) and [manual live Core integration](https://github.com/MrTechGadget/ha-family-medication/actions/runs/47676057007) passed. This is not evidence for a later candidate commit. See [live tests](../tests/live-ha.md) for scope.

Build from the approved exact commit in a reviewed checkout, not a mutable branch name:

```bash
python3 tools/build_release_candidate.py rc-output --version v0.1.0-rc.1 --commit "$(git rev-parse HEAD)"
(cd rc-output && sha256sum -c SHA256SUMS)
```

The ZIP contains tracked source, documentation, and license texts, not local generated profiles or runtime data. The manifest binds the archive to the full commit and marks it synthetic-only and not production validated. Verify archive and manifest checksums, extract to a new directory, generate the local test bundle using the installation guide, and retain version-matched static documentation. Publish as a GitHub prerelease only after the candidate checks pass; do not imply production approval. Checksums verify integrity, not authenticity independently of the trusted release channel.

## Before software candidate deployment

- [ ] All four required CI checks pass on the exact candidate commit.
- [ ] Installation, configuration, user guide, troubleshooting and rollback procedures complete and reviewed against source; capture and visually review native CI interface screenshots, retain the approved manifest and images with the candidate documentation.
- [ ] Offline bundle generation and integrity verified; no existing configuration overwritten.
- [ ] Software scope, version, license notices, dependency review, artifact checksums and release notes complete.
- [ ] Documentation links and strict site build checked; known limitations and unverified HAOS behaviors listed.
- [ ] Owner approves the fictional-data test window and verifies a usable backup.

## Before validated software release

- [ ] Applicable software decisions and [acceptance tests](../tests/acceptance.md) executed on HAOS 2026.10.x with fictional data; station-specific portions explicitly deferred.
- [ ] Native Companion action count, context identity, critical permissions, scheduling, notification failure behavior and dashboard rendering verified.
- [ ] Authorization limitations are explicitly accepted by the owner; direct-call detection, attribution, and caregiver alerts pass on HAOS; replay, freshness, failure and privacy negative tests pass; no false confirmation. Do not claim direct transport prevention.
- [ ] Shared archive path/lock, retention, restart, schedule cutover and backup restore demonstrated.
- [ ] Per-period escalation configuration matches D04.
- [ ] Installation and troubleshooting tested by a fresh installer; rollback demonstrated.
- [ ] Unresolved software risks reviewed and owner explicitly approves release.

## Phase two — hardware release (deferred)

- [ ] Station-specific decision tests, ESPHome integration, disconnect/freshness behavior and physical acknowledgment verified.
- [ ] Hardware sources, BOM, electrical checks, enclosure and assembly guidance complete.

Record evidence, versions and unresolved risks. A passing unit suite alone is not release approval. See [HAOS validation](../tests/haos-validation.md).

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
