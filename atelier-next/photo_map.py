"""Small, source-relative composition hints. Never modify the originals."""

import base64, json, os, subprocess, sys
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageOps, ImageStat, ImageFilter


def worker(script, requests, timeout):
    python = os.environ.get("ATELIER_PHOTO_PYTHON")
    if not python or not requests:
        return []
    try:
        run = subprocess.run(
            [python, str(Path(__file__).with_name(script))],
            input=b"\n".join(json.dumps(r).encode() for r in requests) + b"\n",
            capture_output=True,
            check=True,
            timeout=timeout,
            env={k: os.environ[k] for k in ("HOME", "LANG", "PATH") if k in os.environ},
        )
        return [json.loads(line) for line in run.stdout.splitlines()]
    except (ValueError, OSError, subprocess.SubprocessError):
        return []


def analyse(raws):
    thumbnails = []
    for raw in raws:
        with Image.open(BytesIO(raw)) as im:
            im.draft("RGB", (720, 720))
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((720, 720))
            thumbnails.append(im)
    requests = []
    for im in thumbnails:
        buf = BytesIO()
        im.save(buf, "JPEG")
        requests.append(base64.b64encode(buf.getvalue()).decode())
    faces = worker("photo_map.py", requests, 20)
    return [
        regions(im, faces[i] if i < len(faces) else [])
        for i, im in enumerate(thumbnails)
    ]


def regions(im, faces):
    thumb = im.resize((100, 100))
    gray = thumb.convert("L")
    edge = gray.filter(ImageFilter.FIND_EDGES)
    palette = thumb.quantize(5).convert("RGB")

    def ink(rgb):
        return "#%02x%02x%02x" % tuple(map(int, rgb))

    def overlap(a, b):
        return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
            0, min(a[3], b[3]) - max(a[1], b[1])
        )

    candidates = []
    for w, h in [(40, 20), (25, 40), (60, 15)]:
        for y in range(2, 100 - h, 8):
            for x in range(2, 100 - w, 8):
                box = (x, y, x + w, y + h)
                if any(overlap(box, f) for f in faces):
                    continue
                score = (
                    ImageStat.Stat(gray.crop(box)).stddev[0]
                    + ImageStat.Stat(edge.crop(box)).mean[0]
                )
                if score < 65:
                    candidates.append((score, box))
    selected = []
    for _, box in sorted(candidates):
        if all(overlap(box, b) < 100 for b in selected):
            selected.append(box)
        if len(selected) == 3:
            break
    return dict(
        aspect=round(im.width / im.height, 3),
        faces=faces,
        quiet=[[*b, ink(ImageStat.Stat(thumb.crop(b)).mean)] for b in selected],
        palette=[ink(c) for n, c in sorted(palette.getcolors(), reverse=True)],
    )


def contours(requests):
    payload = []
    for raw, x, y in requests:
        with Image.open(BytesIO(raw)) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((1440, 1440))
            buf = BytesIO()
            im.save(buf, "JPEG", quality=94)
            payload.append(
                dict(
                    photo=base64.b64encode(buf.getvalue()).decode(),
                    faces=[dict(x=x, y=y)],
                    depth=True,
                )
            )
    return worker("feature_cutout.py", payload, 90)


if __name__ == "__main__":
    import cv2, numpy as np

    cv2.setNumThreads(2)
    detector = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
    for line in sys.stdin:
        img = cv2.imdecode(
            np.frombuffer(base64.b64decode(json.loads(line)), np.uint8), 0
        )
        h, w = img.shape
        print(
            json.dumps(
                [
                    [
                        round(x * 100 / w),
                        round(y * 100 / h),
                        round((x + a) * 100 / w),
                        round((y + b) * 100 / h),
                    ]
                    for x, y, a, b in detector.detectMultiScale(
                        img, 1.1, 5, minSize=(28, 28)
                    )
                ]
            )
        )


def reference_sheets(keys, read):
    """A compact, ordered visual index for the art director only."""
    for start in range(0, len(keys), 12):
        group = keys[start : start + 12]
        index = Image.new("RGB", (576, 144 * ((len(group) + 2) // 3)), "#dedbd6")
        for n, k in enumerate(group):
            with Image.open(BytesIO(read(k))) as image:
                image.thumbnail((186, 138))
                index.paste(
                    image,
                    (
                        192 * (n % 3) + (192 - image.width) // 2,
                        144 * (n // 3) + (144 - image.height) // 2,
                    ),
                )
        buf = BytesIO()
        index.save(buf, "JPEG", quality=89)
        yield group, buf.getvalue()


def study_selection(catalog, raws, pinned):
    """Mix visual relatives with a contrasting study from each publication."""
    import hashlib
    from collections import defaultdict
    import math
    from PIL import ImageChops

    def signature(raw):
        with Image.open(BytesIO(raw)) as im:
            im.draft("RGB", (160, 160))
            image = ImageOps.exif_transpose(im).convert("RGB").resize((80, 80))
        gray = image.convert("L")
        stats = ImageStat.Stat(gray)
        channels = image.split()
        chroma = ImageChops.subtract(
            ImageChops.lighter(ImageChops.lighter(*channels[:2]), channels[2]),
            ImageChops.darker(ImageChops.darker(*channels[:2]), channels[2]),
        )
        return [
            stats.mean[0] * 0.35,
            stats.stddev[0],
            ImageStat.Stat(chroma).mean[0] * 0.6,
            ImageStat.Stat(
                gray.filter(ImageFilter.FIND_EDGES).crop((2, 2, 78, 78))
            ).mean[0],
            *[t * 0.5 for t in gray.resize((3, 3)).getdata()],
        ]

    subjects = list(map(signature, raws))
    seed = hashlib.sha256(b"".join(hashlib.sha256(r).digest() for r in raws)).digest()
    groups = defaultdict(list)
    for k, (publisher, raw) in catalog.items():
        sig = signature(raw)
        distances = [math.dist(sig, p) for p in subjects]
        groups[publisher].append(
            (min(distances) + sum(distances) / len(distances) * 0.25, k)
        )
    result = list(pinned)
    for items in groups.values():
        items.sort()
        result.extend(k for _, k in items[:2])
        if len(items) > 2:
            result.append(
                max(
                    (k for _, k in items[2:]),
                    key=lambda k: hashlib.sha256(seed + k.encode()).digest(),
                )
            )
    return sorted(set(result), key=lambda k: hashlib.sha256(seed + k.encode()).digest())


def thumbnail(jpeg):
    with Image.open(BytesIO(base64.b64decode(jpeg))) as photo:
        photo.thumbnail((216, 288))
        out = BytesIO()
        photo.save(out, "JPEG", quality=86)
    return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
