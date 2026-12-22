"""Reproduce the INT8 case study: build the dataset and quantize an exported YOLO11n ONNX model with ONNX Runtime.

    pip install -r requirements.txt
    yolo export model=yolo11n.pt format=onnx
    python prepare.py --model yolo11n.onnx --out work

Writes a YOLO dataset (500 evaluation images, box-only labels), names.txt, data.yaml and two INT8 models:
  int8_all.onnx    every operator ONNX Runtime can quantize, including the box/score decoding at the end of the graph
  int8_head.onnx   the same settings, but the decoding after the last convolutions stays in float
Both use 200 calibration images that are not evaluation images. Then follow the commands in
docs/case-studies/yolo11n-fp32-vs-int8.md. This script does not import Ultralytics.

Data: COCO val2017. Annotations (c) COCO Consortium, CC BY 4.0. Images are downloaded from images.cocodataset.org and are
not redistributed by this repository.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import onnx
from onnxruntime.quantization import CalibrationDataReader, QuantFormat, QuantType, quantize_static
from onnxruntime.quantization.shape_inference import quant_pre_process
from PIL import Image

HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parents[1] / "tests" / "fixtures" / "coco_val2017_500" / "gt.json.gz"
SIZE = 640


def fetch(name: str, folder: Path) -> Path:
    if not re.fullmatch(r"[0-9]{12}\.jpg", name):  # COCO val2017 naming; never a path
        raise SystemExit(f"unexpected image file name: {name!r}")
    dst = folder / name
    if not dst.exists():
        tmp = dst.with_suffix(".part")
        with urllib.request.urlopen(f"http://images.cocodataset.org/val2017/{name}", timeout=60) as r:  # noqa: S310
            tmp.write_bytes(r.read())
        with Image.open(tmp) as im:
            im.verify()
        tmp.rename(dst)
    return dst


def write_dataset(gt: dict, root: Path) -> None:
    """Box-only YOLO labels: class indices are the positions of the 80 categories; crowd regions are dropped."""
    labels = root / "labels" / "val"
    labels.mkdir(parents=True, exist_ok=True)
    cats = sorted(gt["categories"], key=lambda c: c["id"])
    index = {c["id"]: i for i, c in enumerate(cats)}
    rows: dict[int, list[str]] = {im["id"]: [] for im in gt["images"]}
    sizes = {im["id"]: (im["width"], im["height"]) for im in gt["images"]}
    for a in gt["annotations"]:
        if a.get("iscrowd"):
            continue
        (x, y, w, h), (iw, ih) = a["bbox"], sizes[a["image_id"]]
        box = ((x + w / 2) / iw, (y + h / 2) / ih, w / iw, h / ih)
        rows[a["image_id"]].append(f"{index[a['category_id']]} " + " ".join(f"{v:.8f}" for v in box))
    for im in gt["images"]:
        (labels / im["file_name"]).with_suffix(".txt").write_text("".join(r + "\n" for r in rows[im["id"]]))
    names = [c["name"] for c in cats]
    (root / "names.txt").write_text("\n".join(names) + "\n")
    lines = [f"path: {json.dumps(str(root.resolve()))}", "train: images/val", "val: images/val", "names:"]
    (root / "data.yaml").write_text("\n".join(lines + [f"  {i}: {json.dumps(n)}" for i, n in enumerate(names)]) + "\n")


def letterbox(path: Path) -> np.ndarray:
    """Centered 640x640 letterbox with gray padding, RGB, 0..1: the preprocessing used for exported models."""
    with Image.open(path) as im:
        rgb = im.convert("RGB")
    scale = min(SIZE / rgb.width, SIZE / rgb.height)
    w, h = round(rgb.width * scale), round(rgb.height * scale)
    canvas = Image.new("RGB", (SIZE, SIZE), (114, 114, 114))
    canvas.paste(rgb.resize((w, h), Image.Resampling.BILINEAR), ((SIZE - w) // 2, (SIZE - h) // 2))
    return (np.asarray(canvas, dtype=np.float32) / 255).transpose(2, 0, 1)[None]


class Images(CalibrationDataReader):
    def __init__(self, paths: list[Path], input_name: str) -> None:
        self.items = ({input_name: letterbox(p)} for p in paths)

    def get_next(self) -> dict | None:
        return next(self.items, None)


def decoding_nodes(model: onnx.ModelProto) -> list[str]:
    """Names of all nodes that only depend on the detection head's final convolutions (reshape, DFL, sigmoid, concat)."""
    final = re.compile(r"/model\.\d+/cv[23]\.\d/cv[23]\.\d\.2/Conv")
    tensors = {o for n in model.graph.node if final.fullmatch(n.name) for o in n.output}
    if len(tensors) != 6:  # box and class branch at three scales
        raise SystemExit(f"expected 6 final head convolutions, found {len(tensors)}: not a YOLO11 detection export?")
    names = []
    for n in model.graph.node:  # topologically sorted
        if any(i in tensors for i in n.input):
            tensors.update(n.output)
            names.append(n.name)
    return names


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", type=Path, required=True, help="FP32 ONNX export of yolo11n")
    ap.add_argument("--out", type=Path, default=Path("work"))
    a = ap.parse_args()
    gt = json.loads(gzip.decompress(FIXTURE.read_bytes()))
    calibration = json.loads((HERE / "calibration_ids.json").read_text())["image_ids"]
    if set(calibration) & {im["id"] for im in gt["images"]}:
        raise SystemExit("calibration images overlap the evaluation images")
    val, cal = a.out / "dataset" / "images" / "val", a.out / "calibration"
    val.mkdir(parents=True, exist_ok=True)
    cal.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda im: fetch(im["file_name"], val), gt["images"]))
        paths = list(pool.map(lambda i: fetch(f"{i:012d}.jpg", cal), calibration))
    write_dataset(gt, a.out / "dataset")

    prepared = a.out / "prepared.onnx"
    quant_pre_process(str(a.model), str(prepared))
    model = onnx.load(str(prepared))
    skip = decoding_nodes(model)
    print(f"{len(skip)} decoding nodes stay in float in int8_head.onnx")
    for name, exclude in (("int8_all", []), ("int8_head", skip)):
        quantize_static(
            str(prepared),
            str(a.out / f"{name}.onnx"),
            Images(paths, model.graph.input[0].name),
            quant_format=QuantFormat.QDQ,
            activation_type=QuantType.QUInt8,
            weight_type=QuantType.QInt8,
            per_channel=True,
            nodes_to_exclude=exclude,
        )
        print("wrote", a.out / f"{name}.onnx")


if __name__ == "__main__":
    main()
