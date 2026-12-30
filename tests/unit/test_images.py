"""Unit tests for ``book/images.py`` (T017).

Photos/covers are validated (a real image in a supported format within the
size bounds), resized, and stripped of metadata. Any failure returns an
``ImageProblem`` descriptor — never an exception, never a broken file.
"""
from __future__ import annotations

from PIL import Image

from confbook.book.images import process_cover, process_photo


def _make(path, size=(800, 1000), fmt="PNG", color=(200, 120, 60)):
    Image.new("RGB", size, color).save(path, format=fmt)
    return path


def test_photo_processed_to_jpeg(tmp_path):
    src = _make(tmp_path / "in.png")
    dest = tmp_path / "images"
    res = process_photo(str(src), dest, profile_id=7)
    assert res.ok is True
    assert res.problem is None
    assert res.relpath == "images/7.jpg"
    out = dest / "7.jpg"
    assert out.is_file()
    with Image.open(out) as im:
        assert im.format == "JPEG"


def test_metadata_is_stripped(tmp_path):
    src = tmp_path / "exif.jpg"
    img = Image.new("RGB", (800, 1000), (10, 20, 30))
    exif = img.getexif()
    exif[271] = "StripMe"                      # Make tag
    img.save(src, format="JPEG", exif=exif)
    # sanity: the source really carries the tag
    assert Image.open(src).getexif().get(271) == "StripMe"

    dest = tmp_path / "images"
    res = process_photo(str(src), dest, profile_id=5)
    assert res.ok is True
    with Image.open(dest / "5.jpg") as im:
        assert im.getexif().get(271) is None    # metadata stripped


def test_missing_source_is_a_problem_not_an_exception(tmp_path):
    res = process_photo(None, tmp_path / "images", profile_id=1)
    assert res.ok is False
    assert res.problem is not None
    assert res.relpath is None


def test_missing_file_is_a_problem(tmp_path):
    res = process_photo(str(tmp_path / "nope.png"), tmp_path / "images", profile_id=1)
    assert res.ok is False
    assert res.problem is not None


def test_unsupported_format_is_a_problem(tmp_path):
    src = tmp_path / "anim.gif"
    Image.new("P", (100, 100)).save(src, format="GIF")
    res = process_photo(str(src), tmp_path / "images", profile_id=1)
    assert res.ok is False
    assert res.problem is not None


def test_too_small_is_a_problem(tmp_path):
    src = _make(tmp_path / "tiny.png", size=(16, 16))    # below MIN_EDGE_PX
    res = process_photo(str(src), tmp_path / "images", profile_id=1)
    assert res.ok is False
    assert res.problem is not None


def test_report_only_validates_without_writing(tmp_path):
    src = _make(tmp_path / "in.png")
    dest = tmp_path / "images"
    res = process_photo(str(src), dest, profile_id=3, write=False)
    assert res.ok is True
    assert not (dest / "3.jpg").exists()


def test_cover_processed_to_cover_slot(tmp_path):
    src = _make(tmp_path / "cover.png", size=(2000, 1000))
    dest = tmp_path / "images"
    res = process_cover(str(src), dest, index=0)
    assert res.ok is True
    assert res.relpath == "images/cover-0.jpg"
    assert (dest / "cover-0.jpg").is_file()