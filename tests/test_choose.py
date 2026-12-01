from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import choose
from choose import build_chosen, choose_hard, choose_proposed, choose_random, load_inputs

IDS = [f"id{i:03d}" for i in range(60)]


def test_random_repeatable():
    a = choose_random(IDS, 20, 16)
    assert a == choose_random(IDS[::-1], 20, 16)
    assert len(set(a)) == 20 and set(a) <= set(IDS)
    assert a != choose_random(IDS, 20, 17)


def clusters():
    ids = [f"id{i}" for i in range(9)]
    emb = np.repeat(np.eye(3), 3, axis=0)
    emb = emb + np.random.default_rng(0).normal(0, 0.01, emb.shape)
    hard = [1, 5, 2, 9, 1, 1, 0, 0, 3]
    return ids, emb, hard


def test_one_per_cluster():
    assert choose_proposed(*clusters(), 3, 16) == ["id3", "id1", "id8"]


def test_proposed_ignores_input_order():
    ids, emb, hard = clusters()
    got = choose_proposed(ids[::-1], emb[::-1], hard[::-1], 3, 16)
    assert got == ["id3", "id1", "id8"]


def test_tie_break():
    ids, emb, _ = clusters()
    assert choose_proposed(ids, emb, [1] * 9, 3, 16) == ["id0", "id3", "id6"]
    assert choose_hard(["b", "c", "a"], [1, 2, 1], 3) == ["c", "a", "b"]


def test_empty_cluster():
    with pytest.raises(ValueError, match="cụm"):
        choose_proposed(["a", "b", "c", "d"], np.ones((4, 2)), [1, 2, 3, 4], 3, 16)


@pytest.mark.parametrize("call", [
    lambda ids: choose_random(ids, 20, 16),
    lambda ids: choose_proposed(ids, np.eye(5), [0] * 5, 20, 16),
    lambda ids: choose_hard(ids, [0] * 5, 20),
])
def test_pool_too_small(call):
    with pytest.raises(ValueError, match="20"):
        call(list("abcde"))


def test_no_labels_used():
    source = Path(choose.__file__).read_text("utf-8")
    assert "group_id" not in source and "tracklet" not in source


def test_build_chosen():
    df = build_chosen(["a", "b"], ["b", "c"])
    assert df.values.tolist() == [["baseline", "1", "a"], ["baseline", "2", "b"],
                                  ["proposed", "1", "b"], ["proposed", "2", "c"]]
    assert list(df.columns) == ["method", "rank", "sample_id"]


def write_inputs(path, rows=3, ids=("a", "b", "c"), hard=("1", "2", "3")):
    np.save(path / "emb.npy", np.eye(3)[:rows])
    pd.DataFrame({"sample_id": ids, "hardness": hard}).to_csv(path / "scores.csv", index=False)


def test_load_inputs(tmp_path):
    write_inputs(tmp_path)
    ids, emb, hard = load_inputs(tmp_path, ["c", "a", "b"])
    assert ids == ["a", "b", "c"] and emb.shape == (3, 3) and hard == [1, 2, 3]


@pytest.mark.parametrize("change,pool", [
    ({"rows": 2}, ["a", "b", "c"]),           # số vector khác số điểm
    ({}, ["a", "b"]),                          # kho đổi sau khi chạy features
    ({"hard": ("1", "nan", "3")}, ["a", "b", "c"]),
])
def test_load_inputs_rejects(tmp_path, change, pool):
    write_inputs(tmp_path, **change)
    with pytest.raises(ValueError, match="features.py"):
        load_inputs(tmp_path, pool)


def test_random_never_repeats():
    assert sorted(choose_random(IDS, 60, 16)) == IDS  # rút hết kho: trùng là lộ ngay


def test_proposed_order_on_unclear_clusters():
    # Dữ liệu không có cụm rõ: k-means dễ đổi kết quả nếu thứ tự ảnh đổi.
    rng = np.random.default_rng(3)
    emb, hard = rng.normal(size=(60, 8)), list(rng.random(60))
    expected = choose_proposed(IDS, emb, hard, 20, 16)
    for seed in range(5):
        p = np.random.default_rng(seed).permutation(60)
        assert choose_proposed([IDS[i] for i in p], emb[p], [hard[i] for i in p], 20, 16) == expected
