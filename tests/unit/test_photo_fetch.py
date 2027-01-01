"""Unit tests for the submission photo pipeline (feature 002, task T021).

Contract: research.md R7 + contracts/submission-payload.md. The fetch happens
only at processing time, inside a trusted runner: http(s) only, private/
loopback/link-local/reserved addresses blocked, 10 MiB / 30 s bounded,
PNG/JPEG only, edge 32–8000 px, ≤ 25 MP, metadata stripped, re-saved JPEG
quality 85 (limits reused from ``book/images.py``). All network access is
mocked — tests never touch the network.
"""
from __future__ import annotations

import io
import socket

import pytest
from PIL import Image

from confbook.submissions import photo


def _jpeg_bytes(size=(64, 64), *, exif_make=None):
    img = Image.new("RGB", size, (30, 90, 160))
    buf = io.BytesIO()
    if exif_make:
        exif = Image.Exif()
        exif[271] = exif_make  # Make tag
        img.save(buf, format="JPEG", exif=exif.tobytes())
    else:
        img.save(buf, format="JPEG")
    return buf.getvalue()


def _png_bytes(size=(64, 64)):
    img = Image.new("RGB", size, (200, 30, 30))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _gif_bytes(size=(64, 64)):
    img = Image.new("P", size, 3)
    buf = io.BytesIO()
    img.save(buf, format="GIF")
    return buf.getvalue()


@pytest.fixture()
def public_dns(monkeypatch):
    """Every hostname resolves to a public address (93.184.216.34)."""
    monkeypatch.setattr(photo, "_resolve_addresses",
                        lambda host, port: ["93.184.216.34"])


@pytest.fixture()
def fake_net(monkeypatch, public_dns):
    """Mocked network: serves the given bytes for any http(s) URL."""
    def _install(payload: bytes):
        def _open(url, timeout):
            assert timeout == photo.TIMEOUT_SECONDS
            return io.BytesIO(payload)
        monkeypatch.setattr(photo, "_open_url", _open)
    return _install


def test_valid_jpeg_is_stored_as_jpeg_and_metadata_stripped(
    tmp_path, fake_net
):
    fake_net(_jpeg_bytes(exif_make="TestMake"))
    out = photo.fetch_and_store(
        "https://example.org/jane.jpg", tmp_path, "fixture-invent-01"
    )
    assert out == tmp_path / "fixture-invent-01.jpg"
    assert out.is_file()
    with Image.open(out) as stored:
        assert stored.format == "JPEG"
        assert stored.size == (64, 64)
        # Metadata stripped: the EXIF Make tag must not survive.
        assert stored.getexif().get(271) is None


def test_valid_png_is_re_encoded_as_jpeg(tmp_path, fake_net):
    fake_net(_png_bytes())
    out = photo.fetch_and_store(
        "https://example.org/jane.png", tmp_path, "fixture-invent-01"
    )
    with Image.open(out) as stored:
        assert stored.format == "JPEG"


def test_non_http_scheme_is_rejected_without_fetching(tmp_path, public_dns,
                                                     monkeypatch):
    def _never(url, timeout):  # pragma: no cover - must not be called
        raise AssertionError("must not fetch a non-http(s) URL")
    monkeypatch.setattr(photo, "_open_url", _never)
    for bad in ("ftp://example.org/x.jpg", "file:///etc/passwd",
                "data:image/png;base64,aaaa"):
        with pytest.raises(photo.PhotoError) as exc:
            photo.fetch_and_store(bad, tmp_path, "fixture-invent-01")
        assert "http(s)" in str(exc.value)


def test_private_loopback_linklocal_and_reserved_addresses_blocked(
    tmp_path, monkeypatch
):
    blocked = ["127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254",
               "172.16.0.1", "::1", "fe80::1", "0.0.0.0", "100.64.0.1"]
    for addr in blocked:
        monkeypatch.setattr(photo, "_resolve_addresses",
                            lambda host, port, _a=addr: [_a])
        with pytest.raises(photo.PhotoError) as exc:
            photo.fetch_and_store("https://example.org/x.jpg", tmp_path,
                                  "fixture-invent-01")
        assert "non-public" in str(exc.value)


def test_public_address_passes_the_dns_check(tmp_path, fake_net):
    fake_net(_jpeg_bytes())
    out = photo.fetch_and_store("https://example.org/x.jpg", tmp_path,
                                "fixture-invent-01")
    assert out.is_file()


def test_oversized_response_is_rejected(tmp_path, fake_net, monkeypatch):
    monkeypatch.setattr(photo, "MAX_BYTES", 100)
    fake_net(_jpeg_bytes() * 4)  # > 100 bytes
    with pytest.raises(photo.PhotoError) as exc:
        photo.fetch_and_store("https://example.org/big.jpg", tmp_path,
                              "fixture-invent-01")
    assert "exceeds" in str(exc.value)


def test_timeout_is_a_named_rejection(tmp_path, monkeypatch, public_dns):
    def _slow(url, timeout):
        raise TimeoutError()
    monkeypatch.setattr(photo, "_open_url", _slow)
    with pytest.raises(photo.PhotoError) as exc:
        photo.fetch_and_store("https://example.org/slow.jpg", tmp_path,
                              "fixture-invent-01")
    assert "timed out" in str(exc.value)


def test_connection_error_is_a_named_rejection(tmp_path, monkeypatch,
                                              public_dns):
    def _down(url, timeout):
        raise OSError("connection refused")
    monkeypatch.setattr(photo, "_open_url", _down)
    with pytest.raises(photo.PhotoError) as exc:
        photo.fetch_and_store("https://example.org/down.jpg", tmp_path,
                              "fixture-invent-01")
    assert "could not be fetched" in str(exc.value)


def test_non_image_content_is_rejected(tmp_path, fake_net):
    fake_net(b"this is definitely not an image")
    with pytest.raises(photo.PhotoError) as exc:
        photo.fetch_and_store("https://example.org/fake.jpg", tmp_path,
                              "fixture-invent-01")
    assert "valid image" in str(exc.value)


def test_unsupported_format_is_rejected(tmp_path, fake_net):
    fake_net(_gif_bytes())
    with pytest.raises(photo.PhotoError) as exc:
        photo.fetch_and_store("https://example.org/x.gif", tmp_path,
                              "fixture-invent-01")
    assert "PNG or JPEG" in str(exc.value)


def test_edge_over_max_is_rejected(tmp_path, fake_net, monkeypatch):
    monkeypatch.setattr(photo, "MAX_EDGE_PX", 50)
    fake_net(_jpeg_bytes(size=(64, 64)))
    with pytest.raises(photo.PhotoError) as exc:
        photo.fetch_and_store("https://example.org/x.jpg", tmp_path,
                              "fixture-invent-01")
    assert "outside the supported limits" in str(exc.value)


def test_pixel_bomb_is_rejected(tmp_path, fake_net, monkeypatch):
    monkeypatch.setattr(photo, "MAX_PIXELS", 1000)
    fake_net(_jpeg_bytes(size=(64, 64)))
    with pytest.raises(photo.PhotoError) as exc:
        photo.fetch_and_store("https://example.org/x.jpg", tmp_path,
                              "fixture-invent-01")
    assert "outside the supported limits" in str(exc.value)


def test_tiny_image_is_rejected(tmp_path, fake_net):
    fake_net(_jpeg_bytes(size=(8, 8)))  # below MIN_EDGE_PX (32)
    with pytest.raises(photo.PhotoError) as exc:
        photo.fetch_and_store("https://example.org/tiny.jpg", tmp_path,
                              "fixture-invent-01")
    assert "outside the supported limits" in str(exc.value)


def test_unsafe_username_is_rejected(tmp_path, fake_net):
    fake_net(_jpeg_bytes())
    for bad in ("../evil", "a/b", "", "with space", "with;semicolon"):
        with pytest.raises(photo.PhotoError) as exc:
            photo.fetch_and_store("https://example.org/x.jpg", tmp_path, bad)
        assert "username" in str(exc.value)


def test_limits_match_book_image_limits():
    # The photo pipeline reuses book/images.py limits (research.md R7).
    from confbook.book import images
    assert photo.MAX_EDGE_PX == images.MAX_EDGE_PX
    assert photo.MAX_PIXELS == images.MAX_PIXELS
    assert photo.MIN_EDGE_PX == images.MIN_EDGE_PX
    assert photo.JPEG_QUALITY == images.JPEG_QUALITY
    assert photo.TIMEOUT_SECONDS == 30
    assert photo.MAX_BYTES == 10 * 1024 * 1024