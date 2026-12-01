import math

import numpy as np
import pandas as pd
import pytest
import torch
from PIL import Image

import features
from features import hardness, keep_scores, normalize, pool_images, run


def test_hardness():
    assert hardness([]) == 0.0
    assert hardness([0.5]) == pytest.approx(1.0)
    assert hardness([1.0]) == pytest.approx(0.0)
    assert hardness([0.5, 0.75]) == pytest.approx(1.5)
    assert not math.isnan(hardness([]))


def test_keep_scores():  # COCO: 1 person 2 bicycle 3 car 4 motorcycle 6 bus 8 truck
    assert keep_scores([1, 3, 5, 8], [0.9, 0.04, 0.9, 0.05]) == [0.9, 0.05]
    assert keep_scores([1, 2, 3, 4, 6, 8], [0.5] * 6) == [0.5] * 6


def test_normalize():
    assert np.allclose(normalize(np.array([[3.0, 4.0]])), [[0.6, 0.8]])


def fake_pool(tmp_path, ids=("b", "a"), role="pool"):
    rows = []
    for name in ids:
        path = tmp_path / f"{name}.png"
        Image.new("RGB", (64, 32), "red").save(path)
        rows.append({"sample_id": name, "role": role, "rights_status": "allowed",
                     "checksum": features.sha256(path)})
    return pd.DataFrame(rows)


def test_pool_sorted_by_id(tmp_path):
    assert [p.stem for p in pool_images(fake_pool(tmp_path), tmp_path)] == ["a", "b"]


def test_pool_empty_tells_confirm(tmp_path):
    with pytest.raises(ValueError, match="confirm"):
        pool_images(fake_pool(tmp_path, role="excluded"), tmp_path)


def test_pool_missing_image_named(tmp_path):
    df = fake_pool(tmp_path)
    (tmp_path / "a.png").unlink()
    with pytest.raises(ValueError, match="a.png"):
        pool_images(df, tmp_path)


def test_pool_changed_image_named(tmp_path):
    df = fake_pool(tmp_path)
    Image.new("RGB", (64, 32), "blue").save(tmp_path / "b.png")
    with pytest.raises(ValueError, match="b.png"):
        pool_images(df, tmp_path)


class FakeBackbone(torch.nn.Module):
    def forward(self, x):
        return torch.ones(len(x), 2048)


class FakeDetector(torch.nn.Module):
    def forward(self, images):
        return [{"labels": torch.tensor([3, 5]), "scores": torch.tensor([0.5, 0.5])}]


def test_run_shapes_and_order(tmp_path):
    paths = pool_images(fake_pool(tmp_path), tmp_path)
    emb, scores = run(paths, FakeBackbone(), FakeDetector(), "cpu")
    assert emb.shape == (2, 2048)
    assert np.allclose(np.linalg.norm(emb, axis=1), 1)
    assert list(scores.columns) == ["sample_id", "hardness"]
    assert list(scores.sample_id) == ["a", "b"]
    assert scores.hardness.tolist() == pytest.approx([1.0, 1.0])


def test_cuda_oom_falls_back(monkeypatch):
    calls = []

    def flaky(device):
        calls.append(device)
        if device == "cuda":
            raise torch.cuda.OutOfMemoryError("full")
        return "ok"

    assert features.with_fallback(flaky, "cuda") == "ok"
    assert calls == ["cuda", "cpu"]


def test_preprocess_sees_whole_wide_image():
    # Ảnh KITTI dẹt: đổi phần mép trái/phải phải làm đổi đầu vào của ResNet.
    plain = Image.new("RGB", (1242, 375), "gray")
    edges = plain.copy()
    edges.paste("white", (0, 0, 150, 375))
    edges.paste("black", (1092, 0, 1242, 375))
    a, b = features.preprocess(plain), features.preprocess(edges)
    assert a.shape == (3, 224, 741)  # 1242 * 224 / 375 = 741,9, torchvision làm tròn xuống
    assert (a[:, :, :50] != b[:, :, :50]).all()
    assert (a[:, :, -50:] != b[:, :, -50:]).all()
