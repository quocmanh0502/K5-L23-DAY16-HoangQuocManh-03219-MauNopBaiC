import pandas as pd
import pytest
from PIL import Image

from choose import choose_random
from evaluate import contact_sheet, metrics, random_scene_counts, report, sheet_folder

IDS = [f"id{i:02d}" for i in range(40)]
MANIFEST = pd.DataFrame({"sample_id": IDS, "group_id": ["s%d" % (i // 8) for i in range(40)],
                         "role": "pool", "rights_status": "allowed", "share_allowed": "no"})


def selected():
    rows = [("baseline", i, "true" if i < 1 else "false", "s0") for i in range(4)]
    rows += [("proposed", 8 * i, "true" if i < 3 else "false", f"s{i}") for i in range(4)]
    return pd.DataFrame([(m, str(n % 4 + 1), IDS[i], v, "r", s)
                         for n, (m, i, v, s) in enumerate(rows)],
                        columns=["method", "rank", "sample_id", "verified", "reference", "scene_id"])


def pairs():
    rows = [("baseline", "true")] * 5 + [("baseline", "false")] + [("proposed", "false")] * 6
    return pd.DataFrame([(m, "a", "b", v, "r") for m, v in rows],
                        columns=["method", "left_id", "right_id", "near_duplicate", "reference"])


def test_metrics():
    df = metrics(selected(), pairs(), 5).set_index("method")
    assert df.loc["baseline"].tolist() == [1, 5, 5, 6, 1, 4]
    assert df.loc["proposed"].tolist() == [4, 5, 0, 6, 3, 4]
    assert list(df.columns) == ["scenes", "pool_scenes", "near_duplicates", "pairs", "hard", "images"]


def test_unknown_scene_not_counted():
    df = selected()
    df.loc[df.method == "proposed", "scene_id"] = ["s0", "unknown", "unknown", "s1"]
    assert metrics(df, pairs(), 5).set_index("method").loc["proposed", "scenes"] == 2


def test_random_counts():
    counts = random_scene_counts(MANIFEST, 4)
    assert len(counts) == 1000 and counts == random_scene_counts(MANIFEST, 4)
    scene = dict(zip(MANIFEST.sample_id, MANIFEST.group_id))
    for seed in (0, 16, 999):
        assert counts[seed] == len({scene[i] for i in choose_random(IDS, 4, seed)})


def test_random_counts_pool_only():
    df = MANIFEST.copy()
    df.loc[df.group_id != "s4", "role"] = "excluded"
    assert set(random_scene_counts(df, 4, 20)) == {1}


def test_report_numbers():
    text = report(metrics(selected(), pairs(), 5), [1, 4, 4, 5], 2, {"ảnh": (9, 10), "cặp": (19, 20)})
    for part in ("1/5", "4/5", "5/6", "0/6", "1/4", "3/4", "9/10", "19/20"):
        assert part in text
    assert "ít hơn: 1, bằng: 2, nhiều hơn: 1" in text
    assert "Chỉ độ khó: 2" in text
    assert "Nhãn che khuất KITTI: không dùng" in text


def test_report_without_second_review():
    assert "chưa duyệt lần 2" in report(metrics(selected(), pairs(), 5), [1], 2, {})


def test_contact_sheet(tmp_path):
    ids = IDS[:4]
    for i in ids:
        Image.new("RGB", (124, 37), "red").save(tmp_path / f"{i}.png")
    sheet = contact_sheet(ids, tmp_path)
    assert sheet.width > 0 and sheet.getpixel((sheet.width // 4, 40)) == (255, 0, 0)


@pytest.mark.parametrize("share,folder", [("yes", "evidence"), ("no", "work"), ("review", "work")])
def test_images_only_shared_when_allowed(share, folder):
    manifest = MANIFEST.assign(share_allowed="yes")
    manifest.loc[manifest.sample_id == IDS[8], "share_allowed"] = share
    assert sheet_folder(selected(), manifest).name == folder
