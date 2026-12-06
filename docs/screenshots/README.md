# Live Home Assistant documentation screenshots

Capture from the disposable Home Assistant Core CI instance, not a personal installation or a mock-up. The manual live workflow uploads a complete set named `ha-doc-screenshots-<commit SHA>` for 90 days after successful capture. The manifest contains the actual source commit, Core version, workflow run/attempt, route, viewport, descriptive caption and SHA-256 for every PNG. The screenshot suite is required for success when enabled by the workflow.

## Coverage

| Guide | Files |
| --- | --- |
| Installation | 01-blueprints.png, 02-automation-list.png |
| Configuration | 03-profile-configuration.png, 04-morning-schedule.png, 05-notifications-escalation.png, 06-acknowledgment-settings.png |
| User guide | 07-family-status-due.png, 08-family-status-acknowledged.png, 09-history.png, 10-other-dates.png, 11-family-status-mobile.png |

The configuration fixture is staged automatically. Screenshots show the actual imported blueprint and configured automation UI, not an interactive HAOS installation or file-copy wizard. The mobile screenshot is a narrow Chromium viewport, not an iOS Companion notification. Never represent these images as real iOS delivery or Supervisor acceptance evidence.

## Review and retain for future documentation updates

1. Download the screenshot ZIP from a successful [manual workflow run](https://github.com/MrTechGadget/ha-family-medication/actions/workflows/home-assistant-live.yml). Keep the exact run and commit in the manifest; do not use a screenshot from a failed run.
2. Extract locally; visually inspect every PNG for the intended screen, complete readable content, fictional profiles and no credentials, user IDs, private labels or other sensitive content. Do not publish browser login, API tokens, raw runtime state or CI diagnostics.
3. Run `python tools/promote_ha_docs.py /path/to/extracted/screenshots --reviewed` from a clean candidate checkout. It verifies the manifest and all hashes, copies the reviewed PNGs and provenance into this directory, and inserts local relative image references into the installation and user guides.
4. Review the resulting Markdown and image diff, then commit the reviewed images and manifest with the documentation. The static documentation builder includes only the approved, manifest-listed images. Do not embed expiring artifact URLs in published documentation.
5. For future changes to UI or instructions, capture again on the relevant revision, review, and replace the corresponding approved set. Retain the earlier images with their version-specific release docs and Git history. If an image is stale, remove or replace it rather than asserting the old screenshot is current.

No reviewed screenshots are present until the first successful capture and promotion. Do not substitute fabricated screenshots.

Original project documentation: [CC-BY-SA-4.0](../../LICENSES/CC-BY-SA-4.0.txt). Home Assistant UI imagery depicts third-party software; its original elements retain applicable upstream rights.
