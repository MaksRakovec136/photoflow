"""Command-line interface for PhotoFlow."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

SUPPORTED = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}


def find_photos(folder: Path, recursive: bool = True) -> list[Path]:
    """List supported images without following symlinks out of the selected folder."""
    if not folder.is_dir():
        raise ValueError(f"Input folder does not exist: {folder}")
    root = folder.resolve()
    iterator = folder.rglob("*") if recursive else folder.iterdir()
    return sorted(
        path for path in iterator
        if path.is_file()
        and not path.is_symlink()
        and path.resolve().is_relative_to(root)
        and path.suffix.lower() in SUPPORTED
    )


def photo_record(path: Path, root: Path) -> dict:
    record = {"filename": str(path.relative_to(root)), "bytes": path.stat().st_size}
    try:
        with Image.open(path) as image:
            record.update({"format": image.format, "width": image.width, "height": image.height})
            exif = image.getexif()
            record["captured_at"] = str(exif.get(36867) or exif.get(306) or "")
            record["camera_make"] = str(exif.get(271) or "")
            record["camera_model"] = str(exif.get(272) or "")
    except (OSError, ValueError, UnidentifiedImageError) as exc:
        record["error"] = str(exc)
    return record


def inventory(folder: Path, recursive: bool = True) -> list[dict]:
    return [photo_record(path, folder) for path in find_photos(folder, recursive)]


def write_inventory(records: list[dict], destination: Path, fmt: str) -> None:
    if fmt not in {"csv", "json"}:
        raise ValueError("format must be csv or json")
    if destination.exists():
        raise FileExistsError(f"Destination already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "json":
        contents = json.dumps(records, indent=2, ensure_ascii=False) + "\n"
        with destination.open("x", encoding="utf-8") as handle:
            handle.write(contents)
    else:
        columns = ["filename", "bytes", "format", "width", "height", "captured_at", "camera_make", "camera_model", "error"]
        with destination.open("x", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            writer.writerows(records)


def to_rgb(image: Image.Image) -> Image.Image:
    """Apply EXIF rotation and render transparency over white rather than black."""
    oriented = ImageOps.exif_transpose(image)
    if oriented.mode in {"RGBA", "LA", "PA"} or "transparency" in oriented.info:
        rgba = oriented.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return oriented.convert("RGB")


def export_photos(
    folder: Path,
    output: Path,
    width: int = 2048,
    quality: int = 85,
    recursive: bool = True,
    dry_run: bool = False,
) -> dict:
    if not (1 <= width <= 20000):
        raise ValueError("width must be between 1 and 20000")
    if not (1 <= quality <= 95):
        raise ValueError("quality must be between 1 and 95")
    sources = find_photos(folder, recursive)
    if output.resolve() == folder.resolve() or output.resolve().is_relative_to(folder.resolve()):
        raise ValueError("Output must be outside the input folder")

    targets: list[tuple[Path, Path]] = []
    for path in sources:
        relative = path.relative_to(folder)
        suffix = path.suffix.lower().lstrip(".")
        destination = output / relative.parent / f"{path.stem}__{suffix}.jpg"
        targets.append((path, destination))
    target_paths = [dest for _, dest in targets]
    if len(set(target_paths)) != len(target_paths):
        raise ValueError("Input filenames would produce conflicting output files")
    conflicts = [str(dest) for dest in target_paths if dest.exists()]
    if conflicts:
        raise FileExistsError(f"Refusing to overwrite existing files: {', '.join(conflicts[:3])}")

    result = {"found": len(sources), "exported": 0, "skipped": 0, "dry_run": dry_run, "files": []}
    for source, target in targets:
        if dry_run:
            result["files"].append({"source": str(source), "target": str(target), "status": "planned"})
            continue
        created = False
        try:
            with Image.open(source) as image:
                converted = to_rgb(image)
                converted.thumbnail((width, width), Image.Resampling.LANCZOS)
                target.parent.mkdir(parents=True, exist_ok=True)
                # 'xb' avoids overwriting a file created after the preflight check.
                with target.open("xb") as handle:
                    created = True
                    converted.save(handle, format="JPEG", quality=quality, optimize=True)
            result["exported"] += 1
            result["files"].append({"source": str(source), "target": str(target), "status": "exported"})
        except (OSError, ValueError, UnidentifiedImageError) as exc:
            # Never leave an incomplete JPEG in the output folder.
            if created:
                target.unlink(missing_ok=True)
            result["skipped"] += 1
            result["files"].append({"source": str(source), "status": "skipped", "error": str(exc)})
    return result


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="photoflow", description="Local-first photo inventory and JPEG export")
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("scan", help="Create a metadata inventory (JSON or CSV)")
    scan.add_argument("input", type=Path)
    scan.add_argument("--output", type=Path, help="Write inventory to a file (default: print JSON)")
    scan.add_argument("--format", choices=["json", "csv"], default="json")
    scan.add_argument("--no-recursive", action="store_true")
    export = sub.add_parser("export", help="Create web-ready JPEG copies without modifying originals")
    export.add_argument("input", type=Path)
    export.add_argument("output", type=Path)
    export.add_argument("--width", type=int, default=2048, help="Maximum width or height (default: 2048)")
    export.add_argument("--quality", type=int, default=85, help="JPEG quality 1-95 (default: 85)")
    export.add_argument("--no-recursive", action="store_true")
    export.add_argument("--dry-run", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = create_parser().parse_args(argv)
    try:
        if args.command == "scan":
            records = inventory(args.input, recursive=not args.no_recursive)
            if args.output:
                if args.output.resolve().is_relative_to(args.input.resolve()):
                    raise ValueError("Inventory output must be outside the input folder")
                write_inventory(records, args.output, args.format)
                print(f"Scanned {len(records)} photos; wrote {args.output}")
            else:
                print(json.dumps(records, indent=2, ensure_ascii=False))
        elif args.command == "export":
            result = export_photos(
                args.input, args.output, width=args.width, quality=args.quality,
                recursive=not args.no_recursive, dry_run=args.dry_run,
            )
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 1 if result["skipped"] else 0
        return 0
    except (ValueError, FileExistsError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
