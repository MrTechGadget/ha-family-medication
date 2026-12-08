# SPDX-License-Identifier: GPL-3.0-or-later
"""Stage a disabled synthetic HA preview bundle; never modify a live configuration."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import tempfile
from dashboard_preview import dashboard
from reconcile_package import native_shell_package
from sensor_package import package
from sensor_projection import profile_id

SOURCE = Path(__file__).resolve().parent
BLUEPRINT = Path('blueprints/automation/ha_family_medication/medication_reminder.yaml')
MODULES = ('archive_lock.py', 'command_policy.py', 'freshness.py', 'history_archive.py',
           'profile_store.py', 'reconcile_bridge.py', 'recovery_reference.py',
           'runtime_coordinator.py', 'schedule_reference.py', 'sensor_projection.py',
           'state_engine.py', 'transition_journal.py', 'security_audit.py')


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def build(output, profiles, zone=None, trusted_start=None, *, now=None):
    profiles = list(profiles)
    if not 1 <= len(profiles) <= 5 or len(set(profiles)) != len(profiles):
        raise ValueError('Provide one to five distinct profile IDs')
    for profile in profiles:
        profile_id(profile)
    # Staging is platform-independent. Core resolves and validates the actual
    # Home Assistant timezone at runtime; None selects automatic discovery.
    if zone is not None and (not isinstance(zone, str) or not zone or len(zone) > 128):
        raise ValueError('Invalid optional legacy timezone')
    if not isinstance(trusted_start, str):
        raise ValueError('A trusted initial timestamp is required')
    start = datetime.fromisoformat(trusted_start)
    now = now or datetime.now(timezone.utc)
    if start.utcoffset() is None or now.utcoffset() is None or not timedelta(0) <= now - start <= timedelta(days=7):
        raise ValueError('Trusted start must be timezone-aware and within the last seven days')
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError('Choose a new staging directory')
    # Never write directly into an existing HA config directory.
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.fm-preview-', dir=output.parent) as tmp:
        stage = Path(tmp) / 'bundle'
        config = stage / 'config'
        tools = config / 'medication_tools'
        tools.mkdir(parents=True)
        for name in MODULES:
            shutil.copyfile(SOURCE / name, tools / name)
        (config / BLUEPRINT).parent.mkdir(parents=True)
        shutil.copyfile(SOURCE / BLUEPRINT, config / BLUEPRINT)
        shutil.copytree(SOURCE / 'custom_components' / 'family_medication_notify',
                        config / 'custom_components' / 'family_medication_notify')
        shared = native_shell_package()
        shared['family_medication_notify'] = {}
        shared['template'] = [entry for profile in profiles for entry in package(profile)['template']]
        write_json(config / 'packages' / 'family_medication_preview.yaml', shared)
        for profile in profiles:
            write_json(tools / (profile + '.local.json'), dict(
                schema_version=1, synthetic_only=True, timezone=zone,
                periods={'morning': ['08:00', '08:00'], 'evening': ['20:00', '20:00']},
                trusted_start=start.isoformat(), early_minutes=60))
        write_json(stage / 'dashboard.yaml', dashboard(profiles))
        write_json(stage / 'manifest.json', dict(schema_version=1, synthetic_only=True,
                   profiles=profiles, timezone=zone, trusted_start=start.isoformat(),
                   files=sorted(str(p.relative_to(stage)) for p in stage.rglob('*') if p.is_file())))
        (stage / 'INSTALL.txt').write_text(
            'SYNTHETIC TEST ONLY. Do not deploy until the software release candidate is ready.\n'
            'Copy config contents only after checking for conflicts and backing up HA.\n'
            'Enable packages using your existing HA configuration, not by replacing it.\n'
            'Create one disabled blueprint automation per profile; match profile IDs and test targets.\n'
            'Create a dedicated dashboard and paste dashboard.yaml into its raw editor.\n'
            'Check actual sensor IDs. Do not install competing legacy preview packages.\n'
            'No station, firmware, live state or existing HA configuration is included.\n',
            encoding='utf-8')
        # Exclusive directory reservation prevents overwriting an existing bundle.
        output.mkdir()
        try:
            for child in stage.iterdir():
                child.rename(output / child.name)
        except Exception:
            shutil.rmtree(output)
            raise
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output')
    parser.add_argument('--profiles', nargs='+', required=True)
    parser.add_argument('--timezone', help='Optional legacy explicit timezone; default uses Home Assistant automatically')
    parser.add_argument('--trusted-start', required=True)
    args = parser.parse_args()
    build(args.output, args.profiles, args.timezone, args.trusted_start)
