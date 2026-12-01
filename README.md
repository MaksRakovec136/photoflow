# PhotoFlow 📸

[![CI](https://github.com/MaksRakovec136/photoflow/actions/workflows/ci.yml/badge.svg)](https://github.com/MaksRakovec136/photoflow/actions/workflows/ci.yml)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue)
![MIT license](https://img.shields.io/badge/License-MIT-green)

**PhotoFlow is a free, local-first command-line tool for photo inventory and web-ready JPEG exports.**

Designed for real-estate, portrait and product photographers who want a repeatable workflow without uploading original photos to a third-party service.

## Features

- Scan JPEG, PNG, WebP and TIFF images, including nested folders.
- Generate JSON or CSV photo inventories with dimensions and basic EXIF fields.
- Export resized, optimized JPEG copies without modifying originals.
- Apply EXIF orientation and place transparency on a white background.
- Preserve relative folder structure and prevent accidental overwrites.
- Preview exports with a dry run; skip file symlinks.
- Process everything locally. No account, external service, or AI API key required.

> **Project status:** v0.1.1 is an early-stage MVP. There is no AI integration yet. RAW files (ARW, CR3, NEF), HDR blending, AI image classification and professional print color management are not supported.

## Requirements

Python 3.10 or later.

## Installation

~~~bash
git clone https://github.com/MaksRakovec136/photoflow.git
cd photoflow
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
~~~

On Windows, activate the environment using .venv\Scripts\activate.

## Usage

Scan a folder and print a JSON inventory:

~~~bash
photoflow scan ~/Pictures/Listing01
~~~

Write a CSV report to a location *outside* the source folder:

~~~bash
photoflow scan ~/Pictures/Listing01 --format csv --output ~/Desktop/listing01.csv
~~~

Preview the export without writing files:

~~~bash
photoflow export ~/Pictures/Listing01 ~/Desktop/listing01-web --width 2048 --quality 85 --dry-run
~~~

Produce JPEG copies:

~~~bash
photoflow export ~/Pictures/Listing01 ~/Desktop/listing01-web --width 2048 --quality 85
~~~

The --width setting controls the *longest side* and does not upscale small images. The exported filename includes the original file extension to avoid collisions between different formats, for example room__png.jpg.

Existing output images will **not** be overwritten. Inspect JPEG exports before delivering them to clients.

## Development

~~~bash
python -m pip install -e '.[dev]'
ruff check .
pytest -q
~~~

See [CONTRIBUTING.md](CONTRIBUTING.md) to report bugs or propose contributions. A CI workflow runs the test suite on each push and pull request.

## Privacy and limitations

PhotoFlow reads images locally. Exports do not intentionally preserve EXIF fields, but photo content and filenames can still be sensitive. Scanned reports may contain camera model or capture time. Never publish clients' original photos, sensitive metadata, or private reports in issues or pull requests.

## Roadmap

- Export profiles and optional watermarking
- More reliable batch reporting
- Optional metadata-based grouping
- Optional AI-assisted labeling, separately from the offline core

This is a newly developed project; there are no claims about downloads, external users or ecosystem adoption.

## License

MIT — see [LICENSE](LICENSE).
