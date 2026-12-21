"""Type roles survive layout generation, proof review and recomposition."""

from copy import deepcopy
from typing import Literal, Annotated
from pydantic import Field, model_validator
from director import Contract


class Theme(Contract):
    heading: Literal["sans", "serif", "poster"]
    lead: Literal["sans", "serif"]
    reading: Literal["sans", "serif"]
    palette: list[Annotated[str, Field(pattern="^#[0-9a-fA-F]{6}$")]] = Field(
        min_length=2, max_length=5
    )

    @model_validator(mode="after")
    def pair(self):
        if self.heading == "poster":
            self.lead = self.reading
        return self


GUIDE = """ Choose one publication theme before composing. Set heading, lead and reading typefaces to suit the material. Available faces: serif (DM Serif Display), sans (DM Sans), poster (Anton). Use at most two families across these roles. Keep the heading family through the last page. Keep articles with their following words in split headings. Create variety through scale, tracking, line breaks, alignment, curves and placement. Reserve drawn lettering for a deliberate cover mark. Use the lead face for the largest phrase in a split passage, reading for continuous text. Palette is 2–5 #RRGGBB colors sampled from this material for backgrounds, text and accents. Carry those colors through the sequence, adapting contrast where necessary. Describe the visual motif in the direction, without restating font names."""


def apply_theme(scene, theme, *, heading="", opening=False):
    if not theme:
        return scene
    theme = Theme.model_validate(theme)
    result = deepcopy(scene)
    for layer in result["layers"]:
        kind = layer["kind"]
        if kind not in ("title", "body", "label"):
            continue
        runs = layer.get("runs", [layer])
        # Keep an initial English article with its phrase when the model
        # stacks it alone above a similar, wider line in the same column.
        if (
            kind == "title"
            and len(runs) > 1
            and len(heading.split()) > 1
            and heading.split()[0].casefold() in {"the", "a", "an"}
        ):
            a, b = runs[:2]
            if (
                a["take"] == 1
                and a["turn"] == b["turn"] == "flat"
                and abs(a["x"] - b["x"]) <= 2
                and b["w"] >= a["w"]
                and 0 < b["y"] - a["y"] <= a["h"] + 5
                and 0.75 <= a["size"] / b["size"] <= 1.25
                and not a.get("art")
            ):
                runs.pop(0)
                b["take"] = min(500, b["take"] + 1)
        largest = max(runs, key=lambda r: r["size"])
        for r in runs:
            if kind == "title":
                r["font"] = theme.heading
                if not opening and r.get("art"):
                    r["art"]["drawn"] = False
            elif (
                kind == "body"
                and len(runs) > 1
                and r is largest
                and largest["size"] >= 1.15 * min(a["size"] for a in runs)
            ):
                r["font"] = theme.lead
            else:
                r["font"] = theme.reading
    return result


def theme_from_scenes(scenes):
    """Use the opening's dominant lettering when a direction has no explicit theme."""

    def frames(kind):
        for scene in scenes:
            for layer in scene["layers"]:
                if layer["kind"] == kind:
                    yield layer.get("runs", [layer])

    heading = max(next(frames("title")), key=lambda r: r["size"])["font"]
    bodies = list(frames("body"))
    reading = min(bodies[0], key=lambda r: r["size"])["font"] if bodies else "sans"
    if reading == "poster":
        reading = "sans"
    lead = next(
        (
            max(group, key=lambda r: r["size"])["font"]
            for group in bodies
            if len(group) > 1
        ),
        "serif" if heading == "serif" else reading,
    )
    palette = list(
        dict.fromkeys(
            [s["paper"] for s in scenes]
            + [
                r["color"]
                for kind in ("title", "body")
                for group in frames(kind)
                for r in group
            ]
        )
    )
    if len(palette) < 2:
        palette.append("#ffffff" if palette[0].lower() != "#ffffff" else "#000000")
    return Theme(
        heading=heading,
        reading=reading,
        lead=lead if lead != "poster" else reading,
        palette=palette[:5],
    ).model_dump()
