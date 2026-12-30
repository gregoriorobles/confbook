"""Photo validation and processing pipeline (T017, T028).

Implements research R9 and constitution VII ("Photos MUST be checked,
resized and stripped of metadata"): every photo and cover image is

1. validated — a real, loadable image in a supported format (PNG or JPEG)
   within size limits (all input is hostile; nothing here may raise on bad
   data),
2. resized to the dimensions the selected Design requires (cover-crop, so
   the output has exactly the requested shape),
3. stripped of all metadata — the processed file is re-encoded from fresh
   pixels, so exif/toolinfo/comments never reach ``sources/images/``.

Failures return a :class:`ImageProblem` descriptor (category ``missing_photo``
per the issues.category enum); they never raise and never block generation
(FR-016). Processed files are written as JPEG (``.jpg``) and referenced by
relative path inside the generated ``sources/`` tree (generated-package.md).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image, ImageOps

try:  # Pillow >= 9.2 exposes the error explicitly; older versions lack it.
    from PIL import UnidentifiedImageError
except ImportError:  # pragma: no cover
    UnidentifiedImageError = OSError  # type: ignore[misc,assignment]

from ..db.connection import REPO_ROOT

#: Formats accepted from participant/setup data (T017).
SUPPORTED_FORMATS = ("PNG", "JPEG")

#: Size limits (T017). ``MAX_PIXELS`` also guards Pillow's decompression
#: bomb: images above it are rejected at open time.
MIN_EDGE_PX = 32
MAX_EDGE_PX = 8000
MAX_PIXELS = 25_000_000

#: Output encoding for processed images.
JPEG_QUALITY = 85

Image.MAX_IMAGE_PIXELS = MAX_PIXELS

DEFAULT_PHOTO_SIZE: Tuple[int, int] = (480, 640)
DEFAULT_COVER_SIZE: Tuple[int, int] = (1200, 600)


@dataclass(frozen=True)
class ImageProblem:
    """One unusable image, described for the issues report (never raises)."""

    category: str  #: always ``missing_photo`` (issues.category enum)
    field: str  #: ``photo`` or ``cover image <n>``
    detail: str  #: human-readable explanation (REPORT.md line body)


@dataclass(frozen=True)
class ProcessedImage:
    """Outcome of processing one image."""

    ok: bool
    relpath: Optional[str]  #: ``images/<name>.jpg`` inside sources/ (None on failure)
    problem: Optional[ImageProblem]


def _resolve(source: str | Path) -> Path:
    path = Path(source)
    if not path.is_absolute():
        path = REPO_ROOT / path
    return path


def _problem(field: str, detail: str) -> ProcessedImage:
    return ProcessedImage(
        ok=False, relpath=None, problem=ImageProblem("missing_photo", field, detail)
    )


def _missing_detail(field: str) -> str:
    """Detail text for a missing/empty image (REPORT.md wording per the
    generated-package.md example for photos)."""
    if field == "photo":
        return "no usable photo on file; entry rendered without a photo."
    return f"no usable {field} on file; the book was generated without it."


def _cover_crop(img: Image.Image, size: Tuple[int, int]) -> Image.Image:
    """Scale to fill ``size``, then centre-crop — exact output dimensions."""
    tw, th = size
    iw, ih = img.size
    scale = max(tw / iw, th / ih)
    nw, nh = math.ceil(iw * scale), math.ceil(ih * scale)
    img = img.resize((nw, nh), Image.LANCZOS)
    left, top = (nw - tw) // 2, (nh - th) // 2
    return img.crop((left, top, left + tw, top + th))


def _flatten(img: Image.Image) -> Image.Image:
    """Fresh RGB image on white — drops palette/alpha AND all metadata."""
    if img.mode == "P" and "transparency" in img.info:
        img = img.convert("RGBA")
    if img.mode in ("RGBA", "LA", "PA"):
        rgba = img.convert("RGBA")
        flat = Image.new("RGB", rgba.size, (255, 255, 255))
        flat.paste(rgba, mask=rgba.split()[3])
        return flat
    return img.convert("RGB")


def _process(
    source: Optional[str | Path],
    dest_dir: Optional[Path],
    out_name: str,
    size: Tuple[int, int],
    field: str,
    write: bool,
) -> ProcessedImage:
    relpath = f"images/{out_name}"
    if source is None or not str(source).strip():
        return _problem(field, _missing_detail(field))
    path = _resolve(source)
    if not path.is_file():
        return _problem(field, _missing_detail(field))
    try:
        with Image.open(path) as im:
            im.load()  # catches truncated/corrupt files
            fmt = (im.format or "").upper()
            if fmt not in SUPPORTED_FORMATS:
                return _problem(
                    field,
                    f"the {field} format {fmt or 'unknown'} is not supported "
                    f"(PNG or JPEG only); entry rendered without the image.",
                )
            w, h = im.size
            if (
                min(w, h) < MIN_EDGE_PX
                or max(w, h) > MAX_EDGE_PX
                or w * h > MAX_PIXELS
            ):
                return _problem(
                    field,
                    f"the {field} is {w}x{h} px, outside the supported limits "
                    f"(edge {MIN_EDGE_PX}-{MAX_EDGE_PX} px, at most {MAX_PIXELS} px "
                    f"total); entry rendered without the image.",
                )
            try:
                im = ImageOps.exif_transpose(im)  # honour EXIF orientation
            except Exception:
                pass  # broken exif: ignore, metadata is stripped anyway
            flat = _flatten(im)
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        return _problem(
            field,
            f"the {field} file could not be read as a supported image "
            f"({type(exc).__name__}); entry rendered without the image.",
        )

    processed = _cover_crop(flat, size)
    if write and dest_dir is not None:
        dest_dir.mkdir(parents=True, exist_ok=True)
        # Re-encode from fresh pixels: no exif, no info, no toolinfo survives.
        processed.save(dest_dir / out_name, format="JPEG", quality=JPEG_QUALITY)
    return ProcessedImage(ok=True, relpath=relpath, problem=None)


def process_photo(
    source: Optional[str | Path],
    dest_dir: Optional[Path],
    *,
    profile_id: int,
    size: Tuple[int, int] = DEFAULT_PHOTO_SIZE,
    write: bool = True,
) -> ProcessedImage:
    """Validate + process one participant photo to ``images/<profile_id>.jpg``.

    ``write=False`` (``--report-only``) validates without touching disk.
    """
    return _process(
        source,
        dest_dir,
        f"{profile_id}.jpg",
        size,
        "photo",
        write,
    )


def process_cover(
    source: Optional[str | Path],
    dest_dir: Optional[Path],
    *,
    index: int,
    size: Tuple[int, int] = DEFAULT_COVER_SIZE,
    write: bool = True,
) -> ProcessedImage:
    """Validate + process one cover image to ``images/cover-<index>.jpg``.

    Cover images are setup data: problems are reported as setup-data issues
    (no participant attribution) and never block generation (T019).
    """
    return _process(
        source,
        dest_dir,
        f"cover-{index}.jpg",
        size,
        f"cover image {index}",
        write,
    )