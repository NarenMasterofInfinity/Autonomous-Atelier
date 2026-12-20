"""Pin installed outline fonts needed by actual source text, without changing the source."""

import hashlib
import subprocess
import unicodedata
from functools import lru_cache
from pathlib import Path

from fontTools.ttLib import TTFont, TTLibError

from editorial_studio.canvas.typography.fonts import FontSpec
from editorial_studio.settings import ROOT


@lru_cache(maxsize=128)
def font_coverage(path, sha256):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError("Fallback font changed after pinning")
    with TTFont(path) as font:
        return frozenset(font.getBestCmap() or {})


def with_font_coverage(configuration, text):
    """Use only discovered system files, then freeze copies and hashes into the proposal."""
    needed = {
        ord(c) for c in text if not c.isspace() and unicodedata.category(c)[0] not in {"C", "Z"}
    }
    covered = set()
    for font in configuration.fonts:
        covered.update(font_coverage(ROOT / font.path, font.sha256))
    missing = needed - covered
    fonts = list(configuration.fonts)
    attempted = set()
    while missing and len(attempted) < 32:
        codepoint = min(missing)
        try:
            result = subprocess.run(
                ["fc-match", "-f", "%{file}\n", f":charset={codepoint:x}:style=Regular"],
                capture_output=True,
                text=True,
                check=True,
                timeout=10,
            )
            source = Path(result.stdout.splitlines()[0])
            if source in attempted:
                missing.remove(codepoint)
                continue
            attempted.add(source)
            with TTFont(source, fontNumber=0) as font:
                # Bitmap/color-only faces cannot supply the native outline masks.
                if not any(table in font for table in ("glyf", "CFF ", "CFF2")):
                    missing.remove(codepoint)
                    continue
                available = set(font.getBestCmap() or {})
                if codepoint not in available:
                    missing.remove(codepoint)
                    continue
                family = font["name"].getDebugName(1)
                italic = bool(font["head"].macStyle & 2)
                identifier = hashlib.sha256(source.read_bytes()).hexdigest()[:16]
                target = ROOT / "data/fonts" / ("fallback-" + identifier + ".ttf")
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    if source.suffix.lower() == ".ttc":
                        font.save(target)
                    else:
                        target.write_bytes(source.read_bytes())
            sha = hashlib.sha256(target.read_bytes()).hexdigest()
            fonts.append(
                FontSpec(
                    id="fallback-" + identifier,
                    family=family,
                    path=str(target.relative_to(ROOT)),
                    sha256=sha,
                    fallback=True,
                    slant="italic" if italic else "normal",
                )
            )
            missing -= available
        except (OSError, subprocess.SubprocessError, IndexError, TTLibError):
            missing.remove(codepoint)
    return configuration.model_copy(update={"fonts": fonts})
