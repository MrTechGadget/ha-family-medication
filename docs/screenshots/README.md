# Live Home Assistant documentation screenshots

Capture from the disposable Home Assistant Core CI instance, not a personal installation or a mock-up. The manual live workflow uploads a complete set named `ha-doc-screenshots-<commit SHA>` for 90 days after successful capture. The manifest contains the actual source commit, Core version, workflow run/attempt, route, viewport, descriptive caption and SHA-256 for every PNG. The screenshot suite is required for success when enabled by the workflow.

## Coverage

| Guide | Files |
| --- | --- |
| Installation | 01-blueprints.png, 02-automation-list.png |
| Configuration | 03-profile-configuration.png, 04-morning-schedule.png, 05a-notifications-escalation.png, 05b-caregiver-security.png, 06-acknowledgment-settings.png |
| User guide | 07-family-status-due.png, 08-family-status-acknowledged.png, 09-history.png, 10-other-dates.png, 11-family-status-mobile.png |

The configuration fixture is staged automatically. Screenshots show the actual imported blueprint and configured automation UI, not an interactive HAOS installation or file-copy wizard. The mobile screenshot is a narrow Chromium viewport, not an iOS Companion notification. Never represent these images as real iOS delivery or Supervisor acceptance evidence.

## Review and retain for future documentation updates

1. Download the screenshot ZIP from a successful [manual workflow run](https://github.com/MrTechGadget/ha-family-medication/actions/workflows/home-assistant-live.yml). Keep the exact run and commit in the manifest; do not use a screenshot from a failed run.
2. Extract locally; visually inspect every PNG for the intended screen, complete readable content, fictional profiles and no credentials, user IDs, private labels or other sensitive content. Do not publish browser login, API tokens, raw runtime state or CI diagnostics.
3. Run `python tools/promote_ha_docs.py /path/to/extracted/screenshots --reviewed` from a clean candidate checkout. It verifies the manifest and all hashes, copies the reviewed PNGs and provenance into this directory, and inserts local relative image references into the installation and user guides.
4. Review the resulting Markdown and image diff, then commit the reviewed images and manifest with the documentation. The static documentation builder includes only the approved, manifest-listed images. Do not embed expiring artifact URLs in published documentation.
5. For future changes to UI or instructions, capture again on the relevant revision, review, and replace the corresponding approved set. Retain the earlier images with their version-specific release docs and Git history. If an image is stale, remove or replace it rather than asserting the old screenshot is current.

## Approved capture — 2026-12-07

The 12-image set from [run 47971391581](https://github.com/MrTechGadget/ha-family-medication/actions/runs/47971391581), source commit `363a7bfa1ffac58e4ee28007396dc0c58af14932`, was visually reviewed. The archive digest and all individual PNG hashes matched. Native device selectors, separate caregiver and security targets, both acknowledgment settings, and the synthetic dashboard views are visible. This is not real iOS delivery or HAOS installation evidence.

## First capture review — 2026-12-06

[Run 47680377474](https://github.com/MrTechGadget/ha-family-medication/actions/runs/47680377474), commit `6d354ad52d440e04814be2b9131a1935ce2c27b9`, Core 2026.10.4, produced 11 PNGs. All file hashes match the manifest. The original artifact was retained for reference; it is not approved for publication as a complete set.

- 03 and 04 were byte-identical; the morning schedule was incompletely framed.
- 05 and 06 did not show all required notification and acknowledgment controls.
- 11 showed card titles and buttons before the asynchronous status templates rendered.
- 01, 02, 03, 07, 08 and 09 showed the intended views. 10 showed the Other dates view with some lower controls clipped.
- The fixture uses enabled synthetic automations, accelerated schedules and two fictional profiles. These screenshots must not be interpreted as recommended defaults or actual HAOS installation steps.

The second live run, [47719474593](https://github.com/MrTechGadget/ha-family-medication/actions/runs/47719474593), passed all application checks but failed screenshot framing for the combined notifications/escalation view. The capture plan now requires 12 images, with separate reminder/escalation and caregiver/security views. The capture logic still requires key rendered content within the viewport, centers configuration fields, and rejects duplicate screenshot hashes. Framing errors report the affected label and geometry. A further run, [47722299214](https://github.com/MrTechGadget/ha-family-medication/actions/runs/47722299214), passed all application checks but the escalation-delay label ended at y=1398.77 in a 1350-pixel viewport. Configuration framing now measures the required field group, centers its midpoint, grows the viewport as needed up to 3000 pixels, and rechecks after layout. Focused captures crop the actual rendered view and record the crop rectangle in the manifest. The next run, [47724563733](https://github.com/MrTechGadget/ha-family-medication/actions/runs/47724563733), passed all functional checks and both notification captures but failed acknowledgment framing because the preferred bottom margin was approximately six pixels short, even though both labels were fully inside the viewport. Preferred margins are now best-effort: the measured required field bounds must fit on all four edges, but the capture may proceed with reduced padding. If a required field cannot fit, the capture still fails; duplicate and integrity checks remain mandatory. Repeat the live capture and visually review the new set before promotion. Do not substitute fabricated screenshots.

Original project documentation: [CC-BY-SA-4.0](../../LICENSES/CC-BY-SA-4.0.txt). Home Assistant UI imagery depicts third-party software; its original elements retain applicable upstream rights.

## Approved capture — 2026-12-15

The complete 12-image set from [run 49686358648](https://github.com/MrTechGadget/ha-family-medication/actions/runs/49686358648), commit `a2bcfaf949f638a5a1ef0b250bf5efdc9ff56fa2`, Core 2026.10.4, passed live tests and screenshot validation. The downloaded ZIP SHA-256 and all PNG hashes matched; all views were visually reviewed. Eight images changed and four were byte-identical. These screenshots depict the original blueprint, not the replacement custom integration, real iOS delivery or an actual HAOS installation.

The promoted manifest and the eight changed PNGs are present in the documentation branch; the four unchanged PNGs retain their verified hashes. Standard CI must complete on the promoted revision before merging.
