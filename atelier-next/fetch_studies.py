"""Restore the optional local design study cache from the original publisher previews."""

import hashlib
import json
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent


def restore():
    dest = ROOT.parent / "data/references"
    dest.mkdir(exist_ok=True, parents=True)
    failed = []
    with httpx.Client(timeout=20) as client:
        for key, study in json.loads((ROOT / "study-sources.json").read_text()).items():
            target = dest / (key + ".jpg")
            try:
                if target.exists():
                    data = target.read_bytes()
                else:
                    data = client.get(study["url"]).raise_for_status().content
                if hashlib.sha256(data).hexdigest() != study["sha256"]:
                    raise ValueError("Preview changed")
                if not target.exists():
                    target.write_bytes(data)
            except (OSError, httpx.HTTPError, ValueError):
                failed.append(key)
    if failed:
        raise SystemExit("Unavailable or changed previews: " + ", ".join(failed))


if __name__ == "__main__":
    restore()
