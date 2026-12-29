"""YOLO txt input: header parsing, strict validation, and equivalence with the COCO JSON route on real predictions."""

from __future__ import annotations

import gzip
import json
import os
import struct
import zlib
from pathlib import Path

import pytest

from detdiff.cli import main
from detdiff.diff import compare
from detdiff.io import Box, Dataset, InputError
from detdiff.yolo import image_size, load_names, load_yolo

FIX = Path(__file__).parent / "fixtures" / "coco_val2017_500"


def exif(orientation: int, order: str = "<") -> bytes:
    entry = struct.pack(order + "HHIHH", 0x0112, 3, 1, orientation, 0)
    return (b"II" if order == "<" else b"MM") + struct.pack(order + "HIH", 42, 8, 1) + entry


def chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def png(w: int, h: int, orientation: int | None = None, exif_last: bool = False) -> bytes:
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"gAMA", b"abcd")
    tail = [chunk(b"eXIf", exif(orientation)) if orientation else b"", chunk(b"IDAT", b"123")]
    return out + b"".join(reversed(tail) if exif_last else tail) + chunk(b"IEND", b"")


def jpeg(w: int, h: int, orientation: int | None = None, order: str = "<", sof: int = 0xC0) -> bytes:
    out = b"\xff\xd8\xff\xe0\x00\x04ab"
    if orientation is not None:
        seg = b"Exif\x00\x00" + exif(orientation, order)
        out += b"\xff\xe1" + struct.pack(">H", len(seg) + 2) + seg
    out += b"\xff\xc4\x00\x04zz"  # a DHT segment (0xC4) must not be read as a frame header
    return out + b"\xff\xff" + bytes([sof]) + struct.pack(">HBHHB", 17, 8, h, w, 3) + bytes(9)


def make(tmp_path: Path, files: dict[str, str | bytes]) -> Path:
    for name, content in files.items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content if isinstance(content, bytes) else content.encode())
    return tmp_path


BASE = {
    "img/a.jpg": jpeg(200, 100),
    "img/b.png": png(100, 100),
    "gt/a.txt": "0 0.5 0.5 0.2 0.4\n1 0.1 0.1 0.1 0.1\n",
    "base/a.txt": "0 0.5 0.5 0.2 0.4 0.9\n1 0.1 0.1 0.1 0.1 0.8\n",
    "cand/a.txt": "0 0.5 0.5 0.2 0.4 0.01\n",
}


def load(root: Path, names: list[str] | None = None):
    return load_yolo(root / "gt", [("baseline", root / "base"), ("candidate", root / "cand")], root / "img", names)


def cli(root: Path, *extra: str) -> int:
    args = ["compare", "--gt", "gt", "--baseline", "base", "--candidate", "cand", "--images", "img"]
    args = [str(root / a) if a in ("gt", "base", "cand", "img") else a for a in args]
    return main([*args, "--report", str(root / "r.html"), "--json", str(root / "r.json"), *extra])


@pytest.mark.parametrize("order", ["<", ">"])
@pytest.mark.parametrize("orientation", range(1, 9))
def test_jpeg_exif_orientation(tmp_path, orientation, order):
    (tmp_path / "x.jpg").write_bytes(jpeg(640, 480, orientation, order))
    (tmp_path / "x.png").write_bytes(png(640, 480, orientation))
    (tmp_path / "late.png").write_bytes(png(640, 480, orientation, exif_last=True))
    want = (480, 640) if orientation >= 5 else (640, 480)
    assert {image_size(tmp_path / n) for n in ("x.jpg", "x.png", "late.png")} == {want}


def test_image_size_by_content(tmp_path):
    (tmp_path / "x.jpg").write_bytes(png(7, 9))  # wrong suffix
    (tmp_path / "y.jpg").write_bytes(jpeg(30, 20, sof=0xC2))  # progressive
    assert image_size(tmp_path / "x.jpg") == (7, 9)
    assert image_size(tmp_path / "y.jpg") == (30, 20)


@pytest.mark.parametrize(
    "data", [b"", b"GIF89a", b"\xff\xd8", b"\xff\xd8\xff", b"\xff\xd8\xff\xe1\x00", jpeg(0, 5), png(5, 5)[:20], b"\xff\xd8\xff\xda\x00\x04"]
)  # fmt: skip
def test_broken_images_are_errors(tmp_path, data):
    (tmp_path / "x.jpg").write_bytes(data)
    with pytest.raises(InputError, match="image size"):
        image_size(tmp_path / "x.jpg")


def test_crafted_headers_are_rejected(tmp_path):
    empty_sof = bytes.fromhex("ffd8ffc000020800100020")
    short_ihdr = png(9, 9).replace(struct.pack(">I", 13) + b"IHDR", struct.pack(">I", 5) + b"IHDR")
    for data in (
        empty_sof,
        jpeg(200, 100)[:-9],
        short_ihdr,
        b"\xff\xd8" + b"\xff" * 2_000_000,
        png(9, 9)[:33] + chunk(b"tEXt", b"") * 210_000,
    ):
        (tmp_path / "x.jpg").write_bytes(data)
        with pytest.raises(InputError, match="image size"):
            image_size(tmp_path / "x.jpg")


@pytest.mark.parametrize("cut", range(2, len(jpeg(64, 48, 6)) - 1))
def test_truncated_jpeg_never_crashes(tmp_path, cut):
    (tmp_path / "x.jpg").write_bytes(jpeg(64, 48, 6)[:cut])
    try:
        assert image_size(tmp_path / "x.jpg") == (48, 64)
    except InputError:
        pass


def test_pixel_boxes_and_end_to_end(tmp_path, capsys):
    root = make(tmp_path, BASE)
    ds, (base, _), warnings = load(root, ["cat", "dog"])
    g = ds.annotations[0]
    assert (g.image_id, g.category_id) == ("a", 0)
    assert [g.x, g.y, g.w, g.h] == pytest.approx([80, 30, 40, 40])
    assert ds.images["b"] == {"file_name": "b.png", "width": 100.0, "height": 100.0}
    assert ds.categories == {0: "cat", 1: "dog"}
    assert base[1].score == 0.8
    assert any("baseline: 1 of 2 images" in w for w in warnings)
    (root / "names.txt").write_text("cat\ndog\n")
    assert cli(root, "--names", str(root / "names.txt"), "--max-class-recall-drop", "0.5") == 1
    r = json.loads((root / "r.json").read_text())
    assert (r["overall"]["base_recall"], r["overall"]["cand_recall"]) == (1.0, 0.0)
    assert r["overall"]["regressed"] == 2
    assert "dog" in capsys.readouterr().out
    assert "img/a.jpg" in (root / "r.html").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("files", "match"),
    [
        ({"base/a.txt": "0 .5 .5 .2 .2\n"}, "save_conf=True"),
        ({"gt/a.txt": "0 .5 .5 .2 .2 .9\n"}, "prediction file"),
        ({"gt/a.txt": "0 .1 .1 .2 .1 .2 .2 .1 .2\n"}, "polygons"),
        ({"gt/a.txt": "0 100 50 20 20\n"}, "normalised"),
        ({"gt/a.txt": "0 .5 .5 -.005 .2\n"}, "positive"),
        ({"gt/a.txt": "0 .5 .5 0 .2\n"}, "positive"),
        ({"base/a.txt": "0 .5 .5 .2 .2 7\n"}, "confidence"),  # e.g. a track id in the last column
        ({"base/a.txt": "0 .5 .5 .2 .2 nan\n"}, "finite"),
        ({"base/a.txt": "0.5 .5 .5 .2 .2 .9\n"}, "integer"),
        ({"base/a.txt": "-1 .5 .5 .2 .2 .9\n"}, "integer"),
        ({"base/a.txt": "cat .5 .5 .2 .2 .9\n"}, "integer index"),
        ({"base/a.txt": "0 x .5 .2 .2 .9\n"}, "not a number"),
        ({"base/a.txt": b"\xff\xfe\x00"}, "cannot read"),
        ({"base/zzz.txt": "0 .5 .5 .2 .2 .9\n"}, "without a matching image"),
        ({"gt/val/a.txt": "0 .5 .5 .2 .2\n"}, "without a matching image"),
        ({"img/sub/a.png": png(5, 5)}, "share the file stem"),
        ({"img/c.webp": b"RIFF"}, "JPEG and PNG"),
        ({"img/c.jpg": b"nope"}, "image size"),
    ],
)
def test_ambiguous_input_is_an_error(tmp_path, files, match):
    with pytest.raises(InputError, match=match):
        load(make(tmp_path, {**BASE, **files}))


@pytest.mark.parametrize(("folder", "label"), [("base", "baseline"), ("cand", "candidate")])
def test_directory_without_matches_is_an_error(tmp_path, capsys, folder, label):
    root = make(tmp_path, BASE)
    (root / folder / "a.txt").unlink()
    with pytest.raises(InputError, match=f"no {label} .txt file.*wrong directory, or the model detected nothing"):
        load(root)
    assert cli(root) == 2
    err = capsys.readouterr().err
    assert f"no {label} .txt file" in err and "detected nothing" in err
    for f in (root / "gt").rglob("*.txt"):
        f.unlink()
    with pytest.raises(InputError, match=r"no ground.truth .txt file.*\(wrong or empty directory\?\)"):
        load(root)


def test_hidden_files_count_and_only_macos_metadata_is_skipped(tmp_path):
    files = {
        **BASE,
        "img/.b.png": png(10, 10),  # a real, hidden image
        "gt/.b.txt": "0 .5 .5 .2 .2\n",
        "base/.b.txt": "0 .5 .5 .2 .2 .9\n",
        "img/._a.jpg": b"\x00\x05\x16\x07",  # AppleDouble companion of a.jpg
        "gt/._a.txt": b"\x00\x05\x16\x07",
    }
    ds, (base, cand), _ = load(make(tmp_path, files))
    assert set(ds.images) == {"a", "b", ".b"}
    assert sum(g.image_id == ".b" for g in ds.annotations) == sum(p.image_id == ".b" for p in base) == 1
    assert compare(ds, base, cand)["overall"]["regressed"] == 3


def test_genuine_dot_underscore_files_are_kept(tmp_path):
    files = {"img/a.png": png(9, 9), "img/._a.png": png(9, 9), "cand/a.txt": "0 .5 .5 .2 .2 .9"}
    for n in ("a", "._a"):
        files.update({f"gt/{n}.txt": "0 .5 .5 .2 .2", f"base/{n}.txt": "0 .5 .5 .2 .2 .9"})
    ds, (base, cand), _ = load(make(tmp_path, files))
    assert compare(ds, base, cand)["overall"]["regressed"] == 1


def _link(link: Path, target: Path) -> None:
    try:
        link.symlink_to(target, target_is_directory=target.is_dir())
    except OSError:  # Windows without the symlink privilege
        pytest.skip("symlinks not available")


def test_symlinked_directories_are_followed(tmp_path):
    root = make(tmp_path, {**BASE, "real/img/c.png": png(9, 9)})
    make(root, {"real/gt/c.txt": "0 .5 .5 .2 .2", "real/base/c.txt": "0 .5 .5 .2 .2 1", "real/cand/c.txt": ""})
    for d in ("img", "gt", "base", "cand"):
        _link(root / d / "linked", root / "real" / d)
    ds, (base, cand), _ = load(root)
    assert "c" in ds.images
    assert compare(ds, base, cand)["overall"]["regressed"] == 3


def test_link_cycles_and_broken_links_are_errors(tmp_path):
    root = make(tmp_path, BASE)
    _link(root / "img" / "loop", root / "img")
    with pytest.raises(InputError, match="reached twice"):
        load(root)
    (root / "img" / "loop").unlink()
    for name in ("img/gone.jpg", "cand/b.txt", "img/shard"):
        _link(root / name, root / "nowhere")
        with pytest.raises(InputError, match="broken link"):
            load(root)
        (root / name).unlink()


def test_unreadable_directory_is_an_error(tmp_path, monkeypatch):
    root = make(tmp_path, {**BASE, "img/sub/c.png": png(9, 9)})
    real = os.scandir

    def scandir(path):
        if str(path).endswith("sub"):
            raise PermissionError(13, "Permission denied", str(path))
        return real(path)

    monkeypatch.setattr(os, "scandir", scandir)
    with pytest.raises(InputError, match="cannot read directory"):
        load(root)


def test_uppercase_suffixes(tmp_path):
    files = {"img/a.JPG": jpeg(9, 9), "gt/a.TXT": "0 .5 .5 .2 .2", "base/a.TXT": "0 .5 .5 .2 .2 1", "cand/a.txt": ""}
    ds, (base, cand), _ = load(make(tmp_path, files))
    assert (len(ds.annotations), len(base), len(cand)) == (1, 1, 0)


def test_class_indices_are_exact(tmp_path):
    root = make(tmp_path, {**BASE, "gt/a.txt": "3.0 .5 .5 .2 .2\n", "base/a.txt": "3 .5 .5 .2 .2 .9\n"})
    ds, (base, _), _ = load(root)
    assert ds.annotations[0].category_id == base[0].category_id == 3
    make(root, {"gt/a.txt": "9007199254740993 .5 .5 .2 .2\n"})  # would round to ...992 as a float
    with pytest.raises(InputError, match="integer index"):
        load(root)


def test_class_confusion_gets_no_remap_advice(tmp_path):
    files: dict[str, str | bytes] = {}
    for i in range(40):
        files.update({f"img/{i}.png": png(50, 50), f"gt/{i}.txt": "0 .5 .5 .4 .4\n"})
        files.update({f"{d}/{i}.txt": "1 .5 .5 .4 .4 .9\n" for d in ("base", "cand")})
    ds, (base, cand), _ = load(make(tmp_path, files), ["cat", "dog"])
    text = " ".join(compare(ds, base, cand)["warnings"])
    assert "may be misaligned" in text and "same class order" in text
    assert "remap" not in text


def test_stems_are_literal_and_nested_layouts(tmp_path):
    files = {
        "img/x/001.png": png(10, 10),
        "img/y/1.png": png(10, 10),
        "gt/x/001.txt": "0 .5 .5 .2 .2\n",
        "gt/y/1.txt": "0 .5 .5 .4 .4\n",
        "gt/classes.txt": "cat\n",
        "base/001.txt": "0 .5 .5 .2 .2 .9\n",  # flat, as Ultralytics writes them
        "cand/x/001.txt": "0 .5 .5 .2 .2 .9\n",  # mirrored
    }
    root = make(tmp_path, files)
    ds, (base, cand), _ = load(root)
    assert set(ds.images) == {"001", "1"}
    assert [b.image_id for b in base + cand] == ["001", "001"]
    make(root, {"cand/001.txt": "0 .5 .5 .2 .2 .9\n"})
    with pytest.raises(InputError, match="more than one candidate file"):
        load(root)


def test_warnings_for_duplicates_and_score_floor(tmp_path):
    row = "0 0.5 0.5 0.2 0.4"
    root = make(tmp_path, {**BASE, "gt/a.txt": f"{row}\n{row}\n", "base/a.txt": f"{row} 0.9\n{row} 0.9\n"})
    ds, (base, _), warnings = load(root)
    assert len(ds.annotations) == 1 and len(base) == 2
    text = "\n".join(warnings)
    assert "ground truth: ignored 1 exact duplicate" in text
    assert "baseline: 1 exact duplicate row(s), kept" in text
    assert "baseline: the lowest score is 0.9" in text
    assert "candidate: the lowest score" not in text


def test_names_file_rules(tmp_path):
    f = tmp_path / "n.txt"
    f.write_text("﻿cat\nhot dog\n\n", encoding="utf-8")
    assert load_names(f) == ["cat", "hot dog"]
    for bad, match in [("", "no class names"), ("a\n\nb\n", "empty line"), ("a\na\n", "duplicate")]:
        f.write_text(bad)
        with pytest.raises(InputError, match=match):
            load_names(f)
    with pytest.raises(InputError, match="plain text"):
        load_names(tmp_path / "data.yaml")
    with pytest.raises(InputError, match="cannot read"):
        load_names(tmp_path / "missing.txt")
    with pytest.raises(InputError, match="not in --names"):
        load(make(tmp_path, BASE), ["cat"])


def test_cli_rejects_mixed_or_incomplete_input(tmp_path, capsys):
    root = make(tmp_path, {**BASE, "p.json": "[]", "n.txt": "a\nb\n", "empty/.keep": ""})
    d = {k: str(root / k) for k in ("gt", "base", "cand", "img", "p.json", "n.txt", "empty")}
    two = ["compare", "--baseline", d["base"], "--candidate", d["cand"]]
    cases = [
        (
            ["compare", "--gt", d["gt"], "--baseline", d["base"], "--candidate", d["p.json"], "--images", d["img"]],
            "all",
        ),
        (["compare", "--baseline", d["base"], "--candidate", str(root / "nope")], "directory not found"),
        ([*two, "--images", d["img"]], "needs --gt and --images"),
        ([*two, "--gt", d["gt"]], "needs --gt and --images"),
        ([*two, "--gt", d["gt"], "--images", d["p.json"]], "not a directory"),
        ([*two, "--gt", d["gt"], "--images", d["empty"]], "no JPEG or PNG"),
        (["compare", "--baseline", d["p.json"], "--candidate", d["p.json"], "--names", d["n.txt"]], "--names only"),
    ]
    for args, message in cases:
        assert main([*args, "--report", ""]) == 2
        assert message in capsys.readouterr().err


def test_same_result_as_coco_json_on_real_predictions(tmp_path):
    """500 COCO images, two real detectors, txt written with Ultralytics' '%g' precision."""

    def read(name):
        with gzip.open(FIX / name, "rt") as f:
            return json.load(f)

    gt, raw = read("gt.json.gz"), [read("baseline_800.json.gz"), read("candidate_320.json.gz")]
    cats = sorted(c["id"] for c in gt["categories"])
    ims = {im["id"]: im for im in gt["images"]}
    stem = {i: Path(im["file_name"]).stem for i, im in ims.items()}
    files: dict[str, str | bytes] = {f"img/{im['file_name']}": png(im["width"], im["height"]) for im in gt["images"]}

    def add(folder, rows, scored):
        for r in rows:
            im, (x, y, w, h) = ims[r["image_id"]], r["bbox"]
            W, H = im["width"], im["height"]
            vals = (cats.index(r["category_id"]), (x + w / 2) / W, (y + h / 2) / H, w / W, h / H)
            key = f"{folder}/{stem[r['image_id']]}.txt"
            files[key] = (
                files.get(key, "") + " ".join(f"{v:g}" for v in vals + ((r["score"],) if scored else ())) + "\n"
            )

    anns = [a for a in gt["annotations"] if not a["iscrowd"]]  # txt has no crowd flag and no segment area
    add("gt", anns, False)
    add("base", raw[0], True)
    add("cand", raw[1], True)
    ds, (base, cand), _ = load(make(tmp_path, files))
    got = compare(ds, base, cand)

    def boxes(rows):
        return [Box(stem[r["image_id"]], cats.index(r["category_id"]), *r["bbox"], r.get("score", 1.0)) for r in rows]

    ref_ds = Dataset(ds.images, ds.categories, boxes(anns))
    want = compare(ref_ds, boxes(raw[0]), boxes(raw[1]))
    assert want["overall"]["regressed"] > 100  # the comparison is not trivially empty
    for k, v in want["overall"].items():
        assert got["overall"][k] == pytest.approx(v, abs=2e-4 if "ap" in k else 0), k
    objects = {im["id"]: [o["status"] for o in im["objects"]] for im in want["images"]}
    assert {im["id"]: [o["status"] for o in im["objects"]] for im in got["images"]} == objects
