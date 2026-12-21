"""Plan a short publication and its editable spread scenes in one director pass."""

import json
from theme import Theme, GUIDE, apply_theme
import re
from typing import Literal

from pydantic import Field
from director import Contract, Design, GEOMETRY, MODEL, EFFORT, preview, invoke


class Frame(Contract):
    role: str = Field(min_length=1, max_length=42)
    heading: str = Field(min_length=1, max_length=60)
    purpose: str = Field(min_length=1, max_length=180)
    blocks: list[int]
    photos: list[int] = Field(max_length=2)
    scene: Design


class Storyboard(Contract):
    theme: Theme
    concept: str = Field(min_length=1, max_length=65)
    direction: str = Field(min_length=1, max_length=320)
    spreads: list[Frame] = Field(min_length=1, max_length=8)


Writing = Literal["original", "polish", "create"]


class WrittenFrame(Frame):
    text: str = Field(max_length=500)


class WrittenBook(Storyboard):
    spreads: list[WrittenFrame] = Field(min_length=1, max_length=8)


def editorial(prompt, writing):
    if writing == "original":
        return (
            prompt
            + " Use exactly one body when blocks are nonempty and none otherwise. The renderer inserts the assigned blocks verbatim. Use the author's words for display headings."
        )
    task = (
        "Polish the author's prose. Retain meaning, specifics, point of view and voice. Tighten repetition and improve rhythm. Do not expand sparse notes into new scenes. If there are no notes, write brief visual captions."
        if writing == "polish"
        else "Turn even a fragment or photos alone into a compact original photo essay. Look closely at each source photo. Let one observed detail on a page lead into the next. Give the reader a fresh insight rather than describing everything visible. Write with specificity, tension and restraint. A fragment can inspire several spreads. Prefer one short line or 1–3 spare sentences per spread. A silent image is welcome where earned. When given only a short note without photos, you may develop it across multiple beats."
    )
    return (
        prompt
        + """
EDITORIAL DIRECTION: """
        + task
        + """
Write the final publication copy in each 'text' field BEFORE laying it out. The blocks list tracks source notes, not the copy to print. Each input index still appears once in order. A spread with no assigned blocks may have original text. Use one body layer exactly when text is nonempty. A written spread can stand alone without blocks or photos. Give a title if input title is Untitled. Keep a supplied title. Do not echo headings in the body. Preserve the language and concrete facts supplied. Do not invent identities, locations, dates, attributed speech or personal memories. Metaphor is welcome. Avoid slogans, generic emotional conclusions and filler. Never take story details from design references. Make at least one substantive passage. Keep the closing line sharp.
"""
    )


def source_blocks(story):
    blocks = []
    for p in re.split(r"\n\s*\n", story.strip()):
        p = p.strip()
        while len(p) > 460:
            cut = max(p.rfind(". ", 220, 460) + 1, p.rfind(" ", 220, 460))
            if cut <= 0:
                cut = 460
            blocks.append(p[:cut])
            p = p[cut:].lstrip()
        if p:
            blocks.append(p)
    return blocks


def concept_name(name):
    # The provider can stop at the exact schema limit in the middle of a word.
    if len(name) == 65 and name[-1].isalnum():
        return (
            name.split(" — ", 1)[0]
            if " — " in name
            else name.rsplit(" ", 1)[0][:63] + "…"
        )
    return name


def assemble(result, blocks, count, title, writing="original"):
    raw = next(
        c["text"]
        for o in result["output"]
        for c in o.get("content", [])
        if c["type"] == "output_text"
    )
    plan = (Storyboard if writing == "original" else WrittenBook).model_validate_json(
        raw
    )
    frames = plan.spreads
    if [n for frame in frames for n in frame.blocks] != list(range(len(blocks))):
        raise ValueError("Missing, repeated or reordered source text")
    if sorted(n for frame in frames for n in frame.photos) != list(range(count)):
        raise ValueError("Photo allocation must cover the collection once")
    if writing == "original" or title != "Untitled":
        frames[0].heading = title
    if writing != "original" and not any(f.text.strip() for f in frames):
        raise ValueError("No written passages")
    spreads = []
    for frame in frames:
        if (
            not frame.photos
            and not frame.blocks
            and not getattr(frame, "text", "").strip()
        ):
            raise ValueError("Empty spread")
        text = "\n\n".join(blocks[n] for n in frame.blocks)
        if writing != "original":
            text = frame.text.strip()
        kinds = [l.kind for l in frame.scene.layers]
        if (
            kinds.count("title") != 1
            or kinds.count("body") != int(bool(text))
            or ("photo" in kinds) != bool(frame.photos)
            or ("second" in kinds) != (len(frame.photos) == 2)
        ):
            raise ValueError("Unbound source layer")
        if len(text) > 500:
            raise ValueError("Too much copy for this spread")
        spread = {**frame.model_dump(), "text": text}
        spread["scene"] = apply_theme(
            spread["scene"], plan.theme, heading=frame.heading, opening=not spreads
        )
        spreads.append(spread)
    return {
        "publication": True,
        "theme": plan.theme.model_dump(),
        "writing": writing,
        "concept": concept_name(plan.concept),
        "direction": plan.direction,
        "spreads": spreads,
    }


PROMPT = (
    """You are the creative director of an independent premium photo book. Return ONE complete, coherent, ready-to-print storyboard with executable artwork on every spread. Name the concept in two to five words and describe your chosen palette, type pairing and recurring motif in one concise direction. Plan narrative roles, then design every spread to express the same identity. Create meaningful visual rhythm with distinct compositions and a decisive closing image. Use the actual content, not generic placeholders. Give the opener the book title. For later headings choose short evocative phrases from the copy. No invented facts, credits, IDs, captions, dates or filler.
All block and photo indices start at ZERO. Assign every block ONCE in original order. Assign EVERY source photo ONCE to the most relevant spread. No more than two photos or 500 body characters per spread. Never create an empty spread. Choose the length to suit the material, generally one spread per narrative beat. Use a short role and explain each spread's purpose plainly. For each spread, title renders its heading. Use photo for photos[0], second for photos[1], and omit absent photo layers. Preserve subjects and avoid cutting faces. Favor large, expressive, deliberate typography. Make a photographic sequence. Let the first photograph fill the entire canvas behind monumental lettering with the subject clear of the crease. Use zoom and anchors to move a centered subject away from the fold. Keep a single-word title together in one run. Use a title run with art when a silhouette or curve can interact with the subject. For portraits use the whole height with the face on one page and dissolve the edge into paper under the words. Vary framing across the sequence. Let the final image breathe. Use BlendedPhoto with a directional fade wherever contrast needs it. Never cover a photo with an opaque text panel. Avoid arbitrary stripes, lines, badges and frames. Three layers can be enough. Compose the passage in a quiet area 33–40% wide and 26–34% tall. Leave room for a larger opening sentence and breathing space. Use a consistent reading face and ragged right edge. First photo_count images are source photos in index order, remaining images are for inspiration only. """
    + GUIDE
    + GEOMETRY
)


def plan_book(key, book, refs, read_photo, writing="original"):
    blocks = source_blocks(book["story"])
    photos = book["photos"]
    title = book["title"].strip() or "Untitled"
    if not blocks and not photos:
        raise ValueError("Add a story or photos first.")
    if len(photos) > 16 or len(blocks) > 16 or sum(map(len, blocks)) > 3600:
        raise ValueError(
            "This short-book planner supports up to 16 photos, 16 text blocks and 3,600 characters."
        )
    source = {
        "title": title,
        "blocks": [{"index": i, "text": b} for i, b in enumerate(blocks)],
        "photo_count": len(photos),
        "reference_count": len(refs),
    }
    content = [{"type": "input_text", "text": json.dumps(source)}]
    content.extend(preview(read_photo(p["url"])) for p in photos)
    content.extend(preview(image) for image in refs)
    request = {
        "model": MODEL,
        "store": False,
        "max_output_tokens": 10000,
        "reasoning": {"effort": EFFORT},
        "instructions": editorial(PROMPT, writing),
        "input": [{"role": "user", "content": content}],
        "text": {
            "format": {
                "type": "json_schema",
                "name": "storyboard",
                "strict": True,
                "schema": (
                    Storyboard if writing == "original" else WrittenBook
                ).model_json_schema(),
            }
        },
    }
    return invoke(
        key,
        request,
        lambda result: assemble(result, blocks, len(photos), title, writing),
        book=True,
    )
