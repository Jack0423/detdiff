"""YOLO detection txt input: ``labels/*.txt`` with ``class cx cy w h`` (ground truth) or ``... conf`` (predictions).

Coordinates are normalised, so pixel sizes are read from the image headers (JPEG, PNG) with the standard library.
Anything ambiguous is an error: a wrong guess here would silently produce wrong accuracy numbers.
"""

from __future__ import annotations

import math
import os
import re
import struct
from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from typing import BinaryIO

from .io import Box, Dataset, InputError

READABLE = {".jpg", ".jpeg", ".png"}
# Formats detectors commonly accept but whose size we do not read. Skipping them would shrink the dataset silently.
UNREADABLE = {".avif", ".bmp", ".dng", ".gif", ".heic", ".heif", ".jp2", ".mpo", ".pfm", ".tif", ".tiff", ".webp"}
CLASS_INDEX = re.compile(r"[0-9]{1,9}(\.0*)?")  # some writers emit "0.0"
COORD_TOL = 0.01  # writers may exceed the image by rounding; pixel coordinates are far outside this
MAX_HEADER_BLOCKS = 200_000  # JPEG segments / PNG chunks scanned before giving up on a (crafted) file
HIGH_FLOOR = 0.05  # lowest exported score above this: the precision/recall curve is visibly truncated


def _exif_orientation(tiff: bytes) -> int:
    """Orientation tag (1-8) of an EXIF block; 1 when absent or malformed."""
    order = {b"II": "<", b"MM": ">"}.get(tiff[:2])
    if order is None or len(tiff) < 8:
        return 1
    (ifd,) = struct.unpack(order + "I", tiff[4:8])
    if ifd + 2 > len(tiff):
        return 1
    (n,) = struct.unpack(order + "H", tiff[ifd : ifd + 2])
    for k in range(n):
        entry = tiff[ifd + 2 + 12 * k : ifd + 14 + 12 * k]
        if len(entry) < 12:
            return 1
        tag, kind = struct.unpack(order + "HH", entry[:4])
        if tag == 0x0112 and kind == 3:
            (v,) = struct.unpack(order + "H", entry[8:10])
            return v if 1 <= v <= 8 else 1
    return 1


def _png_size(f: BinaryIO) -> tuple[int, int, int] | None:
    f.seek(8)
    size = None
    for _ in range(MAX_HEADER_BLOCKS):
        head = f.read(8)
        if len(head) < 8:
            return None
        length, kind = struct.unpack(">I4s", head)
        if size is None:  # IHDR must come first
            ihdr = f.read(13)
            if kind != b"IHDR" or length != 13 or len(ihdr) < 13:
                return None
            size = struct.unpack(">II", ihdr[:8])
            f.seek(4, 1)
        elif kind == b"eXIf":  # may also follow the image data
            return size[0], size[1], _exif_orientation(f.read(min(length, 1 << 16)))
        elif kind == b"IEND":
            return size[0], size[1], 1
        else:
            f.seek(length + 4, 1)
    return None


def _jpeg_size(f: BinaryIO) -> tuple[int, int, int] | None:
    f.seek(2)
    orientation = 1
    for _ in range(MAX_HEADER_BLOCKS):
        pair = f.read(2)
        if len(pair) < 2 or pair[0] != 0xFF:
            return None
        marker = pair[1]
        if marker == 0xFF:  # fill byte: the second 0xFF may start the marker
            f.seek(-1, 1)
            continue
        if marker == 0x01 or 0xD0 <= marker <= 0xD7:  # standalone markers
            continue
        if marker in (0xD9, 0xDA):  # end of image / start of scan before any frame header
            return None
        raw = f.read(2)
        length = struct.unpack(">H", raw)[0] - 2 if len(raw) == 2 else -1
        if length < 0:
            return None
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):  # SOFn
            sof = f.read(6)
            if len(sof) < 6 or sof[5] == 0 or length != 6 + 3 * sof[5] or len(f.read(3 * sof[5])) < 3 * sof[5]:
                return None
            h, w = struct.unpack(">HH", sof[1:5])
            return w, h, orientation
        if marker == 0xE1:
            seg = f.read(length)
            if orientation == 1 and seg.startswith(b"Exif\x00\x00"):
                orientation = _exif_orientation(seg[6:])
        else:
            f.seek(length, 1)
    return None


def image_size(path: Path) -> tuple[int, int]:
    """(width, height) as displayed, i.e. after EXIF rotation. The content decides the format, not the suffix."""
    try:
        with path.open("rb") as f:
            magic = f.read(8)
            f.seek(0)
            if magic == b"\x89PNG\r\n\x1a\n":
                size = _png_size(f)
            elif magic[:2] == b"\xff\xd8":
                size = _jpeg_size(f)
            else:
                size = None
    except OSError as e:
        raise InputError(f"cannot read image {path}: {e}") from e
    if size is None or min(size) <= 0:
        raise InputError(f"{path}: cannot read the image size (not a valid JPEG or PNG)")
    w, h, orientation = size
    return (h, w) if orientation >= 5 else (w, h)  # 5-8 rotate by 90 degrees; viewers and detectors apply this


def _is_appledouble(p: Path) -> bool:
    """macOS metadata companion ('._x.jpg' next to 'x.jpg') on non-Apple file systems; not an image or label."""
    if not p.name.startswith("._") or not (p.parent / p.name[2:]).exists():
        return False
    try:
        with p.open("rb") as f:
            return f.read(4) == b"\x00\x05\x16\x07"
    except OSError as e:
        raise InputError(f"cannot read {p}: {e}") from e


def _walk(root: Path, suffixes: set[str]) -> list[Path]:
    """All files below ``root`` with one of the suffixes, following directory links. Nothing is skipped silently."""

    def fail(e: OSError) -> None:
        raise InputError(f"cannot read directory {e.filename}: {e.strerror}") from e

    out: list[Path] = []
    seen: set[str] = set()
    for folder, _, files in os.walk(root, followlinks=True, onerror=fail):
        real = os.path.realpath(folder)
        if real in seen:
            raise InputError(f"{folder}: directory reached twice through symbolic links")
        seen.add(real)
        for name in files:
            p = Path(folder, name)
            if p.is_symlink() and not p.exists():  # before the suffix filter: it may have been a directory
                raise InputError(f"{p}: broken link")
            # Not Path.suffix: it is empty for a file called just ".txt".
            if os.path.splitext("x" + name)[1].lower() not in suffixes:
                continue
            if not p.is_file():
                raise InputError(f"{p}: not a regular file")
            if not _is_appledouble(p):
                out.append(p)
    return sorted(out)


def _index_images(images_dir: Path) -> dict[str, PurePosixPath]:
    """Map each unique file stem to the image path relative to ``images_dir``."""
    out: dict[str, PurePosixPath] = {}
    for p in _walk(images_dir, READABLE | UNREADABLE):
        if p.suffix.lower() not in READABLE:
            raise InputError(f"{p}: YOLO txt input supports JPEG and PNG images only (convert it, or use COCO JSON)")
        rel = PurePosixPath(p.relative_to(images_dir).as_posix())
        if rel.stem in out:
            raise InputError(
                f"{images_dir}: '{out[rel.stem]}' and '{rel}' share the file stem {rel.stem!r}; YOLO txt files are "
                "matched by stem, so stems must be unique"
            )
        out[rel.stem] = rel
    if not out:
        raise InputError(f"{images_dir}: no JPEG or PNG images found")
    return out


def _label_files(root: Path, images: dict[str, PurePosixPath], label: str, flat_ok: bool) -> dict[str, Path]:
    """Map image stem -> txt file. Files must mirror the image path; predictions may also be flat (Ultralytics)."""
    out: dict[str, Path] = {}
    unmatched: list[str] = []
    for p in _walk(root, {".txt"}):
        rel = PurePosixPath(p.relative_to(root).as_posix())
        img = images.get(rel.stem)
        if img is None and rel.name == "classes.txt":  # written next to the labels by some annotation tools
            continue
        flat = flat_ok and len(rel.parts) == 1
        if img is None or not (flat or rel.with_suffix("") == img.with_suffix("")):
            unmatched.append(str(rel))
            continue
        if rel.stem in out:
            raise InputError(f"{root}: more than one {label} file for image '{img}'")
        out[rel.stem] = p
    if unmatched:
        more = f" and {len(unmatched) - 3} more" if len(unmatched) > 3 else ""
        raise InputError(
            f"{root}: {label} file(s) without a matching image in --images: {', '.join(unmatched[:3])}{more} "
            "(wrong split or directory?)"
        )
    if not out:
        hint = "wrong or empty directory?"
        if flat_ok:  # predictions: exporters such as Ultralytics write no file for an image without detections
            hint = (
                "wrong directory, or the model detected nothing at all; a broken INT8 export can cause that: "
                "https://github.com/Jack0423/detdiff/blob/main/docs/case-studies/yolo11n-fp32-vs-int8.md"
            )
        raise InputError(f"{root}: no {label} .txt file matches an image in --images ({hint})")
    return out


def _parse(path: Path, label: str, has_score: bool) -> list[tuple[int, tuple[float, ...]]]:
    """Rows as (class index, (cx, cy, w, h[, score]))."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError) as e:
        raise InputError(f"cannot read {path}: {e}") from e
    want = 6 if has_score else 5
    rows = []
    for n, line in enumerate(lines, 1):
        parts = line.split()
        if not parts:
            continue
        where = f"{path}:{n}"
        if len(parts) != want:
            hint = ""
            if has_score and len(parts) == 5:
                hint = "; the confidence is missing (Ultralytics: save_txt=True save_conf=True)"
            elif not has_score and len(parts) == 6:
                hint = "; this looks like a prediction file"
            elif len(parts) > 6:
                hint = "; polygons, rotated boxes and keypoints are not supported"
            fmt = "class cx cy w h" + (" conf" if has_score else "")
            raise InputError(f"{where}: {label} rows need {want} columns '{fmt}', got {len(parts)}{hint}")
        if not CLASS_INDEX.fullmatch(parts[0]):
            raise InputError(f"{where}: class must be a non-negative integer index, got {parts[0]!r}")
        cls = int(parts[0].split(".")[0])
        try:
            vals = [float(v) for v in parts]
        except ValueError as e:
            raise InputError(f"{where}: not a number ({e})") from e
        if not all(math.isfinite(v) for v in vals):
            raise InputError(f"{where}: values must be finite")
        if any(not -COORD_TOL <= v <= 1 + COORD_TOL for v in vals[1:5]):
            raise InputError(f"{where}: coordinates must be normalised to 0-1, got {' '.join(parts[1:5])}")
        # Clipping and rounding can produce zero-size predictions; they can never match. A zero-size GT is an error.
        if min(vals[3:5]) < 0 or (not has_score and min(vals[3:5]) == 0):
            raise InputError(f"{where}: box width and height must be positive")
        if has_score and not 0 <= vals[5] <= 1:
            raise InputError(f"{where}: confidence must be between 0 and 1, got {parts[5]!r}")
        rows.append((cls, tuple(vals[1:])))
    return rows


def load_names(path: str | Path) -> list[str]:
    """Class names, one per line; line order is the class index."""
    p = Path(path)
    if p.suffix.lower() in {".yaml", ".yml", ".json"}:
        raise InputError(f"{p}: --names must be a plain text file with one class name per line, in class-index order")
    try:
        names = [ln.strip() for ln in p.read_text(encoding="utf-8-sig").splitlines()]
    except (OSError, UnicodeDecodeError) as e:
        raise InputError(f"cannot read {p}: {e}") from e
    while names and not names[-1]:
        names.pop()
    if not names:
        raise InputError(f"{p}: no class names")
    if "" in names:
        raise InputError(f"{p}:{names.index('') + 1}: empty line; every line is one class index")
    seen: set[str] = set()
    for n in names:
        if n in seen:
            raise InputError(f"{p}: duplicate class name {n!r}")
        seen.add(n)
    return names


def load_yolo(
    gt_dir: str | Path,
    pred_dirs: Sequence[tuple[str, str | Path]],
    images_dir: str | Path,
    names: list[str] | None = None,
) -> tuple[Dataset, list[list[Box]], list[str]]:
    """Load YOLO txt ground truth and ``(label, directory)`` predictions. Returns (dataset, predictions, warnings)."""
    root = Path(images_dir)
    if not root.is_dir():
        raise InputError(f"--images: not a directory: {root}")
    images = _index_images(root)
    sizes = {stem: image_size(root / rel) for stem, rel in images.items()}
    warnings: list[str] = []
    used: set[int] = set()

    def read(d: str | Path, label: str, has_score: bool) -> list[Box]:
        files = _label_files(Path(d), images, label, flat_ok=has_score)
        boxes: list[Box] = []
        dups = 0
        for stem, f in files.items():
            w, h = sizes[stem]
            seen: set[tuple[int, tuple[float, ...]]] = set()
            for row in _parse(f, label, has_score):
                cls, v = row
                if names is not None and cls >= len(names):
                    raise InputError(f"{f}: class {cls} is not in --names ({len(names)} classes)")
                if row in seen:
                    dups += 1
                    if not has_score:
                        continue
                seen.add(row)
                used.add(cls)
                bw, bh = v[2] * w, v[3] * h
                score = v[4] if has_score else 1.0
                boxes.append(Box(stem, cls, v[0] * w - bw / 2, v[1] * h - bh / 2, bw, bh, score, uid=len(boxes)))
        missing = len(images) - len(files)
        if missing:
            meaning = "no detections; an interrupted export looks the same" if has_score else "no objects"
            warnings.append(f"{label}: {missing} of {len(images)} images have no .txt file, read as {meaning}.")
        if dups and has_score:
            warnings.append(
                f"{label}: {dups} exact duplicate row(s), kept; above --conf they count as false positives. Ultralytics appends to existing "
                ".txt files, so re-running into the same directory mixes runs: export into an empty one."
            )
        elif dups:
            warnings.append(f"{label}: ignored {dups} exact duplicate row(s).")
        if has_score and boxes:
            floor = min(b.score for b in boxes)
            if floor > HIGH_FLOOR:
                warnings.append(
                    f"{label}: the lowest score is {floor:.3g}. If the export used a confidence threshold, AP "
                    "misses everything below it and the models may not be comparable; export both models with the same low one (e.g. conf=0.001)."
                )
        return boxes

    gts = read(gt_dir, "ground truth", False)
    preds = [read(d, label, True) for label, d in pred_dirs]
    ds = Dataset(
        images={
            stem: {"file_name": str(rel), "width": float(sizes[stem][0]), "height": float(sizes[stem][1])}
            for stem, rel in images.items()
        },
        categories=dict(enumerate(names)) if names is not None else {c: str(c) for c in sorted(used)},
        annotations=gts,
        class_indices=True,
    )
    return ds, preds, warnings
