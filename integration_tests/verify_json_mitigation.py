# SPDX-License-Identifier: GPL-3.0-or-later
"""Fail closed unless the reviewed Home Assistant JSON mitigation is active."""
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

EXPIRY = "2027-05-31"
EXPECTED = {
    "homeassistant": "2026.12.2",
    "orjson": "3.13.0",
    "meteorjson": "3.13.0",
    "meteorjson-orjson": "0.1.0",
}


def verify():
    if datetime.now(timezone.utc).date().isoformat() >= EXPIRY:
        raise RuntimeError("JSON mitigation review expired")
    for package, expected in EXPECTED.items():
        if metadata.version(package) != expected:
            raise RuntimeError(f"Review JSON mitigation for changed {package} version")

    # Import legacy name FIRST, without manually installing or repairing the hook.
    import orjson
    import meteorjson

    for name in ("loads", "dumps", "JSONDecodeError", "JSONEncodeError"):
        if getattr(orjson, name) is not getattr(meteorjson, name):
            raise RuntimeError(f"Legacy JSON API {name} is not redirected")
    # Verify that the patched native implementation is supplied by the expected
    # distribution, rather than an unrelated module with matching attributes.
    origin = Path(meteorjson.__file__).resolve()
    dist = metadata.distribution("meteorjson")
    owned = {Path(dist.locate_file(f)).resolve() for f in dist.files or ()}
    if origin not in owned:
        raise RuntimeError("Unexpected meteorjson module origin")
    import importlib
    native = importlib.import_module(meteorjson.loads.__module__)
    if Path(native.__file__).resolve() not in owned:
        raise RuntimeError("Unexpected meteorjson native implementation")
    if orjson.loads(orjson.dumps({"verified": True})) != {"verified": True}:
        raise RuntimeError("JSON compatibility check failed")
    print("Verified patched JSON implementation and compatibility hook")


if __name__ == "__main__":
    verify()
