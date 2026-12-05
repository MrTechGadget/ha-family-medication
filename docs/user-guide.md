# Family user guide

**Synthetic test only; native device behavior is awaiting release-candidate validation.** The software records a user's acknowledgment of a scheduled occurrence. It does not verify ingestion, prescribe medications or advise whether to take a missed dose.

## Family status

Each profile shows morning, afternoon and evening for the current local calendar date, including the scheduled time before the early acknowledgment window opens. Yesterday's acknowledgment never substitutes for today's status. An unresolved earlier occurrence appears separately with its original date and remains active until the normal rollover or an eligible action. A past scheduled time with no trusted record is Not initialized, not a fabricated missed event. A disabled or not-yet-initialized period may have no status. Scheduled means not yet due; Due means an occurrence is awaiting acknowledgment; Snoozed means temporarily deferred; Waiting for arrival means deferred until arrival or timeout. Acknowledged, Skipped and Missed are distinct recorded states. An unresolved prior occurrence is marked missed when the next enabled occurrence becomes due. Unavailable means current status could not be verified; do not interpret it as acknowledgment.

## Phone reminders

Use the actionable Companion notification for the intended fictional occurrence. Select Acknowledge test to record acknowledgment, Mark test skipped to record a skip, or Snooze 15/30/60 min to defer. Arrival choices depend on configured destinations and known location; arrival or the 120-minute default fallback resumes reminders. A newer occurrence supersedes unresolved older reminders. Native iOS action visibility is not yet verified, so some actions may not appear as intended.

The default repeat interval is 15 minutes, and a configured early window allows eligible future occurrences to be explicitly selected. Critical alerts require iOS permission and the blueprint preference; actual delivery, Focus and mute behavior require testing. Do not assume notification delivery is guaranteed.

## Parent and caregiver actions

When enabled, escalation is issued once per unresolved occurrence after the configured deadline, independently of snooze. A mapped caregiver can confirm the exact occurrence using the parent action. Parent skip alerts and resolution alerts are enabled by default when recipients are configured. The native HA user ID determines authorization; a recipient device alone does not establish permission. Escalation issuance is recorded before dispatch, so delivery failure or a crash can lose an alert.

## Dashboard review and undo

In Review, select the relevant person's period. Confirm the request; the request alone changes no acknowledgment state. A fresh phone confirmation identifies the scheduled date/time and operation. If multiple occurrences of the same period are eligible (for example yesterday's pending morning and today's early morning), a separate dated confirmation is issued for each; only the explicitly selected action changes its occurrence. Check the occurrence and confirm there. A caregiver request may notify all configured parent targets; any authorized mapped user may confirm. History identifies this final action as phone.

To act entirely within the dashboard, use the advanced exact-selection fallback in Family status: copy the displayed JSON for the exact dated occurrence into the command script with the matching profile ID. If the dialog lacks fields, use Developer Tools → Actions → script.family_medication_dashboard_command with profile and selection (JSON string). This is an advanced option, not the routine workflow. Exact occurrence and generation validation reject stale/replayed commands.

Use Undo acknowledgment within the configured window (15 minutes by default) if an acknowledgment was recorded incorrectly. A new occurrence or an expired window can invalidate the action. Undo preserves the previous record and may resume the original reminder. Do not attempt to correct history by acknowledging a different occurrence.

## History

History shows up to ten recent relevant events per person, with scheduled and recorded local times and channel. The private JSONL archive retains a 90-day window by recorded time. Undo and escalation are separate events; skipped and missed are not equivalent. The channel does not identify the individual caregiver; actor IDs remain private in the archive. History unavailable is not the same as no recorded events. The preview does not offer full archive editing or a clinical adherence report.

## Privacy and safety

Use only fictional data during testing. Optional labels are hidden by default, but opting in can expose them in notifications, on a locked device or in HA configuration and traces. Other trusted HA users may see sensor attributes. See [privacy](privacy.md) and [troubleshooting](troubleshooting.md).

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
