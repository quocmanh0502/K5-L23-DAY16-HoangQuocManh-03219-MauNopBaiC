"""Trích ảnh từ zip KITTI đã tải, tạo manifest, ghi xác nhận quyền."""
import argparse
import hashlib
import re
import shutil
import sys
import tempfile
import zipfile
import zlib
from datetime import datetime
from pathlib import Path

import pandas as pd

from common import DATE, DRIVES, IMAGES, MANIFEST, MANIFEST_COLUMNS, read_csv, write_csv

STRIDE = 3


def extract_drive(zip_path, out_dir, min_free=1_500_000_000):
    """Trích mọi khung thứ 3 của image_02. Lỗi giữa chừng thì không để lại ảnh."""
    zip_path, out_dir = Path(zip_path), Path(out_dir)
    match = re.search(rf"{DATE}_drive_(\d{{4}})_sync", zip_path.name)
    if not match or match[1] not in DRIVES:
        raise ValueError(f"{zip_path.name}: không thuộc các đoạn đã chốt {DRIVES}")
    drive = match[1]
    out_dir.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(out_dir).free
    if free < min_free:
        raise RuntimeError(f"Ổ đĩa còn {free / 1e9:.1f} GB, cần ít nhất {min_free / 1e9:.1f} GB")

    pattern = re.compile(rf"{DATE}_drive_{drive}_sync/image_02/data/(\d+)\.png$")
    saved = []
    # Thư mục tạm cùng ổ với đích; tự xóa kể cả khi có lỗi.
    with tempfile.TemporaryDirectory(dir=out_dir) as tmp:
        try:
            with zipfile.ZipFile(zip_path) as archive:
                for name in sorted(archive.namelist()):
                    found = pattern.search(name)
                    if found and int(found[1]) % STRIDE == 0:
                        path = Path(tmp) / f"kitti-{drive}-{int(found[1]):06d}.png"
                        path.write_bytes(archive.read(name))
                        saved.append(path)
        except (zipfile.BadZipFile, zlib.error, EOFError,
                NotImplementedError, RuntimeError, OSError) as error:
            raise ValueError(f"{zip_path.name}: không đọc hoặc ghi được ({error}), hãy kiểm ổ đĩa và tải lại zip") from error
        if not saved:
            raise ValueError(f"{zip_path.name}: không có ảnh image_02")
        return [path.replace(out_dir / path.name) for path in saved]


def build_manifest(image_paths, access_date="", drive_dates=None):
    drive_dates = drive_dates or {}
    rows = []
    for path in sorted(image_paths):
        _, drive, frame = path.stem.split("-")
        sync = f"{DATE}_drive_{drive}_sync"
        rows.append({
            "sample_id": path.stem,
            "source_name": "KITTI Raw Data",
            "source_url": "https://www.cvlibs.net/datasets/kitti/raw_data.php",
            "source_version": f"{DATE} synced+rectified",
            "source_item_id": f"{DATE}/{sync}/image_02/data/{int(frame):010d}.png",
            "access_date": drive_dates.get(drive, access_date),
            "license_ref": "CC BY-NC-SA 3.0",
            "rights_status": "review",
            "approved_use": "lab",
            "rights_checked_on": "",
            "rights_checked_by": "",
            "share_allowed": "review",
            "transformations": "none",
            "checksum": hashlib.sha256(path.read_bytes()).hexdigest(),
            "role": "excluded",
            "group_id": drive,
        })
    return pd.DataFrame(rows, columns=MANIFEST_COLUMNS)


def write_new_manifest(df, path):
    """Không ghi đè manifest đã được xác nhận quyền."""
    path = Path(path)
    if path.exists() and (read_csv(path)["rights_checked_by"] != "").any():
        raise FileExistsError(f"{path.name} đã có xác nhận quyền, không ghi đè")
    write_csv(df, path)


def check_date(text):
    try:
        return datetime.strptime(text, "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise ValueError(f"Ngày phải dạng YYYY-MM-DD: {text}") from None


def parse_drive_dates(items):
    """["0048=2026-11-30"] -> {"0048": "2026-11-30"}"""
    out = {}
    for item in items:
        drive, _, date = item.partition("=")
        if drive not in DRIVES:
            raise ValueError(f"--drive-date: đoạn lạ {drive}")
        out[drive] = check_date(date)
    return out


def confirm_rights(df, checker, date, share):
    if share not in ("yes", "no", "review"):
        raise ValueError("--share chỉ nhận yes, no hoặc review")
    if not checker.strip():
        raise ValueError("Thiếu tên người kiểm quyền")
    out = df.copy()
    # Dòng đã đánh dấu blocked giữ nguyên, không được đưa vào kho.
    out.loc[out.rights_status != "blocked",
            ["rights_status", "role", "share_allowed", "rights_checked_by", "rights_checked_on"]
            ] = ["allowed", "pool", share, checker.strip(), check_date(date)]
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    cmd = sub.add_parser("extract")
    cmd.add_argument("zip", type=Path)
    cmd = sub.add_parser("manifest")
    cmd.add_argument("--access-date", required=True, help="ngày tải, YYYY-MM-DD")
    cmd.add_argument("--drive-date", action="append", default=[], metavar="ĐOẠN=NGÀY",
                     help="ngày tải riêng của một đoạn, dùng nhiều lần được")
    cmd = sub.add_parser("confirm")
    cmd.add_argument("--checker", required=True)
    cmd.add_argument("--date", required=True)
    cmd.add_argument("--share", required=True)
    args = parser.parse_args()
    try:
        if args.command == "extract":
            count = len(extract_drive(args.zip, IMAGES))
            print(f"Đã trích {count} ảnh từ {args.zip.name}. Bạn có thể tự xóa zip này.")
        elif args.command == "manifest":
            paths = list(IMAGES.glob("*.png"))
            if not paths:
                raise ValueError("Chưa có ảnh, hãy chạy extract trước")
            found = {path.stem.split("-")[1] for path in paths}
            dates = parse_drive_dates(args.drive_date)
            write_new_manifest(build_manifest(paths, check_date(args.access_date), dates), MANIFEST)
            print(f"Manifest có {len(paths)} ảnh. Đoạn thiếu: {sorted(set(DRIVES) - found) or 'không'}")
        else:
            df = read_csv(MANIFEST)
            if df.empty:
                raise ValueError("Manifest trống, hãy chạy manifest trước")
            df = confirm_rights(df, args.checker, args.date, args.share)
            write_csv(df, MANIFEST)
            print(f"Đã ghi xác nhận quyền cho {(df.rights_status == 'allowed').sum()}/{len(df)} ảnh.")
    except (ValueError, RuntimeError, OSError) as error:
        sys.exit(f"LỖI: {error}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
