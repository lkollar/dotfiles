# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///

import json
import os
import stat
from pathlib import Path
from tempfile import NamedTemporaryFile


def read_settings(path):
    try:
        with path.open("rb") as settings:
            return settings.read(), stat.S_IMODE(os.fstat(settings.fileno()).st_mode)
    except FileNotFoundError:
        return None, 0o600


def merge_preferences(settings, preferences):
    # Preserve unlisted keys, including those inside extension settings.
    for key, value in preferences.items():
        if isinstance(value, dict) and isinstance(settings.get(key), dict):
            merge_preferences(settings[key], value)
        else:
            settings[key] = value


def sync_settings(path, preferences):
    if not isinstance(preferences, dict):
        raise ValueError("Expected a JSON object in pi-preferences.json")
    if {"deviceId", "lastChangelogVersion"} & preferences.keys():
        raise ValueError("Keep deviceId and lastChangelogVersion local")

    path = path.resolve()
    original, mode = read_settings(path)
    settings = json.loads(original) if original is not None else {}
    if not isinstance(settings, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    before = json.dumps(settings)
    merge_preferences(settings, preferences)
    if json.dumps(settings) == before:
        return False

    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = NamedTemporaryFile(dir=path.parent, prefix=".settings-", delete=False)
    try:
        with temporary:
            temporary.write(json.dumps(settings, indent=2, ensure_ascii=False).encode())
            os.fchmod(temporary.fileno(), mode)
        if read_settings(path) != (original, mode):
            raise RuntimeError(f"{path} changed during sync. Run the sync again.")
        os.replace(temporary.name, path)
    finally:
        Path(temporary.name).unlink(missing_ok=True)
    return True


if __name__ == "__main__":
    preferences_path = Path(__file__).with_name("pi-preferences.json")
    agent_dir = Path(os.environ.get("PI_CODING_AGENT_DIR") or Path.home() / ".pi/agent").expanduser()
    try:
        preferences = json.loads(preferences_path.read_bytes())
        if sync_settings(agent_dir / "settings.json", preferences):
            print("Synced Pi preferences")
    except (OSError, RuntimeError, ValueError) as error:
        raise SystemExit(f"pi-config-sync: {error}") from error
