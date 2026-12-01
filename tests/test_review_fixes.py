"""Tái hiện các lỗi do lượt review độc lập tìm ra."""
import os
import zipfile

import pandas as pd
import pytest
from PIL import Image

import choose
import evaluate
import prepare
import review
from common import write_csv
from test_review import CHOSEN, IDS, MANIFEST, filled
from test_validate import Case
from validate import validate

OTHER = CHOSEN.replace({IDS[0]: "kitti-0001-000000b"})
MANIFEST2 = pd.concat([MANIFEST, MANIFEST.iloc[[0]].assign(sample_id="kitti-0001-000000b")])


def test_i1_old_answers_rejected_for_new_list():
    images, pairs, _ = filled()
    _, _, key = review.make_sheets(OTHER, 16)
    with pytest.raises(ValueError, match="không khớp"):
        review.export(OTHER, images, pairs, key, MANIFEST2)


def test_i1_codes_do_not_depend_on_row_order():
    a, b = review.make_sheets(CHOSEN, 16)[2], review.make_sheets(CHOSEN[::-1], 16)[2]
    assert a.equals(b)


def test_i2_second_review_must_match_first():
    images, pairs, _ = filled()
    images2, pairs2 = review.second_sheets(images, pairs)
    images2, pairs2 = images2.assign(hard="false"), pairs2.assign(near_duplicate="false")
    assert review.consistency(images, pairs, images2, pairs2) == {"ảnh": (10, 10), "cặp": (20, 20)}
    with pytest.raises(ValueError, match="lần 2"):
        review.consistency(images, pairs, images2.iloc[:2], pairs2)
    old = images2.assign(code=images2.code.str[:-1] + "z")
    with pytest.raises(ValueError, match="lần 2"):
        review.consistency(images, pairs, old, pairs2)


def test_i2_second_sample_ignores_row_order():
    images, pairs, _ = filled()
    a = review.second_sheets(images, pairs)
    b = review.second_sheets(images[::-1], pairs[::-1])
    assert a[0].equals(b[0]) and a[1].equals(b[1])


@pytest.mark.parametrize("table,col,value", [("selected", "verified", "FALSE"),
                                             ("pairs", "near_duplicate", "true")])
def test_i3_i4_exported_tables_must_match_sheets(table, col, value):
    images, pairs, key = filled()
    selected, out = review.export(CHOSEN, images, pairs, key, MANIFEST)
    review.check_exported(selected, out, images, pairs, key, MANIFEST)
    tables = {"selected": selected, "pairs": out}
    tables[table].loc[3, col] = value
    with pytest.raises(ValueError, match="export"):
        review.check_exported(selected, out, images, pairs, key, MANIFEST)


def test_i4_locked_file_leaves_both_unchanged(tmp_path, monkeypatch):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    a.write_text("old a"), b.write_text("old b")
    real = os.replace

    def locked(src, dst):
        if str(dst).endswith("b.csv"):
            raise PermissionError("locked")
        return real(src, dst)

    monkeypatch.setattr(review.os, "replace", locked)
    with pytest.raises(PermissionError):
        review.write_together({a: pd.DataFrame({"x": [1]}), b: pd.DataFrame({"x": [2]})})
    assert a.read_text() == "old a" and b.read_text() == "old b"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.csv", "b.csv"]


def submission(tmp_path):
    """Bài giả đã duyệt xong, có đủ phiếu và khóa."""
    case = Case()
    chosen = case.selected[["method", "rank", "sample_id"]]
    images, pairs, key = review.make_sheets(chosen, 16)
    images, pairs = images.assign(hard="true"), pairs.assign(near_duplicate="false")
    case.selected, case.pairs = review.export(chosen, images, pairs, key, case.manifest)
    root = case.write(tmp_path)
    for name, df in (("review_images", images), ("review_pairs", pairs), ("key", key)):
        write_csv(df, root / f"evidence/{name}.csv")
    return root, images


def test_i4_validate_accepts_matching_sheets(tmp_path):
    assert validate(submission(tmp_path)[0]) == []


def test_i4_validate_catches_edited_sheet(tmp_path):
    root, images = submission(tmp_path)
    write_csv(images.assign(hard="false"), root / "evidence/review_images.csv")
    assert any("export" in e for e in validate(root))


def test_i8_validate_needs_key(tmp_path):
    root, _ = submission(tmp_path)
    (root / "evidence/key.csv").unlink()
    assert any("key.csv" in e for e in validate(root))


def test_i5_choose_refuses_to_change_list_under_review(tmp_path):
    path, sheet = tmp_path / "chosen.csv", tmp_path / "review_images.csv"
    choose.write_chosen(CHOSEN, path, sheet)
    choose.write_chosen(OTHER, path, sheet)  # chưa có phiếu thì được đổi
    sheet.write_text("code,hard\n")
    choose.write_chosen(OTHER, path, sheet)  # giống hệt thì được chạy lại (demo)
    with pytest.raises(FileExistsError):
        choose.write_chosen(CHOSEN, path, sheet)


def test_i6_shared_images_removed_when_not_allowed(tmp_path):
    evidence, work = tmp_path / "evidence", tmp_path / "work"
    images = tmp_path / "images"
    for d in (evidence, work, images):
        d.mkdir()
    Image.new("RGB", (124, 37), "red").save(images / "a.png")
    df = pd.DataFrame({"method": ["baseline", "proposed"], "sample_id": ["a", "a"]})
    other = evidence / "other.jpg"
    other.write_bytes(b"x")
    evaluate.save_sheets(df, evidence, images, evidence)
    assert (evidence / "selected_baseline.jpg").exists()
    evaluate.save_sheets(df, work, images, evidence)
    assert (work / "selected_proposed.jpg").exists()
    assert [p.name for p in evidence.iterdir()] == ["other.jpg"]


def test_contact_sheet_has_attribution():
    assert "KITTI" in evaluate.CREDIT and "CC BY-NC-SA 3.0" in evaluate.CREDIT


def test_i7_blocked_stays_excluded():
    df = pd.DataFrame({"sample_id": ["a", "b"], "rights_status": ["blocked", "review"],
                       "role": ["excluded", "excluded"], "share_allowed": ["no", "review"],
                       "rights_checked_by": ["", ""], "rights_checked_on": ["", ""]})
    out = prepare.confirm_rights(df, "A", "2026-12-01", "yes")
    assert out.iloc[0].tolist() == df.iloc[0].tolist()
    assert out.iloc[1].rights_status == "allowed" and out.iloc[1].role == "pool"
    again = prepare.confirm_rights(out, "A", "2026-12-02", "no")
    assert again.iloc[1].share_allowed == "no"


@pytest.mark.parametrize("error", [NotImplementedError, RuntimeError, OSError])
def test_unreadable_zip_is_named(tmp_path, monkeypatch, error):
    path = tmp_path / "2011_09_26_drive_0001_sync.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("2011_09_26/2011_09_26_drive_0001_sync/image_02/data/0000000000.png", "x")

    def fail(*args, **kwargs):
        raise error("x")

    monkeypatch.setattr(zipfile.ZipFile, "read", fail)
    with pytest.raises(ValueError, match="drive_0001_sync.zip"):
        prepare.extract_drive(path, tmp_path / "out", min_free=0)
