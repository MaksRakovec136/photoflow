from pathlib import Path

import pytest
from PIL import Image

from photoflow.cli import export_photos, inventory, main, write_inventory


def sample_photo(path: Path, dimensions=(300, 150)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", dimensions, (24, 80, 140)).save(path)


def test_inventory_scans_nested_folders(tmp_path):
    source = tmp_path / "source"
    sample_photo(source / "house" / "room.png")
    data = inventory(source)
    assert len(data) == 1
    assert data[0]["filename"] == "house/room.png"
    assert (data[0]["width"], data[0]["height"]) == (300, 150)


def test_export_resizes_and_keeps_original(tmp_path):
    source, output = tmp_path / "source", tmp_path / "output"
    sample_photo(source / "large.png", (500, 300))
    result = export_photos(source, output, width=200)
    assert result["exported"] == 1
    with Image.open(output / "large__png.jpg") as photo:
        assert photo.size == (200, 120)
    with Image.open(source / "large.png") as original:
        assert original.size == (500, 300)


def test_dry_run_does_not_create_files(tmp_path):
    source, output = tmp_path / "source", tmp_path / "output"
    sample_photo(source / "a.png")
    result = export_photos(source, output, dry_run=True)
    assert result["exported"] == 0
    assert not output.exists()


def test_refuses_overwrites(tmp_path):
    source, output = tmp_path / "source", tmp_path / "output"
    sample_photo(source / "a.png")
    export_photos(source, output)
    with pytest.raises(FileExistsError):
        export_photos(source, output)


def test_export_cannot_write_into_input_folder(tmp_path):
    source = tmp_path / "source"
    sample_photo(source / "a.png")
    with pytest.raises(ValueError):
        export_photos(source, source / "export")


def test_two_source_formats_have_distinct_names(tmp_path):
    source, output = tmp_path / "source", tmp_path / "output"
    sample_photo(source / "a.png")
    sample_photo(source / "a.jpg")
    result = export_photos(source, output)
    assert result["exported"] == 2
    assert (output / "a__png.jpg").exists()
    assert (output / "a__jpg.jpg").exists()


def test_write_inventory_no_overwrite(tmp_path):
    path = tmp_path / "scan.csv"
    write_inventory([], path, "csv")
    with pytest.raises(FileExistsError):
        write_inventory([], path, "csv")


def test_cli_scan(tmp_path, capsys):
    source = tmp_path / "source"
    sample_photo(source / "image.png")
    assert main(["scan", str(source)]) == 0
    assert '"image.png"' in capsys.readouterr().out


def test_transparent_png_exports_with_white_background(tmp_path):
    source, output = tmp_path / "source", tmp_path / "output"
    source.mkdir()
    Image.new("RGBA", (10, 10), (200, 30, 40, 0)).save(source / "transparent.png")
    export_photos(source, output, quality=95)
    with Image.open(output / "transparent__png.jpg") as photo:
        pixel = photo.getpixel((4, 4))
        assert all(channel >= 245 for channel in pixel)


def test_symlinks_are_not_scanned(tmp_path):
    source, outside = tmp_path / "source", tmp_path / "outside"
    source.mkdir()
    outside.mkdir()
    sample_photo(outside / "private.png")
    try:
        (source / "linked.png").symlink_to(outside / "private.png")
    except (NotImplementedError, OSError):
        pytest.skip("Symlinks not available on this platform")
    assert inventory(source) == []


def test_invalid_file_is_skipped_without_partial_export(tmp_path):
    source, output = tmp_path / "source", tmp_path / "output"
    source.mkdir()
    (source / "broken.jpg").write_bytes(b"not an image")
    result = export_photos(source, output)
    assert result["skipped"] == 1
    assert not (output / "broken__jpg.jpg").exists()


def test_export_cli_rejects_bad_quality(tmp_path, capsys):
    source = tmp_path / "source"
    source.mkdir()
    assert main(["export", str(source), str(tmp_path / "output"), "--quality", "98"]) == 2
    assert "quality must be" in capsys.readouterr().err
