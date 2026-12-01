"""Tính embedding (ResNet50) và điểm khó (Faster R-CNN) cho mọi ảnh trong kho."""
import hashlib
import sys

import numpy as np
import pandas as pd
import torch
from PIL import Image
from torchvision.models import ResNet50_Weights, resnet50
from torchvision.models.detection import (
    FasterRCNN_ResNet50_FPN_Weights, fasterrcnn_resnet50_fpn,
)
from torchvision.transforms import functional as TF

from common import IMAGES, MANIFEST, WORK, read_csv, write_csv

# Mã COCO: person, bicycle, car, motorcycle, bus, truck
CLASSES = {1, 2, 3, 4, 6, 8}
MIN_SCORE = 0.05


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def keep_scores(labels, scores):
    return [s for label, s in zip(labels, scores) if label in CLASSES and s >= MIN_SCORE]


def hardness(scores):
    """Tổng độ bất định: s = 0,5 góp 1 điểm; s = 0 hoặc 1 góp 0 điểm."""
    return float(sum(1 - abs(2 * s - 1) for s in scores))


def normalize(x):
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def pool_images(manifest, image_dir):
    """Ảnh role=pool đã được phép dùng, sắp theo sample_id, kiểm đúng checksum."""
    pool = manifest[(manifest.role == "pool") & (manifest.rights_status == "allowed")]
    if pool.empty:
        raise ValueError("Kho trống. Hãy chạy prepare.py confirm sau khi kiểm quyền")
    paths = []
    for row in pool.sort_values("sample_id").itertuples():
        path = image_dir / f"{row.sample_id}.png"
        if not path.exists():
            raise ValueError(f"Thiếu ảnh {path.name}")
        if sha256(path) != row.checksum:
            raise ValueError(f"{path.name} khác checksum trong manifest")
        paths.append(path)
    return paths


def load_models():
    backbone = resnet50(weights=ResNet50_Weights.IMAGENET1K_V2)
    backbone.fc = torch.nn.Identity()
    detector = fasterrcnn_resnet50_fpn(
        weights=FasterRCNN_ResNet50_FPN_Weights.COCO_V1, box_score_thresh=MIN_SCORE)
    return backbone, detector


def preprocess(image):
    """Cạnh ngắn về 224, giữ tỷ lệ và không cắt, để ảnh KITTI dẹt không mất hai bên."""
    x = TF.to_tensor(TF.resize(image, 224, antialias=True))
    return TF.normalize(x, [0.485, 0.456, 0.406], [0.229, 0.224, 0.225])


@torch.inference_mode()
def run(paths, backbone, detector, device):
    backbone, detector = backbone.to(device).eval(), detector.to(device).eval()
    vectors, rows = [], []
    for i, path in enumerate(paths, 1):
        with Image.open(path) as file:
            image = file.convert("RGB")
        vectors.append(backbone(preprocess(image).unsqueeze(0).to(device))[0].cpu().numpy())
        found = detector([TF.to_tensor(image).to(device)])[0]
        scores = keep_scores(found["labels"].tolist(), found["scores"].tolist())
        rows.append({"sample_id": path.stem, "hardness": hardness(scores)})
        if i % 50 == 0 or i == len(paths):
            print(f"{i}/{len(paths)} ảnh", flush=True)
    return normalize(np.stack(vectors)), pd.DataFrame(rows)


def with_fallback(job, device):
    try:
        return job(device)
    except torch.cuda.OutOfMemoryError:
        print("GPU hết bộ nhớ, chạy lại toàn bộ bằng CPU", flush=True)
    torch.cuda.empty_cache()
    return job("cpu")


def main():
    try:
        paths = pool_images(read_csv(MANIFEST), IMAGES)
        backbone, detector = load_models()
        device = "cuda" if torch.cuda.is_available() else "cpu"
        emb, scores = with_fallback(lambda d: run(paths, backbone, detector, d), device)
    except (ValueError, OSError) as error:
        sys.exit(f"LỖI: {error}")
    WORK.mkdir(exist_ok=True)
    np.save(WORK / "emb.npy", emb)
    write_csv(scores, WORK / "scores.csv")
    print(f"Đã lưu {emb.shape[0]} vector {emb.shape[1]} chiều và điểm khó vào work/")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
