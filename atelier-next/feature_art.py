"""Commission small original vector illustrations for landscape group portraits."""

import json
import os
import subprocess
from pathlib import Path
from typing import Literal
from pydantic import Field
from director import Contract, PathLayer, preview
from exploration import parsed, send
from feature import Percent, vector


class Face(Contract):
    x: Percent
    y: Percent


class Mark(Contract):
    d: str = Field(max_length=580)
    pigment: Literal["ink", "secondary", "accent", "ivory"]
    stroke: float = Field(ge=0, le=8)


class Drawing(Contract):
    photo: int
    idea: str = Field(max_length=120)
    faces: list[Face] = Field(max_length=12)
    marks: list[Mark] = Field(max_length=7)


class Artwork(Contract):
    drawings: list[Drawing] = Field(max_length=3)


PROMPT = """Illustrate a photographic book. For each supplied original, give one point exactly on the nose or cheek of EVERY person in the main group, including partially hidden friends, excluding background passersby. Coordinates x,y are percentages of the whole original from upper left. These points select the people for foreground cutouts. If no group, leave both lists empty.
Invent a bespoke graphic for each cutout, continuing the book motif. Draw bold custom vector artwork BEHIND the people. Canvas is a single portrait page (100 x 100 units, physical ratio 3:4), x runs left to right even on the right page. People fill the middle, from y=27 to y=78. Make the top third sing. Consider a curling crest exploding into droplets, a looping slide, tapered speed marks, something original that grows out of the specific image and story. Vary rhythm and composition between the two. Use 4-7 paths per scene in the provided palette. No words or letters. Absolute SVG path d with explicit M L Q C Z for EVERY segment, no implicit repetitions. Use 0 stroke for solid closed fills, otherwise stroke width in page units. Go off the page for bleed. A striped sweeping curve will be added locally along the bottom of the people. Return a short idea sentence for each."""


def commission(key, book, direction, read):
    f = direction["feature"]
    beats = [b for b in f["beats"] if b["role"] in ("gathering", "closing", "pause")][
        :3
    ]
    if not beats:
        return None
    content = [
        dict(
            type="input_text",
            text=json.dumps(
                {k: f[k] for k in ("motif", "ink", "ivory", "secondary", "accent")}
            ),
        )
    ]
    for b in beats:
        content.extend(
            [
                dict(type="input_text", text=json.dumps(b)),
                preview(read(book["photos"][b["photo"]]["url"])),
            ]
        )

    def parse(raw):
        drawings = parsed(raw, Artwork).drawings
        if [d.photo for d in drawings] != [b["photo"] for b in beats]:
            raise ValueError("Drawing order")
        for drawing in drawings:
            for m in drawing.marks:
                m.d = PathLayer.model_validate(vector(m.d, f[m.pigment], m.stroke)).d
        return dict(drawings=[d.model_dump() for d in drawings])

    return send(key, content, PROMPT, Artwork, 3500, parse)


def attach(book, direction, art, read):
    import base64

    for k in ("input", "output", "estimate", "attempts"):
        direction[k] = direction[k] + art[k]
    drawings = [d for d in art["drawings"] if len(d["faces"]) >= 2 and d["marks"]]
    if not drawings:
        return
    data = "".join(
        json.dumps(
            dict(
                photo=base64.b64encode(
                    read(book["photos"][d["photo"]]["url"])
                ).decode(),
                faces=d["faces"],
            )
        )
        + "\n"
        for d in drawings
    )
    output = subprocess.run(
        [
            os.environ["ATELIER_PHOTO_PYTHON"],
            str(Path(__file__).with_name("feature_cutout.py")),
        ],
        input=data,
        text=True,
        capture_output=True,
        check=True,
        timeout=100,
    )
    for drawing, line in zip(drawings, output.stdout.splitlines(), strict=True):
        contour = json.loads(line)
        if 3 <= len(contour) <= 600:
            direction.setdefault("portraits", {})[str(drawing["photo"])] = dict(
                drawing, contour=contour
            )
