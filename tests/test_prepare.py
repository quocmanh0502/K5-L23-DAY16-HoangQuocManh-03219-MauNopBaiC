import hashlib
import zipfile

import pandas as pd
import pytest

from common import MANIFEST_COLUMNS, read_csv, write_csv
from prepare import build_manifest, confirm_rights, extract_drive, write_new_manifest

BASE = "2011_09_26/2011_09_26_drive_0001_sync"


def make_zip(tmp_path, cameras=("image_02", "image_03"), name="2011_09_26_drive_0001_sync.zip"):
    path = tmp_path / name
    with zipfile.ZipFile(path, "w") as z:
        for cam in cameras:
            for i in range(7):
                z.writestr(f"{BASE}/{cam}/data/{i:010d}.png", f"{cam}-{i}" * 50)
    return path


def files(path):
    return [p for p in path.rglob("*") if p.is_file()] if path.exists() else []


def test_every_third_frame(tmp_path):
    out = tmp_path / "out"
    paths = extract_drive(make_zip(tmp_path), out, min_free=0)
    assert [p.name for p in paths] == [f"kitti-0001-{i:06d}.png" for i in (0, 3, 6)]
    assert paths[1].read_text() == "image_02-3" * 50
    assert sorted(files(out)) == sorted(paths)


def test_bad_zip_named(tmp_path):
    bad = tmp_path / "2011_09_26_drive_0001_sync.zip"
    bad.write_bytes(b"not a zip")
    with pytest.raises(ValueError, match="drive_0001_sync.zip"):
        extract_drive(bad, tmp_path / "out", min_free=0)
    assert files(tmp_path / "out") == []


def test_corrupt_member_leaves_nothing(tmp_path):
    path = make_zip(tmp_path)
    data = bytearray(path.read_bytes())
    at = data.find(b"image_02-6")
    data[at] ^= 0xFF
    path.write_bytes(bytes(data))
    with pytest.raises(ValueError, match="drive_0001_sync.zip"):
        extract_drive(path, tmp_path / "out", min_free=0)
    assert files(tmp_path / "out") == []


def test_missing_camera(tmp_path):
    path = make_zip(tmp_path, cameras=("image_03",))
    with pytest.raises(ValueError, match="image_02"):
        extract_drive(path, tmp_path / "out", min_free=0)


def test_unplanned_drive_rejected(tmp_path):
    path = make_zip(tmp_path, name="2011_09_26_drive_0009_sync.zip")
    with pytest.raises(ValueError, match="0009"):
        extract_drive(path, tmp_path / "out", min_free=0)


def test_low_disk(tmp_path):
    with pytest.raises(RuntimeError):
        extract_drive(make_zip(tmp_path), tmp_path / "out", min_free=10**18)
    assert files(tmp_path / "out") == []


def manifest(tmp_path):
    img = tmp_path / "kitti-0001-000003.png"
    img.write_bytes(b"abc")
    return build_manifest([img])


def test_manifest_defaults(tmp_path):
    df = manifest(tmp_path)
    assert list(df.columns) == MANIFEST_COLUMNS
    assert len(MANIFEST_COLUMNS) == 16
    row = df.iloc[0]
    assert row.sample_id == "kitti-0001-000003"
    assert (row.rights_status, row.role, row.share_allowed) == ("review", "excluded", "review")
    assert row.rights_checked_by == "" and row.rights_checked_on == ""
    assert row.group_id == "0001"
    assert row.checksum == hashlib.sha256(b"abc").hexdigest()


def test_columns_match_template(request):
    header = (request.config.rootpath / "data_manifest.csv").read_text("utf-8-sig").splitlines()[0]
    assert header.split(",") == MANIFEST_COLUMNS


def test_confirm_rights(tmp_path):
    row = confirm_rights(manifest(tmp_path), "Nguoi A", "2026-12-01", "no").iloc[0]
    assert (row.rights_status, row.role, row.share_allowed) == ("allowed", "pool", "no")
    assert (row.rights_checked_by, row.rights_checked_on) == ("Nguoi A", "2026-12-01")


@pytest.mark.parametrize("args", [("A", "2026-12-01", "maybe"), (" ", "2026-12-01", "no"), ("A", "01/12/2026", "no")])
def test_confirm_rejects(tmp_path, args):
    with pytest.raises(ValueError):
        confirm_rights(manifest(tmp_path), *args)


def test_csv_keeps_leading_zero(tmp_path):
    path = tmp_path / "m.csv"
    write_csv(manifest(tmp_path), path)
    assert read_csv(path).iloc[0].group_id == "0001"


def test_manifest_not_overwritten_after_confirm(tmp_path):
    path = tmp_path / "m.csv"
    df = manifest(tmp_path)
    write_new_manifest(df, path)
    write_new_manifest(df, path)
    write_csv(confirm_rights(df, "A", "2026-12-01", "no"), path)
    with pytest.raises(FileExistsError):
        write_new_manifest(df, path)


def test_drive_specific_access_date(tmp_path):
    from prepare import parse_drive_dates
    paths = [tmp_path / f"kitti-{d}-000000.png" for d in ("0048", "0052")]
    for p in paths:
        p.write_bytes(b"x")
    dates = parse_drive_dates(["0048=2026-11-30"])
    assert build_manifest(paths, "2026-12-01", dates).access_date.tolist() == ["2026-11-30", "2026-12-01"]


@pytest.mark.parametrize("item", ["0009=2026-11-30", "0048", "0048=30/11/2026"])
def test_drive_date_rejects(item):
    from prepare import parse_drive_dates
    with pytest.raises(ValueError):
        parse_drive_dates([item])
