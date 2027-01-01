"""Bounded fetch + validation of an optional participant photo.

Contract: research.md R7 + FR-027. The photo URL is fetched ONLY at
processing time, inside the trusted runner — never by the page, never by the
book build. Policy (constitution VII: all input is hostile):

- ``http(s)`` schemes only;
- DNS resolved BEFORE the request; private / loopback / link-local /
  reserved / CGNAT addresses are blocked (no SSRF into internal networks);
- the response is streamed with a hard 10 MiB cap and a 30-second timeout;
- the bytes must be a real PNG or JPEG image within the book's own limits
  (edge 32–8000 px, ≤ 25 MP — constants reused from ``book/images.py``);
- metadata is stripped (EXIF orientation honoured, then everything dropped)
  and the result is re-saved as JPEG quality 85 (FR-019).

Every failure raises :class:`PhotoError` with a named reason; the caller
turns it into a rejection that explains the problem (FR-010, SC-013).
"""
from __future__ import annotations

import io
import ipaddress
import re
import socket
from pathlib import Path
from typing import List, Optional
from urllib.parse import urlsplit

from PIL import Image, ImageOps, UnidentifiedImageError

from ..book import images

# Bounded-fetch policy (research.md R7).
MAX_BYTES = 10 * 1024 * 1024
TIMEOUT_SECONDS = 30
CHUNK_BYTES = 65536

# Image limits reused from the book pipeline — one source of truth (R7).
MIN_EDGE_PX = images.MIN_EDGE_PX
MAX_EDGE_PX = images.MAX_EDGE_PX
MAX_PIXELS = images.MAX_PIXELS
JPEG_QUALITY = images.JPEG_QUALITY
SUPPORTED_FORMATS = images.SUPPORTED_FORMATS

# Defensive re-check of the storage name (process.py validates the username
# shape already; this guards the filesystem join).
_USERNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,62}$")


class PhotoError(Exception):
    """A named reason the photo could not be fetched and stored."""


def _resolve_addresses(host: str, port: Optional[int]) -> List[str]:
    """Resolve the host BEFORE connecting (test seam + SSRF defence)."""
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError) as exc:
        raise PhotoError(f"the photo host could not be resolved ({host})") from exc
    return [info[4][0] for info in infos]


def _open_url(url: str, timeout: float):
    """Open the URL (test seam)."""
    import urllib.request

    return urllib.request.urlopen(url, timeout=timeout)


def _validate_scheme(url: str):
    parts = urlsplit(url or "")
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise PhotoError("the photo URL must use http(s)")
    try:
        parts.port  # raises ValueError on a malformed port
    except ValueError:
        raise PhotoError("the photo URL must use http(s)") from None
    return parts


def _check_public(parts) -> None:
    host = parts.hostname
    if not host:
        raise PhotoError("the photo URL must use http(s)")
    try:
        port = parts.port
    except ValueError:  # pragma: no cover - validated in _validate_scheme
        raise PhotoError("the photo URL must use http(s)") from None
    for address in _resolve_addresses(host, port):
        ip = ipaddress.ip_address(address)
        if not ip.is_global:
            raise PhotoError(
                f"the photo URL resolves to a non-public address ({address})"
            )


def _download(parts) -> bytes:
    url = parts.geturl()
    try:
        with _open_url(url, TIMEOUT_SECONDS) as response:
            chunks: List[bytes] = []
            total = 0
            while True:
                chunk = response.read(CHUNK_BYTES)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_BYTES:
                    raise PhotoError(
                        f"the photo response exceeds the size limit "
                        f"({MAX_BYTES // (1024 * 1024)} MiB)"
                    )
                chunks.append(chunk)
            return b"".join(chunks)
    except PhotoError:
        raise
    except TimeoutError:
        raise PhotoError(
            f"the photo fetch timed out after {TIMEOUT_SECONDS} s"
        ) from None
    except (OSError, ValueError) as exc:
        raise PhotoError(
            f"the photo could not be fetched ({type(exc).__name__})"
        ) from exc


def _validate_and_store(data: bytes, dest: Path) -> None:
    try:
        img = Image.open(io.BytesIO(data))
        img.load()  # catches truncated / corrupt files
    except (UnidentifiedImageError, OSError, ValueError,
            Image.DecompressionBombError):
        raise PhotoError(
            "the photo URL did not return a valid image"
        ) from None

    fmt = (img.format or "").upper()
    if fmt not in SUPPORTED_FORMATS:
        raise PhotoError(
            f"the photo format {fmt or 'unknown'} is not supported "
            f"(PNG or JPEG only)"
        )

    width, height = img.size
    if (min(width, height) < MIN_EDGE_PX
            or max(width, height) > MAX_EDGE_PX
            or width * height > MAX_PIXELS):
        raise PhotoError(
            f"the photo is {width}x{height} px, outside the supported limits "
            f"(edge {MIN_EDGE_PX}-{MAX_EDGE_PX} px, at most {MAX_PIXELS} px "
            f"total)"
        )

    try:
        img = ImageOps.exif_transpose(img)  # honour EXIF orientation
    except Exception:  # pragma: no cover - broken exif: ignore
        pass

    # Flatten transparency onto white, then re-encode from fresh pixels: no
    # exif, no info, no toolinfo survives (FR-019).
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        background = Image.new("RGBA", img.size, (255, 255, 255, 255))
        img = Image.alpha_composite(background, img)
    img = img.convert("RGB")

    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, format="JPEG", quality=JPEG_QUALITY)


def fetch_and_store(url: str, dest_dir: Path, username: str) -> Path:
    """Fetch ``url``, validate it, and store it as ``dest_dir/<username>.jpg``.

    Returns the stored path. Raises :class:`PhotoError` with a named reason
    for every failure mode (scheme, non-public target, size, timeout, not an
    image, unsupported format, dimension limits, unsafe username).
    """
    if not _USERNAME_RE.match(username or ""):
        raise PhotoError(
            f"invalid username for photo storage: {username!r}"
        )
    parts = _validate_scheme(url)
    _check_public(parts)
    data = _download(parts)
    dest = Path(dest_dir) / f"{username}.jpg"
    _validate_and_store(data, dest)
    return dest