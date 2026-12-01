# Development tools

Run from the repository root:

```sh
python -m pip install -r tools/requirements-ci.txt
python tools/validate_repository.py
```

These checks validate repository conventions and a subset of blueprint structure, not the complete Home Assistant runtime schema. No live family data is needed.

Code and configuration: [GPL-3.0-or-later](../LICENSES/GPL-3.0-or-later.txt). Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
