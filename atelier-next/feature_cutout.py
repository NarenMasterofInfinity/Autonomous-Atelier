"""Separate process for the optional local MobileSAM installation."""

import json, sys
from pathlib import Path
from io import BytesIO
from PIL import Image, ImageOps
import numpy as np
import cv2
import torch
from mobile_sam import sam_model_registry, SamPredictor


def outline(predictor, raw, points, depth=False):
    with Image.open(BytesIO(raw)) as im:
        image = np.asarray(ImageOps.exif_transpose(im).convert("RGB"))
    h, w = image.shape[:2]
    predictor.set_image(image)
    group = np.zeros((h, w), dtype=np.uint8)
    for pt in points:
        x, y = [
            min(size - 1, round(pt[key] * size / 100))
            for key, size in [("x", w), ("y", h)]
        ]
        masks, _, _ = predictor.predict(
            point_coords=np.array([[x, y]]),
            point_labels=np.ones(1),
            multimask_output=True,
        )
        body = masks[-1]
        if not body[y, x] or body.mean() > 0.84:
            return []
        group |= body.astype(np.uint8)
    group = cv2.morphologyEx(
        group, cv2.MORPH_CLOSE, np.ones((max(3, h // 60),) * 2, np.uint8)
    )
    contours, _ = cv2.findContours(group, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return []
    c = max(contours, key=cv2.contourArea)
    if cv2.contourArea(c) < (0.025 if depth else 0.28) * w * h or any(
        cv2.pointPolygonTest(c, (pt["x"] * w / 100, pt["y"] * h / 100), False) < 0
        for pt in points
    ):
        return []
    poly = cv2.approxPolyDP(c, w * 0.0016, True)
    return [
        [round(100 * x / (w - 1), 2), round(100 * y / (h - 1), 2)]
        for (x, y), in poly.tolist()
    ]


if __name__ == "__main__":
    torch.set_num_threads(4)
    model = sam_model_registry["vit_t"](
        checkpoint=str(
            Path(__file__).resolve().parents[1] / "data/models/mobile_sam.pt"
        )
    ).eval()
    predictor = SamPredictor(model)
    for line in sys.stdin.buffer:
        import base64

        req = json.loads(line)
        print(
            json.dumps(
                outline(
                    predictor,
                    base64.b64decode(req["photo"]),
                    req["faces"],
                    req.get("depth", False),
                )
            )
        )
