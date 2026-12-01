from itertools import combinations

import pandas as pd
import pytest
from PIL import Image

from common import read_csv
from review import (agreement, export, flag, make_sheets, page, second_sheets, write_new_sheets)

IDS = [f"kitti-0001-{i:06d}" for i in range(37)]
# baseline 0..19, proposed 17..36: ba ảnh chung, tức 3 cặp chung
CHOSEN = pd.DataFrame(
    [("baseline", str(r + 1), IDS[r]) for r in range(20)]
    + [("proposed", str(r + 1), IDS[17 + r]) for r in range(20)],
    columns=["method", "rank", "sample_id"])
MANIFEST = pd.DataFrame({"sample_id": IDS, "group_id": ["0001"] * 20 + ["0002"] * 17,
                         "role": "pool", "rights_status": "allowed"})


def filled(answer="false"):
    images, pairs, key = make_sheets(CHOSEN, 16)
    return images.assign(hard=answer), pairs.assign(near_duplicate=answer), key


def test_blind():
    images, pairs, key = make_sheets(CHOSEN, 16)
    assert list(images.columns) == ["code", "hard"]
    assert list(pairs.columns) == ["pair_code", "left_code", "right_code", "near_duplicate"]
    text = images.to_csv() + pairs.to_csv()
    for leak in ("method", "sample_id", "rank", "kitti", "0001", "baseline", "proposed"):
        assert leak not in text
    assert key.sort_values("code").sample_id.tolist() != IDS


def test_answers_start_blank():
    images, pairs, _ = make_sheets(CHOSEN, 16)
    assert set(images.hard) == {""} and set(pairs.near_duplicate) == {""}


def test_sheets_repeatable():
    for a, b in zip(make_sheets(CHOSEN, 16), make_sheets(CHOSEN, 16)):
        assert a.equals(b)


def test_shared_once():
    images, pairs, key = make_sheets(CHOSEN, 16)
    assert len(images) == 37 and images.code.is_unique and key.sample_id.is_unique
    assert len(pairs) == 190 + 190 - 3
    selected, out = export(CHOSEN, *filled(), MANIFEST)
    shared = {frozenset(p) for p in combinations(IDS[17:20], 2)}
    for method in ("baseline", "proposed"):
        assert set(IDS[17:20]) <= set(selected[selected.method == method].sample_id)
        got = {frozenset(p) for p in out[out.method == method][["left_id", "right_id"]].values}
        assert shared <= got


def test_all_pairs():
    _, out = export(CHOSEN, *filled(), MANIFEST)
    for method in ("baseline", "proposed"):
        ids = CHOSEN[CHOSEN.method == method].sample_id
        got = [frozenset(p) for p in out[out.method == method][["left_id", "right_id"]].values]
        assert len(got) == 190 and set(got) == {frozenset(p) for p in combinations(ids, 2)}


def test_export_columns_and_scene():
    selected, out = export(CHOSEN, *filled(), MANIFEST)
    assert list(selected.columns) == ["method", "rank", "sample_id", "verified", "reference", "scene_id"]
    assert list(out.columns) == ["method", "left_id", "right_id", "near_duplicate", "reference"]
    assert selected.scene_id.tolist() == ["0001"] * 20 + ["0001"] * 3 + ["0002"] * 17
    assert set(selected.reference) == {"evidence/review_images.csv"}
    assert set(out.reference) == {"evidence/review_pairs.csv"}


def test_answers_land_on_right_image_and_pair():
    images, pairs, key = filled()
    code = dict(zip(key.sample_id, key.code))
    images.loc[images.code == code[IDS[5]], "hard"] = "true"
    want = {code[IDS[2]], code[IDS[9]]}
    hit = [{a, b} == want for a, b in zip(pairs.left_code, pairs.right_code)]
    pairs.loc[hit, "near_duplicate"] = "true"
    selected, out = export(CHOSEN, images, pairs, key, MANIFEST)
    assert selected[selected.verified == "true"].sample_id.tolist() == [IDS[5]]
    yes = out[out.near_duplicate == "true"]
    assert len(yes) == 1 and set(yes.iloc[0][["left_id", "right_id"]]) == {IDS[2], IDS[9]}


def test_blank_rejected():
    images, pairs, key = filled()
    code = images.code[4]
    images.loc[4, "hard"] = " "
    with pytest.raises(ValueError, match=code):
        export(CHOSEN, images, pairs, key, MANIFEST)


def test_tampered_sheet_rejected():
    images, pairs, key = filled()
    with pytest.raises(ValueError, match="không khớp"):
        export(CHOSEN, images.iloc[1:], pairs, key, MANIFEST)
    swapped = pairs.copy()
    swapped.loc[0, "left_code"] = swapped.loc[5, "left_code"]
    swapped.loc[0, "right_code"] = swapped.loc[6, "right_code"]
    with pytest.raises(ValueError, match="không khớp"):
        export(CHOSEN, images, swapped, key, MANIFEST)


def test_stale_key_rejected():
    images, pairs, key = filled()
    stale = key.assign(sample_id=key.sample_id[::-1].values)
    with pytest.raises(ValueError, match="không khớp"):
        export(CHOSEN, images, pairs, stale, MANIFEST)


def test_resorted_sheet_accepted():  # người dùng sắp lại dòng trong Excel
    images, pairs, key = filled()
    a = export(CHOSEN, images[::-1], pairs.sample(frac=1, random_state=1), key, MANIFEST)
    b = export(CHOSEN, images, pairs, key, MANIFEST)
    assert a[0].equals(b[0]) and a[1].equals(b[1])


def test_excel_bool(tmp_path):
    path = tmp_path / "s.csv"
    path.write_bytes("code,hard\r\nI01,TRUE\r\nI02, False \r\n".encode("utf-8-sig"))
    assert [flag(v, "x") for v in read_csv(path).hard] == ["true", "false"]
    with pytest.raises(ValueError, match="I03"):
        flag("x", "I03")


def test_no_overwrite(tmp_path):
    images, pairs, _ = make_sheets(CHOSEN, 16)
    write_new_sheets(images, pairs, tmp_path, "review")
    write_new_sheets(images, pairs, tmp_path, "review")  # còn trống thì ghi lại được
    one = images.copy()
    one.loc[0, "hard"] = "true"
    one.to_csv(tmp_path / "review_images.csv", index=False)
    with pytest.raises(FileExistsError):
        write_new_sheets(images, pairs, tmp_path, "review")


def test_no_overwrite_when_only_pairs_filled(tmp_path):
    images, pairs, _ = make_sheets(CHOSEN, 16)
    write_new_sheets(images, pairs, tmp_path, "review")
    pairs.assign(near_duplicate="false").to_csv(tmp_path / "review_pairs.csv", index=False)
    with pytest.raises(FileExistsError):
        write_new_sheets(images, pairs, tmp_path, "review")


def test_second_sheets_blank_subset():
    images, pairs, _ = filled("true")
    images2, pairs2 = second_sheets(images, pairs)
    assert len(images2) == 10 and len(pairs2) == 20
    assert set(images2.hard) == {""} and set(pairs2.near_duplicate) == {""}
    assert set(images2.code) <= set(images.code) and set(pairs2.pair_code) <= set(pairs.pair_code)


def test_second_needs_finished_first():
    images, pairs, _ = filled("true")
    images.loc[0, "hard"] = ""
    with pytest.raises(ValueError, match=images.code[0]):
        second_sheets(images, pairs)


def test_agreement():
    first = pd.DataFrame({"code": [f"I{i:02d}" for i in range(12)], "hard": ["true"] * 12})
    second = first.iloc[2:].copy()
    second.iloc[0, 1] = "FALSE"
    assert agreement(first, second[::-1], "hard") == (9, 10)
    second.iloc[1, 1] = ""
    with pytest.raises(ValueError, match="I03"):
        agreement(first, second, "hard")


def test_page_is_offline_and_blind(tmp_path):
    images, pairs, key = make_sheets(CHOSEN, 16)
    for name in IDS:
        Image.new("RGB", (40, 12), "red").save(tmp_path / f"{name}.png")
    html = page(images, pairs, key, tmp_path, "review")
    for leak in ("kitti", "baseline", "proposed", "http://", "https://", str(tmp_path)):
        assert leak not in html
    assert html.count("data:image/jpeg;base64,") == 37
