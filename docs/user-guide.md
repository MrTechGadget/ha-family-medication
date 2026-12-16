# Family user guide

**Scope: original blueprint preview (Core 2026.10.4).** This guide and its screenshots do not describe the replacement native integration. See [native integration progress and testing](custom-integration-migration.md) for its capabilities and limitations.

**Synthetic test only; native device behavior is awaiting release-candidate validation.** The software records a user's acknowledgment of a scheduled occurrence. It does not verify ingestion, prescribe medications or advise whether to take a missed dose.

## Family status

Each profile shows morning, afternoon and evening for the current local calendar date, including the scheduled time before the early acknowledgment window opens. Yesterday's acknowledgment never substitutes for today's status. An unresolved earlier occurrence appears separately with its original date and remains active until the normal rollover or an eligible action. A past scheduled time with no trusted record is Not initialized, not a fabricated missed event. A disabled or not-yet-initialized period may have no status. Scheduled means not yet due; Due means an occurrence is awaiting acknowledgment; Snoozed means temporarily deferred; Waiting for arrival means deferred until arrival or timeout. Acknowledged, Skipped and Missed are distinct recorded states. An unresolved prior occurrence is marked missed when the next enabled occurrence becomes due. Unavailable means current status could not be verified; do not interpret it as acknowledgment.

<!-- ha-screenshots:family-status:start -->

![Family status with two fictional profiles before acknowledgment](screenshots/07-family-status-due.png)

![Narrow viewport of the native family status dashboard](screenshots/11-family-status-mobile.png)

<!-- ha-screenshots:family-status:end -->

## Phone reminders

Use the actionable Companion notification for the intended fictional occurrence. Select Acknowledge test to record acknowledgment, Mark test skipped to record a skip, or Snooze 15/30/60 min to defer. Arrival choices depend on configured destinations and known location; arrival or the 120-minute default fallback resumes reminders. A newer occurrence supersedes unresolved older reminders. Native iOS action visibility is not yet verified, so some actions may not appear as intended.

The default repeat interval is 15 minutes, and a configured early window allows eligible future occurrences to be explicitly selected. Critical alerts require iOS permission and the blueprint preference; actual delivery, Focus and mute behavior require testing. Do not assume notification delivery is guaranteed.

## Parent and caregiver actions

When enabled, escalation is issued once per unresolved occurrence after the configured deadline, independently of snooze. A mapped caregiver can confirm the exact occurrence using the parent action. Parent skip alerts and resolution alerts are enabled by default when recipients are configured. The native HA user ID determines authorization; a recipient device alone does not establish permission. Escalation issuance is recorded before dispatch, so delivery failure or a crash can lose an alert.

## Dashboard acknowledgment and undo

In Family status, find the person's current dated schedule. Tap **Acknowledge morning**, **Acknowledge afternoon**, or **Acknowledge evening**. No phone confirmation, JSON or extra dialog is required. To correct an acknowledgment, tap the matching **Undo** button. The button refers to today in Home Assistant's local timezone at the time of the tap, not a cached date on an old browser screen. Refresh if the displayed date is stale.

For an eligible previous-day occurrence or a tomorrow occurrence within the early window, use the explicitly labeled Other dates view. The dated available-actions list shows which occurrences are eligible. An action never guesses between multiple candidates; unavailable, stale, ambiguous or ineligible selections are rejected. The native script captures the exact occurrence and generation from the fresh sensor, and the coordinator validates authorization and eligibility before committing. Verify the updated status; a tap itself does not prove acceptance. History records the final action as dashboard.

Use Undo acknowledgment within the configured window (15 minutes by default) if an acknowledgment was recorded incorrectly. A new occurrence or an expired window can invalidate the action. Undo preserves the previous record and may resume the original reminder. Do not attempt to correct history by acknowledging a different occurrence.

<!-- ha-screenshots:dashboard-actions:start -->

![Acknowledged morning occurrence and dashboard action buttons](screenshots/08-family-status-acknowledged.png)

![Explicit earlier and tomorrow action choices](screenshots/10-other-dates.png)

<!-- ha-screenshots:dashboard-actions:end -->

## History

History shows up to ten recent relevant events per person, with scheduled and recorded local times and channel. The private JSONL archive retains a 90-day window by recorded time. Undo and escalation are separate events; skipped and missed are not equivalent. The channel does not identify the individual caregiver; actor IDs remain private in the archive. History unavailable is not the same as no recorded events. The preview does not offer full archive editing or a clinical adherence report.

<!-- ha-screenshots:history:start -->

![Native history view with recorded synthetic events](screenshots/09-history.png)

<!-- ha-screenshots:history:end -->

## Privacy and safety

Use only fictional data during testing. Optional labels are hidden by default, but opting in can expose them in notifications, on a locked device or in HA configuration and traces. Other trusted HA users may see sensor attributes. See [privacy](privacy.md) and [troubleshooting](troubleshooting.md).

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
