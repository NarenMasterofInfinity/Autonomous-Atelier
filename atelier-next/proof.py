"""Render an isolated spread in Chrome and measure its actual text regions."""

import base64
import json
import os
import subprocess
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageColor
from typing import Literal
from pydantic import Field
from director import BlendedPhoto, Design, Layer, PathLayer, Typeset


class CroppedPhoto(Layer):
    kind: Literal["photo", "second"]
    zoom: float = Field(ge=1, le=2)
    anchorX: float = Field(ge=0, le=100)
    anchorY: float = Field(ge=0, le=100)


class FocusPhoto(CroppedPhoto):
    focusX: float = Field(ge=0, le=100)
    focusY: float = Field(ge=0, le=100)


class CutoutPhoto(FocusPhoto):
    contour: list[tuple[float, float]] = Field(min_length=3, max_length=600)


class ProofDesign(Design):
    layers: list[
        Layer
        | BlendedPhoto
        | PathLayer
        | CutoutPhoto
        | FocusPhoto
        | CroppedPhoto
        | Typeset
    ] = Field(min_length=2, max_length=24)


ROOT = Path(__file__).resolve().parent


def normalize(data):
    layers = []
    for layer in data["layers"]:
        if layer["kind"] == "path" or "runs" in layer:
            layers.append(layer)
        else:
            layers.append(
                dict(
                    color="#000000",
                    font="sans",
                    size=1,
                    align="left",
                    opacity=1,
                    label="",
                )
                | layer
            )
    return ProofDesign.model_validate({**data, "layers": layers}).model_dump()


def lumi(rgb):
    def linear(c):
        v = c / 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    return sum(linear(c) * w for c, w in zip(rgb, (0.2126, 0.7152, 0.0722)))


def score(luminances, color, opacity):
    ink = lumi(ImageColor.getrgb(color))
    ratios = []
    for bg in luminances:
        fg = ink * opacity + bg * (1 - opacity)
        ratios.append((max(bg, fg) + 0.05) / (min(bg, fg) + 0.05))
    return sorted(ratios)[len(ratios) // 10]


def render(scene, title, text, photo, second):
    def image(raw):
        if not raw:
            return None
        with Image.open(BytesIO(raw)) as im:
            mime = Image.MIME[im.format]
        return {
            "name": "Source",
            "url": "data:" + mime + ";base64," + base64.b64encode(raw).decode(),
        }

    data = dict(
        scene=scene,
        title=title,
        page=dict(text=text, img=image(photo), second=image(second)),
    )
    env = {
        k: os.environ[k]
        for k in ("PATH", "HOME", "CHROME_PATH", "LANG", "TMPDIR")
        if k in os.environ
    }
    result = subprocess.run(
        ["node", "render-proof.mjs"],
        cwd=ROOT,
        env=env,
        input=json.dumps(data),
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    )
    result = json.loads(result.stdout)
    bg = Image.open(BytesIO(base64.b64decode(result["background"]))).convert("RGB")
    issues = []
    metrics = []
    for row in result["metrics"]:
        if row.get("display"):
            message = "Check artistic lettering visually for fit and contrast."
            if message not in issues:
                issues.append(message)
            continue
        layer = scene["layers"][row["index"]]
        kind = layer["kind"]
        if "run" in row:
            layer = layer["runs"][row["run"]]
        samples = []
        for x, y, r, b in row["rects"]:
            rect = (
                max(0, int(x)),
                max(0, int(y)),
                min(bg.width, int(r)),
                min(bg.height, int(b)),
            )
            if rect[0] >= rect[2] or rect[1] >= rect[3]:
                continue
            samples.extend(
                lumi(pixel) for pixel in bg.crop(rect).resize((28, 4)).getdata()
            )
        if not samples:
            continue
        ratio = score(samples, layer["color"], layer.get("opacity", 1))
        best = max(
            ("#111111", "#ffffff", layer["color"]), key=lambda c: score(samples, c, 1)
        )
        target = 3 if row["size"] >= 42 else 4.5
        if ratio < target:
            issues.append(f"{kind.capitalize()} contrast is low ({ratio:.1f}×).")
        if row["overflow"]:
            issues.append(f"{kind.capitalize()} overflows its frame.")
        if kind == "body" and row["size"] < 25:
            issues.append("Body copy is small at print scale.")
        metrics.append(
            dict(
                index=row["index"],
                **({"run": row["run"]} if "run" in row else {}),
                kind=kind,
                ratio=round(ratio, 2),
                target=target,
                best=best,
                size=round(row["size"], 1),
                overflow=row["overflow"],
                top=min(rect[1] for rect in row["rects"]) / 10,
                bottom=max(rect[3] for rect in row["rects"]) / 10,
            )
        )
    return dict(scene=scene, preview=result["preview"], metrics=metrics, issues=issues)


def local_revision(before, title, text, photo, second):
    import copy

    scene = copy.deepcopy(before["scene"])
    changes = []
    for row in before["metrics"]:
        layer = scene["layers"][row["index"]]
        kind = layer["kind"]
        if "run" in row:
            layer = layer["runs"][row["run"]]

        if row["ratio"] < row["target"]:
            layer["color"] = row["best"]
            if "opacity" in layer:
                layer["opacity"] = 1
            changes.append("adjusted " + kind + " contrast")
        if row["overflow"]:
            layer["size"] = max(0.7, layer["size"] * 0.9)
            changes.append("reduced overflowing " + kind)
        elif kind == "body" and row["size"] < 25:
            layer["size"] = max(1.85, layer["size"] * 1.1)
            changes.append("enlarged body type")
    summary = (
        " ".join(before["issues"])
        or "No contrast, small body type or text overflow issues detected."
    )
    designs = [before["scene"]]
    checks = [before["metrics"]]
    if changes:
        scene["name"] = scene["name"][:33] + " · Proof"
        scene["reason"] = (", ".join(changes).capitalize() + ".")[:260]
        after = render(scene, title, text, photo, second)

        def penalty(report):
            return sum(
                (10 if x["overflow"] else 0)
                + max(0, x["target"] - x["ratio"])
                + (max(0, 25 - x["size"]) / 10 if x["kind"] == "body" else 0)
                for x in report["metrics"]
            )

        if len(after["metrics"]) == len(before["metrics"]) and penalty(after) < penalty(
            before
        ):
            designs.append(scene)
            checks.append(after["metrics"])
        else:
            summary += " The attempted adjustment didn’t improve the measurements. Original retained."
    return dict(
        model="Local proof",
        designs=designs,
        critique=summary,
        checks=checks,
        input=0,
        output=0,
        estimate=0,
        attempts=[],
    )
