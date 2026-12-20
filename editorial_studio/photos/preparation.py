"""Placement-driven local restoration, with pinned weights and retained originals."""

import hashlib
import importlib.util
import math
from functools import lru_cache
from io import BytesIO

import cv2
import numpy as np
from PIL import Image

from editorial_studio.content.ledger import digest
from editorial_studio.photos.models import PreparedImage
from editorial_studio.photos.pipeline import OpenCVUpscaler, configuration, png
from editorial_studio.settings import ROOT
from editorial_studio.telemetry.tools import tool_span


@lru_cache(maxsize=2)
def restoration_model(path, sha256, threads):
    """Weight-compatible compact residual VGG; no BasicSR runtime dependency.

    Architecture/weights: xinntao/Real-ESRGAN, SRVGGNetCompact, 32 layers.
    Provenance and download instructions live in scripts/install_restoration.py.
    """
    import torch
    from torch import nn

    if hashlib.sha256(path.read_bytes()).hexdigest() != sha256:
        raise ValueError("Restoration model hash mismatch")
    torch.set_num_threads(threads)

    class Compact(nn.Module):
        def __init__(self):
            super().__init__()
            layers = [nn.Conv2d(3, 64, 3, padding=1), nn.PReLU(64)]
            for _ in range(32):
                layers.extend([nn.Conv2d(64, 64, 3, padding=1), nn.PReLU(64)])
            layers.append(nn.Conv2d(64, 48, 3, padding=1))
            self.body = nn.ModuleList(layers)
            self.upsampler = nn.PixelShuffle(4)

        def forward(self, source):
            result = source
            for layer in self.body:
                result = layer(result)
            return self.upsampler(result) + torch.nn.functional.interpolate(
                source, scale_factor=4, mode="nearest"
            )

    model = Compact()
    weights = torch.load(path, map_location="cpu", weights_only=True)
    model.load_state_dict(weights.get("params_ema", weights.get("params", weights)))
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return model.to(device).eval(), device


def restore(rgb, cfg):
    import torch

    model, device = restoration_model(ROOT / cfg["path"], cfg["sha256"], cfg["threads"])
    height, width = rgb.shape[:2]
    result = np.empty((height * 4, width * 4, 3), dtype=np.uint8)
    tile, pad = cfg["tile_size"], cfg["tile_padding"]
    with torch.inference_mode():
        for y in range(0, height, tile):
            for x in range(0, width, tile):
                x0, y0 = max(0, x - pad), max(0, y - pad)
                x1, y1 = min(width, x + tile + pad), min(height, y + tile + pad)
                patch = torch.from_numpy(rgb[y0:y1, x0:x1].copy()).permute(2, 0, 1)
                output = model(patch.unsqueeze(0).to(device=device, dtype=torch.float32) / 255)
                output = output[0].clamp(0, 1).permute(1, 2, 0).cpu().numpy()
                output = (output * 255).round().astype(np.uint8)
                h, w = min(tile, height - y), min(tile, width - x)
                result[y * 4 : (y + h) * 4, x * 4 : (x + w) * 4] = output[
                    (y - y0) * 4 : (y - y0 + h) * 4,
                    (x - x0) * 4 : (x - x0 + w) * 4,
                ]
    return result


def prepare_image(store, context, source_asset_id, *, scale=2, backend="auto"):
    """Enhance a story asset once; source and output quality remain distinguishable."""
    cfg = configuration()
    restoration = cfg["restoration"]
    use_real = (
        backend != "fsrcnn"
        and (ROOT / restoration["path"]).exists()
        and importlib.util.find_spec("torch") is not None
    )
    # This network computes x4 internally even for x2 output. Budget that
    # intermediate too; FSRCNN is the small CPU fallback for larger sources.
    source_data = store.read_blob(context.project_id, source_asset_id)
    source = Image.open(BytesIO(source_data))
    if source.width * source.height * 16 > restoration["max_output_pixels"]:
        use_real = False
    model_cfg = restoration if use_real else cfg["upscaler"]
    name = restoration["backend"] if use_real else "opencv_fsrcnn"
    scale = 4 if scale > 2 else 2
    key = digest(f"{context.project_id}:{source_asset_id}:{name}:{model_cfg['sha256']}:{scale}:v1")
    old = store.get("prepared_image", key, PreparedImage)
    if old:
        if old.project_id != context.project_id:
            raise PermissionError("Prepared image outside project")
        store.read_blob(context.project_id, old.output_asset_id)
        return old
    if source.width * source.height * scale * scale > restoration["max_output_pixels"]:
        raise ValueError("Restoration exceeds output memory budget")
    rgb = np.asarray(source.convert("RGB"))
    with tool_span(store, context, "prepare_image_superresolution", source_asset_id) as tool:
        if use_real:
            enhanced = Image.fromarray(restore(rgb, restoration))
            if scale == 2:
                enhanced = enhanced.resize(
                    (source.width * 2, source.height * 2), Image.Resampling.LANCZOS
                )
        else:
            engine = OpenCVUpscaler(ROOT / model_cfg["path"], model_cfg["sha256"])
            output = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
            for _ in range(int(math.log2(scale))):
                output = engine.upscale(output)
            enhanced = Image.fromarray(cv2.cvtColor(output, cv2.COLOR_BGR2RGB))
        down = np.asarray(enhanced.resize(source.size, Image.Resampling.LANCZOS)).astype(float)
        error = float(np.mean(np.abs(down - rgb.astype(float))) / 255)
        findings = (
            []
            if error < 0.12
            else [
                "Restoration changes source structure excessively; prefer a smaller original placement."
            ]
        )
        if "A" in source.getbands():
            enhanced.putalpha(
                source.getchannel("A").resize(enhanced.size, Image.Resampling.LANCZOS)
            )
        asset = store.put_blob(context.project_id, png(enhanced), "image/png")
        record = PreparedImage(
            id=key,
            project_id=context.project_id,
            source_asset_id=source_asset_id,
            output_asset_id=asset.id,
            backend=name,
            model_sha256=model_cfg["sha256"],
            scale=scale,
            width_px=enhanced.width,
            height_px=enhanced.height,
            comparison_error=error,
            usable=not findings,
            findings=findings,
        )
        store.put_records(("prepared_image", key, context.project_id, record))
        tool.output_asset_ids.extend([asset.id, store.json_blob(context.project_id, record).id])
        return record
