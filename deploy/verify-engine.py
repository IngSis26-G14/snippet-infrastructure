"""Check the discovery response against the version approved for this release."""
import json
import os
import re
import sys

expected = os.environ.get("EXPECTED_ENGINE_VERSION", "")
if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.-]+)?", expected):
    sys.exit("Set EXPECTED_ENGINE_VERSION to the approved engine release")
if "--check-setting" not in sys.argv:
    try:
        response = json.load(sys.stdin)
    except ValueError:
        sys.exit("Invalid engine discovery JSON")
    if not isinstance(response, dict) or response.get("engineVersion") != expected:
        sys.exit("Discovered engine does not match approved version")
