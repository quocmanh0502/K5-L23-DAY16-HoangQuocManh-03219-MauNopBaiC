"""Kiểm định dạng bài nộp. Chỉ kiểm hình thức, không biết câu trả lời có đúng hay không."""
import json
import sys
from itertools import combinations
from pathlib import Path

import pandas as pd

from common import K, MANIFEST_COLUMNS, ROOT, SEED, read_csv
from review import check_exported

METHODS = ("baseline", "proposed")
SELECTED = ["method", "rank", "sample_id", "verified", "reference", "scene_id"]
PAIRS = ["method", "left_id", "right_id", "near_duplicate", "reference"]
# Cột bắt buộc có giá trị với các mẫu được chọn.
REQUIRED = [c for c in MANIFEST_COLUMNS if c != "checksum"]


def load_table(root, name, columns, errors):
    try:
        df = read_csv(root / name)
    except (OSError, UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as error:
        errors.append(f"{name}: không đọc được ({type(error).__name__})")
        return None
    if list(df.columns) != columns:
        errors.append(f"{name}: tiêu đề cột khác mẫu")
        return None
    return df


def check_manifest(df, used):
    errors = []
    repeated = sorted(set(df.sample_id[df.sample_id.duplicated()]))
    if repeated:
        errors.append(f"data_manifest.csv: sample_id lặp {repeated[:3]}")
    rows = df[df.sample_id.isin(used)]
    for col, want in (("role", "pool"), ("rights_status", "allowed")):
        bad = rows.sample_id[rows[col] != want].tolist()
        if bad:
            errors.append(f"data_manifest.csv: mẫu đã chọn phải có {col}={want}: {bad[:3]}")
    blank = sorted(c for c in REQUIRED if (rows[c].str.strip() == "").any())
    if blank:
        errors.append(f"data_manifest.csv: mẫu đã chọn còn trống cột {blank}")
    return errors


def check_selected(df, manifest):
    errors = []
    if set(df.method) != set(METHODS):
        errors.append(f"selected.csv: method phải gồm đúng {METHODS}")
    for m in METHODS:
        rows = df[df.method == m]
        if sorted(rows["rank"]) != sorted(str(i) for i in range(1, K + 1)):
            errors.append(f"selected.csv: rank của {m} phải là 1..{K}, mỗi số một lần")
        repeated = sorted(set(rows.sample_id[rows.sample_id.duplicated()]))
        if repeated:
            errors.append(f"selected.csv: {m} chọn lặp {repeated}")
    if not df.verified.isin(["true", "false"]).all():
        errors.append("selected.csv: verified chỉ nhận true/false viết thường")
    if (df.reference.str.strip() == "").any():
        errors.append("selected.csv: còn reference trống")
    if manifest is not None:
        scene = dict(zip(manifest.sample_id, manifest.group_id))
        missing = sorted(set(df.sample_id) - set(scene))
        if missing:
            errors.append(f"selected.csv: không có trong manifest {missing[:3]}")
        wrong = [i for i, s in zip(df.sample_id, df.scene_id)
                 if i in scene and s not in (scene[i], "unknown")]
        if wrong:
            errors.append(f"selected.csv: scene_id khác manifest {wrong[:3]}")
    return errors


def check_pairs(df, selected):
    errors = []
    if not set(df.method) <= set(METHODS):
        errors.append("pairs.csv: method lạ")
    if not df.near_duplicate.isin(["true", "false"]).all():
        errors.append("pairs.csv: near_duplicate chỉ nhận true/false viết thường")
    if (df.reference.str.strip() == "").any():
        errors.append("pairs.csv: còn reference trống")
    if selected is not None:
        for m in METHODS:
            rows = df[df.method == m]
            got = [tuple(sorted(p)) for p in zip(rows.left_id, rows.right_id)]
            want = {tuple(sorted(p)) for p in combinations(set(selected[selected.method == m].sample_id), 2)}
            if len(got) != len(set(got)) or set(got) != want:
                errors.append(f"pairs.csv: {m} phải có đủ {len(want)} cặp ảnh đã chọn, mỗi cặp một lần; "
                              f"thiếu {len(want - set(got))}, lạ {len(set(got) - want)}, "
                              f"lặp {len(got) - len(set(got))}")
    return errors


def check_sheets(root, selected, pairs, manifest):
    """Nếu minh chứng dẫn tới phiếu duyệt thì phiếu và khóa phải có và khớp."""
    if not selected.reference.str.contains("review_images.csv", regex=False).any():
        return []
    try:
        images, sheet_pairs, key = (read_csv(root / "evidence" / f"{n}.csv")
                                    for n in ("review_images", "review_pairs", "key"))
        check_exported(selected, pairs, images, sheet_pairs, key, manifest)
    except FileNotFoundError as error:
        return [f"evidence: thiếu {Path(error.filename).name}"]
    except (ValueError, KeyError, OSError) as error:
        return [f"evidence: phiếu duyệt không dùng được ({error}), hãy chạy lại review.py export"]
    return []


def check_json(root):
    name = "submission.json"
    try:
        data = json.loads((root / name).read_text("utf-8-sig"))
        protocol = data["protocol"]
        values = {
            "schema": data["schema"] == "day16-codex-v1",
            "track": data["track"] == "C",
            "status": data["status"] in ("completed", "partial"),
            "group_id": bool(data["group_id"].strip()),
            "evaluation_unit": protocol["evaluation_unit"] == "image",
            "k": protocol["k"] == K,
        }
        for field in ("pool", "split_rule", "verification_rule", "pair_review_rule", "hard_sample_rule"):
            values[field] = bool(protocol[field].strip())
        for m in METHODS:
            values[f"{m}.name"] = bool(protocol[m]["name"].strip())
            values[f"{m}.seed"] = protocol[m]["seed"] == SEED
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        return [f"{name}: không đọc được hoặc thiếu mục ({type(error).__name__}: {error})"]
    bad = [field for field, ok in values.items() if not ok]
    return [f"{name}: chưa đúng {bad}"] if bad else []


def check_readme(root):
    try:
        text = (root / "README.md").read_text("utf-8-sig")
    except OSError:
        return ["README.md: không đọc được"]
    if "## Khung báo cáo nộp bài" not in text:
        return ["README.md: thiếu phần Khung báo cáo nộp bài"]
    part = text.split("## Khung báo cáo nộp bài", 1)[1]
    left = sum(line.startswith("[") and line.rstrip().endswith("]") for line in part.splitlines())
    return [f"README.md: còn {left} chỗ giữ chỗ [...] trong báo cáo"] if left else []


def validate(root):
    root = Path(root)
    errors = []
    manifest = load_table(root, "data_manifest.csv", MANIFEST_COLUMNS, errors)
    selected = load_table(root, "evidence/selected.csv", SELECTED, errors)
    pairs = load_table(root, "evidence/pairs.csv", PAIRS, errors)
    if manifest is not None:
        errors += check_manifest(manifest, set(selected.sample_id) if selected is not None else set())
    if selected is not None:
        errors += check_selected(selected, manifest)
    if pairs is not None:
        errors += check_pairs(pairs, selected)
    if not (manifest is None or selected is None or pairs is None):
        errors += check_sheets(root, selected, pairs, manifest)
    return errors + check_json(root) + check_readme(root)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    found = validate(ROOT)
    print("\n".join(f"LỖI: {e}" for e in found) or "OK")
    sys.exit(1 if found else 0)
