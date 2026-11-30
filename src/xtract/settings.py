"""The saved setup: form types with their fields, and the Unsiloed API key.

Kept in one JSON file in the user's app data folder, readable only by them.
"""
import json
import os
import sys
from pathlib import Path

DEFAULTS = Path(__file__).parent / "defaults" / "k1.json"


def _folder():
    if "XTRACT_HOME" in os.environ:  # lets tests keep away from the real settings
        return Path(os.environ["XTRACT_HOME"])
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "xtract"
    if sys.platform == "win32":
        return Path(os.environ["APPDATA"]) / "xtract"
    return Path.home() / ".config" / "xtract"


FOLDER = _folder()
FILE = FOLDER / "settings.json"


def default_form_types():
    return json.loads(DEFAULTS.read_text())


def load():
    s = json.loads(FILE.read_text()) if FILE.exists() else {"api_key": "", "form_types": default_form_types()}
    s.setdefault("practice", not s["api_key"])  # with no key saved, the app starts in practice mode
    return s


def save(settings):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(settings, indent=2))
    FILE.chmod(0o600)
