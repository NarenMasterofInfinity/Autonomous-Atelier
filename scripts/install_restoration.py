"""Install the pinned small Real-ESRGAN general-scene restoration weights."""

import hashlib
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth"
SHA256 = "8dc7edb9ac80ccdc30c3a5dca6616509367f05fbc184ad95b731f05bece96292"


def main():
    target = ROOT / "data/models/realesr-general-x4v3.pth"
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == SHA256:
        print("Small restoration model already installed and verified.")
        return
    with urlopen(URL, timeout=60) as response:
        data = response.read(20_000_001)
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Downloaded model does not match the pinned official weights")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".download")
    temporary.write_bytes(data)
    temporary.replace(target)
    print(f"Installed and verified {target.name}: {len(data):,} bytes")


if __name__ == "__main__":
    main()
