# Family Medication notification transport

This local component routes structured synthetic Companion App notifications using registered mobile_app device IDs selected in the blueprint. It depends on Home Assistant mobile_app and is staged and enabled by the preview bundle. Restart Core after installation. It does not access medication state or history; direct authenticated user calls are rejected. Notification delivery and the underlying Home Assistant authorization boundary require independent validation. Never use the synthetic preview for real medication.

Component code: GPL-3.0-or-later. Documentation: CC-BY-SA-4.0.
