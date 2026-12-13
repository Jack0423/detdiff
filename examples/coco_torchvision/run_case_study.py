"""Reproduce the detdiff case study: torchvision Faster R-CNN MobileNetV3 at 800 px vs its 320 px low-latency variant.

Data: N images of COCO val2017 drawn with a fixed seed (manifest frozen in manifest.json before inference). Annotations: COCO, CC BY 4.0 (https://cocodataset.org/#termsofuse).
Images are downloaded at run time from images.cocodataset.org and are NOT redistributed by this repository.
Models: official torchvision COCO weights, loaded through torchvision's weights API (download.pytorch.org).

    pip install -r requirements.txt
    python run_case_study.py --coco-annotations path/to/instances_val2017.json --cache .cache --out out
    detdiff compare --gt out/gt.json --baseline out/baseline_800.json --candidate out/candidate_320.json ...
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import random
import re
import statistics
import time
import urllib.request
from pathlib import Path

import torch
import torchvision
from PIL import Image
from torchvision.models import detection
from torchvision.transforms.functional import to_tensor

MODELS = {
    "baseline_800": ("fasterrcnn_mobilenet_v3_large_fpn", "FasterRCNN_MobileNet_V3_Large_FPN_Weights"),
    "candidate_320": ("fasterrcnn_mobilenet_v3_large_320_fpn", "FasterRCNN_MobileNet_V3_Large_320_FPN_Weights"),
}


def make_subset(ann_path: Path, n: int, seed: int, out: Path) -> dict:
    coco = json.loads(ann_path.read_text())
    manifest = out / "manifest.json"
    if manifest.exists():  # frozen: never re-sample once inference has been run
        chosen = json.loads(manifest.read_text())["image_ids"]
    else:
        chosen = sorted(random.Random(seed).sample(sorted(im["id"] for im in coco["images"]), n))
        manifest.write_text(json.dumps({"source": "COCO val2017", "seed": seed, "n": n, "image_ids": chosen}))
    ids = set(chosen)
    images = sorted((im for im in coco["images"] if im["id"] in ids), key=lambda im: im["id"])
    gt = {
        "info": {
            "description": f"{len(images)} images of COCO val2017 (seeded random sample, see manifest.json); "
            "images, annotations and categories copied unchanged, only filtered to the sampled images",
            "source": "https://cocodataset.org",
            "license": "COCO annotations: Creative Commons Attribution 4.0 (CC BY 4.0), (c) COCO Consortium",
        },
        "licenses": coco["licenses"],
        "images": images,
        "annotations": [a for a in coco["annotations"] if a["image_id"] in ids],
        "categories": coco["categories"],
    }
    (out / "gt.json").write_text(json.dumps(gt))
    return gt


def fetch_images(images: list[dict], cache: Path) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    for im in images:
        name = str(im["file_name"])
        if not re.fullmatch(r"[0-9]{12}\.jpg", name):  # COCO val2017 naming; never a path
            raise SystemExit(f"unexpected image file name: {name!r}")
        dst = cache / name
        if dst.exists() and dst.stat().st_size > 0:
            continue
        url = im["coco_url"]
        if not url.startswith("http://images.cocodataset.org/"):
            raise SystemExit(f"unexpected image URL: {url}")
        tmp = dst.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=60) as r:  # noqa: S310 (fixed official host checked above)
            tmp.write_bytes(r.read())
        Image.open(tmp).verify()
        tmp.rename(dst)


def weight_sha256(weights: object) -> str:
    path = Path(torch.hub.get_dir()) / "checkpoints" / Path(weights.url).name  # type: ignore[attr-defined]
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_model(key: str, images: list[dict], cache: Path, threads: int) -> tuple[list[dict], list[float], dict]:
    builder, weights_name = MODELS[key]
    weights = getattr(detection, weights_name).COCO_V1
    model = getattr(detection, builder)(weights=weights).eval()  # torchvision defaults: score >= 0.05, 100 dets
    info = {
        "builder": builder,
        "weights": f"{weights_name}.COCO_V1",
        "url": weights.url,
        "sha256": weight_sha256(weights),
        "torchvision_reported_box_map": weights.meta["_metrics"]["COCO-val2017"]["box_map"],
    }
    torch.set_num_threads(threads)
    results, latency = [], []
    with torch.inference_mode():
        for im in images[:5]:  # warm-up, not timed
            model([to_tensor(Image.open(cache / im["file_name"]).convert("RGB"))])
        for im in images:
            x = to_tensor(Image.open(cache / im["file_name"]).convert("RGB"))
            t = time.perf_counter()
            (pred,) = model([x])
            latency.append(time.perf_counter() - t)
            for (x1, y1, x2, y2), label, score in zip(
                pred["boxes"].tolist(), pred["labels"].tolist(), pred["scores"].tolist()
            ):
                # torchvision COCO models predict COCO category ids directly (1..90, with gaps).
                results.append(
                    {
                        "image_id": im["id"],
                        "category_id": int(label),
                        "bbox": [round(x1, 2), round(y1, 2), round(x2 - x1, 2), round(y2 - y1, 2)],
                        "score": round(float(score), 5),
                    }
                )
    return results, latency, info


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--coco-annotations", type=Path, required=True, help="instances_val2017.json")
    ap.add_argument("--n", type=int, default=500)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--cache", type=Path, default=Path(".cache"))
    ap.add_argument("--out", type=Path, default=Path("out"))
    ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    gt = make_subset(a.coco_annotations, a.n, a.seed, a.out)
    fetch_images(gt["images"], a.cache / "val2017")
    meta = {
        "n_images": len(gt["images"]),
        "n_gt": len(gt["annotations"]),
        "torch": torch.__version__,
        "torchvision": torchvision.__version__,
        "python": platform.python_version(),
        "machine": f"{platform.system()} {platform.machine()}",
        "threads": a.threads,
        "timing": "batch 1, CPU, model forward only (incl. internal resize), after 5 warm-up images",
        "latency_s": {},
        "models": {},
    }
    for key in MODELS:
        res, lat, info = run_model(key, gt["images"], a.cache / "val2017", a.threads)
        (a.out / f"{key}.json").write_text(json.dumps(res))
        q = statistics.quantiles(lat, n=20)
        meta["latency_s"][key] = {"p50": round(statistics.median(lat), 4), "p95": round(q[18], 4)}
        meta["models"][key] = info
        print(key, len(res), "detections", meta["latency_s"][key])
    (a.out / "run_meta.json").write_text(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
