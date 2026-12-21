"""One art-direction pass over the actual printed sequence."""

from copy import deepcopy
from theme import apply_theme
import json
import subprocess
from pydantic import Field
from director import Contract, Design, DesignFailure, GEOMETRY
from exploration import bind, parsed, send


class Change(Contract):
    spread: int = Field(ge=0, le=7)
    scene: Design


class PrintEdit(Contract):
    assessment: str = Field(min_length=1, max_length=300)
    changes: list[Change] = Field(max_length=8)


BRIEF = (
    """You are the final art director and typographer. Each numbered record is followed by the ACTUAL rendered proof of that spread. Return complete revised scenes only where needed. Keep the words, assigned photographs and reading order. Study the sequence as a whole. Keep successful decisions. Be ambitious where the design looks generic.
1. Integrate photographs. Make the light and contours govern the placement of words. Eliminate detached photo rectangles, filler lines and panels. Favor immersive images with a directional fade into the paper where needed. Keep faces and focal points clear of type and the fold. Retain successful crops.
2. Give the opening real presence. A short title can span most of the spread, 22–36% size in a frame 45–55% tall. Let it interact with a subject through negative space, a silhouette or a purposeful curve. Aim for expressive editorial lettering. Vary the scale and placement across the book. Preserve excellent existing titles. Keep a single-word title together in ONE run. Set it as one continuous word in a large expressive face. Use optical spacing. Never isolate a letter from the rest of the word. Compose with negative space around the subject. Let one interior heading respond to a contour using an art run with a gently curved baseline or expressive scale contrast between whole phrases. Avoid rigidly identical heading styles.
3. Art direct the body copy itself. Look for text that feels like a small caption or an undifferentiated block. For a passage with a natural pause use ONE body layer with two runs. Highlight a complete opening sentence, question or closing thought in a larger serif (size 2.8–3.6, leading 1.1–1.2, tracking -0.015), paired with a quieter sans reading voice (size 1.95–2.25, leading 1.35–1.46, weight 400–480). Vary emphasis with meaning. Pick a restrained accent sampled from the image when contrast permits. Keep the lines together with a shared alignment or a deliberate indent. Count take by whitespace carefully. A single short sentence can stand alone as a generous literary line. Avoid breaking a phrase arbitrarily. Allow ~4.5% canvas height per sans line and ~6% per large serif line. Leave 2–3% space between the actual lines of the two voices. Text starts at the TOP of its frame. A frame can be much taller than the text. Estimate the actual number of lines to keep adjacent sentences close. Aim for a unified, legible page with compelling rhythm at reading size.
Keep the supplied theme throughout. Its heading, lead and reading families override any example above. Vary composition within that family. Carry the palette through the page turn. Each record has its own photo_count and the same underlying sources as its proof. Do not rewrite the copy. """
    + GEOMETRY
)


def finish_print(key, book, plan, read_photo, render):
    frames = plan["spreads"]

    def proof(frame, scene):
        photos = [read_photo(book["photos"][i]["url"]) for i in frame["photos"]]
        return render(
            scene, frame["heading"], frame["text"], *(photos + [None, None])[:2]
        )

    content = []
    original = []
    try:
        for i, frame in enumerate(frames):
            p = proof(frame, frame["scene"])
            original.append(p)
            data = dict(
                spread=i,
                theme=plan.get("theme"),
                heading=frame["heading"],
                body=frame["text"],
                photo_count=len(frame["photos"]),
                scene=frame["scene"],
                issues=p["issues"],
            )
            content.extend(
                [
                    dict(type="input_text", text=json.dumps(data)),
                    dict(
                        type="input_image",
                        detail="high",
                        image_url="data:image/jpeg;base64," + p["preview"],
                    ),
                ]
            )
        result = send(
            key,
            content,
            BRIEF,
            PrintEdit,
            min(12000, 1000 + 1550 * len(frames)),
            lambda raw: parsed(raw, PrintEdit).model_dump(),
        )
    except (DesignFailure, subprocess.SubprocessError, OSError, ValueError) as exc:
        attempts = getattr(exc, "attempts", [])
        result = dict(
            attempts=attempts,
            changes=[],
            assessment="Print review unavailable. Showing the initial design.",
        )
    spreads = list(frames)
    edited = []
    for change in result["changes"]:
        i = change["spread"]
        if i >= len(frames) or i in edited:
            continue
        try:
            scene = bind(Design.model_validate(change["scene"]), frames[i])
            scene = apply_theme(
                scene, plan.get("theme"), heading=frames[i]["heading"], opening=i == 0
            )
            revised = proof(frames[i], scene)
            tighter = space_passage(scene, revised["metrics"])
            if tighter:
                candidate = proof(frames[i], tighter)
                if problems(candidate) <= problems(revised):
                    scene, revised = tighter, candidate
        except (subprocess.SubprocessError, OSError, ValueError):
            continue
        if problems(revised) > problems(original[i]):
            continue
        spreads[i] = {**frames[i], "scene": scene}
        edited.append(i)
    attempts = plan["attempts"] + result["attempts"]
    return {
        **plan,
        "spreads": spreads,
        "attempts": attempts,
        "printReview": dict(assessment=result["assessment"], edited=edited),
        **{
            k: sum(a.get(k, 0) for a in attempts)
            for k in ("input", "output", "estimate")
        },
    }


def problems(proof):
    return sum(
        m["overflow"]
        or m["ratio"] < m["target"]
        or (m["kind"] == "body" and m["size"] < 25)
        for m in proof["metrics"]
    )


def space_passage(scene, metrics):
    """Optically separate stacked lead and text using their printed line extents."""
    rows = [m for m in metrics if m.get("kind") == "body" and "run" in m]
    if len(rows) != 2 or rows[0]["index"] != rows[1]["index"]:
        return None
    index = rows[0]["index"]
    a, b = scene["layers"][index]["runs"][:2]
    if (
        a["turn"] != "flat"
        or b["turn"] != "flat"
        or b["y"] <= a["y"]
        or abs(a["x"] - b["x"]) > 6
    ):
        return None
    gap = rows[1]["top"] - rows[0]["bottom"]
    if 1.5 <= gap <= 5:
        return None
    y = round(b["y"] + 2.6 - gap, 2)
    if y <= a["y"] or y + b["h"] > 100:
        return None
    adjusted = deepcopy(scene)
    adjusted["layers"][index]["runs"][1]["y"] = y
    return adjusted
