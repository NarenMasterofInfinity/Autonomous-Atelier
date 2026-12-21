"""Optional local, pinned 2x FSRCNN worker. Run from an environment with OpenCV contrib."""

import sys
from pathlib import Path
from io import BytesIO
import cv2
import numpy as np
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from editorial_studio.photos.pipeline import configuration, OpenCVUpscaler
from editorial_studio.settings import ROOT


def enhance(raw):
    cfg = configuration()
    with Image.open(BytesIO(raw)) as src:
        if (
            src.width * src.height * 4 > cfg["restoration"]["max_output_pixels"]
            or "A" in src.getbands()
        ):
            return raw
        bgr = cv2.cvtColor(
            np.asarray(ImageOps.exif_transpose(src).convert("RGB")), cv2.COLOR_RGB2BGR
        )
    engine = OpenCVUpscaler(ROOT / cfg["upscaler"]["path"], cfg["upscaler"]["sha256"])
    enhanced = engine.upscale(bgr)
    return cv2.imencode(".jpg", enhanced, [cv2.IMWRITE_JPEG_QUALITY, 96])[1].tobytes()


if __name__ == "__main__":
    sys.stdout.buffer.write(enhance(sys.stdin.buffer.read()))
