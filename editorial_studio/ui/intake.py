"""Validate and preview story drafts before they enter the durable job queue."""

import base64
import hashlib
from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from editorial_studio.photos.models import PhotoInput, StoryInput
from editorial_studio.photos.pipeline import configuration, png

MAX_IMAGE_BYTES = 25 * 1024 * 1024
MAX_TOTAL_BYTES = 100 * 1024 * 1024
MAX_TEXT_BYTES = 2 * 1024 * 1024


@dataclass(frozen=True)
class DraftImage:
    name: str
    raw: bytes
    digest: str
    width: int
    height: int
    thumbnail: bytes


def inspect_uploads(files):
    """Reject the batch before any persistent writes; keep exact uploaded bytes."""
    errors, images, seen = [], [], set()
    if len(files) > 20:
        return [], ["Choose at most 20 supporting images for one story."]
    if sum(len(raw) for _, raw in files) > MAX_TOTAL_BYTES:
        return [], ["The images total more than 100 MB. Upload smaller files."]
    pixel_limit = configuration()["max_image_pixels"]
    for name, raw in files:
        if len(raw) > MAX_IMAGE_BYTES:
            errors.append(f"{name}: use an image smaller than 25 MB.")
            continue
        digest = hashlib.sha256(raw).hexdigest()
        if digest in seen:
            errors.append(f"{name}: this image is uploaded twice. Remove the duplicate.")
            continue
        seen.add(digest)
        try:
            with Image.open(BytesIO(raw)) as source:
                if source.format not in {"PNG", "JPEG", "WEBP"}:
                    raise ValueError("Use PNG, JPEG or WebP.")
                if source.width * source.height > pixel_limit:
                    raise ValueError(f"Use an image with at most {pixel_limit:,} pixels.")
                source.verify()
            with Image.open(BytesIO(raw)) as source:
                preview = ImageOps.exif_transpose(source).convert("RGB")
                width, height = preview.size
                preview.thumbnail((720, 480))
                images.append(DraftImage(name, raw, digest, width, height, png(preview)))
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
            detail = str(error) if isinstance(error, ValueError) else "The image cannot be decoded."
            errors.append(f"{name}: {detail}")
    return images, errors


def import_body(raw):
    if len(raw) > MAX_TEXT_BYTES:
        raise ValueError("The text file must be smaller than 2 MB.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError("Save the text file as UTF-8, then upload it again.") from error
    if not text.strip():
        raise ValueError("The text file is empty.")
    return text


def story_from_draft(draft, images, credits=None):
    credits = credits or {}
    metadata = {
        image.digest: credits.get(image.digest, (draft.get("source", "User upload"), ""))
        for image in images
    }
    missing = [
        label
        for key, label in (
            ("title", "a title"),
            ("deck", "a short introduction"),
            ("body", "body text"),
            ("author", "an author or byline"),
        )
        if not draft.get(key, "").strip()
    ]
    if not images:
        missing.append("at least one supporting image")
    for image in images:
        source, _ = metadata[image.digest]
        if not source.strip():
            missing.append(f"a source for {image.name}")
    if missing:
        raise ValueError("Please add " + ", ".join(missing) + ".")
    return StoryInput(
        id=draft["id"],
        title=draft["title"],
        deck=draft["deck"],
        body=draft["body"],
        author=draft["author"],
        photos=[
            PhotoInput(
                filename=image.name,
                data_base64=base64.b64encode(image.raw).decode(),
                source_uri=metadata[image.digest][0],
                credit=metadata[image.digest][1],
            )
            for image in images
        ],
    )
