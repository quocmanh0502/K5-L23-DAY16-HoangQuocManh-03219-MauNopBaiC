"""Hằng số và hàm đọc/ghi CSV dùng chung."""
from pathlib import Path

import pandas as pd

K = 20
SEED = 16
DATE = "2011_09_26"
DRIVES = ["0001", "0002", "0005", "0017", "0020", "0035", "0046", "0048", "0052", "0060"]

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
IMAGES = WORK / "images"
MANIFEST = ROOT / "data_manifest.csv"

MANIFEST_COLUMNS = [
    "sample_id", "source_name", "source_url", "source_version", "source_item_id",
    "access_date", "license_ref", "rights_status", "approved_use",
    "rights_checked_on", "rights_checked_by", "share_allowed",
    "transformations", "checksum", "role", "group_id",
]


def read_csv(path):
    # Mọi cột là chuỗi, để mã đoạn "0001" không thành số 1.
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def write_csv(df, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8")
