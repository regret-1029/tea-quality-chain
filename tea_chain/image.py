"""Image loading and colour features.

The core of this module works on plain pixel arrays — a list of
``(r, g, b)`` tuples — so grading can be tested without Pillow.
Pillow is used only to decode JPEG/PNG files; when it is unavailable
a small PPM (P3/P6) reader is the fallback, which is also what the
deterministic demo generator writes.

Features extracted (all in 0–1 unless noted):

- ``greenness``      mean excess-green ``(G - (R+B)/2) / 255`` — healthy
                     fresh leaf is strongly green; over-oxidised or burnt
                     leaf loses it.
- ``greenness_std``  standard deviation of per-pixel excess-green —
                     high values mean patchy, uneven colour.
- ``uniformity``     ``1 - greenness_std`` clipped to 0–1 — even colour.
- ``dark_spot_ratio`` fraction of pixels with luminance < 40 — mould,
                     scorch or rot spots.
- ``yellow_ratio``   fraction of pixels that are yellow/brown
                     (R > G > B with R - B > 30) — over-fermentation,
                     over-roasting or age.
- ``brown_ratio``    fraction of pixels that are dark brown
                     (R > G > B, luminance < 110) — burnt / over-roasted.
- ``leaf_coverage``  fraction of pixels that are leaf (not near-white
                     background) — how much of the frame the sample fills.
- ``mean_luminance`` mean luminance / 255.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass


@dataclass
class ImageData:
    """A decoded image as plain pixel data."""

    width: int
    height: int
    pixels: list[tuple[int, int, int]]  # row-major (r, g, b), each 0–255

    def __len__(self) -> int:
        return len(self.pixels)


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load_image(path: str) -> ImageData:
    """Load an image file into :class:`ImageData`.

    JPEG/PNG go through Pillow when it is installed. PPM (P3/P6) files
    are always readable with the built-in parser, so the demo and the
    test suite never need Pillow. Raises ``ValueError`` for unknown
    formats and ``FileNotFoundError`` for a missing file.
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"image not found: {path}")
    ext = os.path.splitext(path)[1].lower()
    if ext == ".ppm":
        return _load_ppm(path)
    try:
        from PIL import Image
    except ImportError:
        raise ValueError(
            f"cannot load {ext or 'this'} file without Pillow installed "
            "(only .ppm is supported without Pillow); "
            "install Pillow with: pip install Pillow"
        ) from None
    with Image.open(path) as img:
        rgb = img.convert("RGB")
        return ImageData(width=rgb.width, height=rgb.height,
                         pixels=list(rgb.getdata()))


def _load_ppm(path: str) -> ImageData:
    """Minimal PPM reader (P3 ASCII and P6 binary), maxval 255 only."""
    with open(path, "rb") as fh:
        raw = fh.read()
    tokens: list[bytes] = []
    i = 0
    n = len(raw)
    header_tokens = 0
    magic = None
    width = height = maxval = 0
    # Tokenise the header, honouring '#' comments.
    while header_tokens < 4 and i < n:
        byte = raw[i:i + 1]
        if byte == b"#":
            while i < n and raw[i:i + 1] != b"\n":
                i += 1
        elif byte.isspace():
            i += 1
        else:
            start = i
            while i < n and not raw[i:i + 1].isspace():
                i += 1
            tokens.append(raw[start:i])
            header_tokens += 1
    magic, width, height, maxval = (tokens[0].decode(),
                                    int(tokens[1]), int(tokens[2]), int(tokens[3]))
    if magic not in ("P3", "P6"):
        raise ValueError(f"unsupported PPM magic {magic!r} in {path}")
    if maxval != 255:
        raise ValueError(f"unsupported PPM maxval {maxval} in {path} (want 255)")
    count = width * height
    if magic == "P6":
        i += 1  # single whitespace byte after maxval
        data = raw[i:i + count * 3]
        if len(data) < count * 3:
            raise ValueError(f"truncated PPM data in {path}")
        pixels = [(data[j], data[j + 1], data[j + 2])
                  for j in range(0, count * 3, 3)]
    else:
        body = raw[i:].split()
        if len(body) < count * 3:
            raise ValueError(f"truncated PPM data in {path}")
        vals = [int(v) for v in body[:count * 3]]
        pixels = [(vals[j], vals[j + 1], vals[j + 2])
                  for j in range(0, count * 3, 3)]
    return ImageData(width=width, height=height, pixels=pixels)


def save_ppm(image: ImageData, path: str) -> None:
    """Write an :class:`ImageData` as a binary PPM (P6)."""
    with open(path, "wb") as fh:
        fh.write(f"P6\n{image.width} {image.height}\n255\n".encode())
        fh.write(bytes(v for px in image.pixels for v in px))


# ---------------------------------------------------------------------------
# Features
# ---------------------------------------------------------------------------

def _luminance(r: int, g: int, b: int) -> float:
    return 0.299 * r + 0.587 * g + 0.114 * b


def extract_features(image: ImageData) -> dict[str, float]:
    """Compute the documented colour features for an image.

    Pure function of the pixel array — deterministic, no I/O.
    """
    pixels = image.pixels
    n = len(pixels)
    if n == 0:
        raise ValueError("cannot extract features from an empty image")

    green_excess: list[float] = []
    dark = yellow = brown = leaf = 0
    lum_sum = 0.0
    for r, g, b in pixels:
        lum = _luminance(r, g, b)
        lum_sum += lum
        green_excess.append((g - (r + b) / 2.0) / 255.0)
        if lum < 40:
            dark += 1
        if r > g > b and (r - b) > 30:
            yellow += 1
            if lum < 110:
                brown += 1
        if not (r > 235 and g > 235 and b > 235):
            leaf += 1

    mean_green = sum(green_excess) / n
    variance = sum((x - mean_green) ** 2 for x in green_excess) / n
    std_green = math.sqrt(variance)

    return {
        "greenness": round(max(0.0, min(1.0, mean_green * 2.5)), 4),
        "greenness_std": round(std_green, 4),
        "uniformity": round(max(0.0, min(1.0, 1.0 - std_green * 2.5)), 4),
        "dark_spot_ratio": round(dark / n, 4),
        "yellow_ratio": round(yellow / n, 4),
        "brown_ratio": round(brown / n, 4),
        "leaf_coverage": round(leaf / n, 4),
        "mean_luminance": round(lum_sum / n / 255.0, 4),
    }
