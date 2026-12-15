# Custom integration tests

Development-only tests using the Home Assistant project's native pytest fixtures. These are separate from the legacy standard-library regression suite until the runtime migration is complete.

Use a disposable environment with a Python version supported by Home Assistant 2026.12.2 and run from the repository root:

```sh
python -m pip install -r integration_tests/requirements.txt
python -m pytest -c integration_tests/pytest.ini integration_tests
```

The initial test target is 2026.12.2; minimum Core compatibility (2026.10.4) remains unverified for the new package. The scaffold has no medication functionality and must not be installed for real reminders. The test suite exercises consent, duplicate setup, reload, unload and fail-closed setup. Native CI is implemented; official Marketplace validations remain subsequent gates; do not infer passing tests from the presence of this directory.

Documentation license: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
