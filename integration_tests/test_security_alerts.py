# SPDX-License-Identifier: GPL-3.0-or-later
from unittest.mock import patch

from homeassistant.helpers import issue_registry as ir

from custom_components.ha_family_medication.const import DOMAIN
from custom_components.ha_family_medication.security_alerts import ISSUE_ID, report_denied_identity


async def test_security_issue_is_bounded_and_redacted(hass, caplog):
    report_denied_identity(hass, "fictional-user-a")
    report_denied_identity(hass, "fictional-user-b")
    issue = ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_ID)
    assert issue is not None
    assert issue.is_persistent
    assert issue.data is None
    assert issue.translation_placeholders is None
    assert "fictional-user-a" in caplog.text
    assert "fictional-user-b" in caplog.text


async def test_alert_failure_preserves_audit_log(hass, caplog):
    with patch("custom_components.ha_family_medication.security_alerts.ir.async_create_issue",
               side_effect=RuntimeError("synthetic failure")):
        report_denied_identity(hass, "fictional-user")
    assert "fictional-user" in caplog.text
    assert "Unable to create" in caplog.text
