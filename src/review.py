"""Tạo phiếu duyệt ẩn danh và xuất selected.csv, pairs.csv từ phiếu đã điền."""
import argparse
import base64
import hashlib
import io
import json
import os
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

from common import IMAGES, MANIFEST, ROOT, SEED, WORK, read_csv, write_csv

EVIDENCE = ROOT / "evidence"
SECOND_SEED = 17
METHODS = ("baseline", "proposed")


def flag(value, code):
    text = str(value).strip().lower()
    if text not in ("true", "false"):
        raise ValueError(f"{code}: chưa điền hoặc sai giá trị '{value}', chỉ nhận true/false")
    return text


def method_pairs(chosen, method):
    return list(combinations(chosen[chosen.method == method].sample_id, 2))


def make_sheets(chosen, seed):
    """Trộn ảnh và cặp của hai cách. Ảnh hoặc cặp chung chỉ hỏi một lần."""
    rng = np.random.default_rng(seed)
    rows = sorted(map(tuple, chosen[["method", "rank", "sample_id"]].astype(str).values))
    # Đuôi mã gắn với đúng danh sách này, để phiếu của danh sách khác không lọt vào.
    run = hashlib.sha256(json.dumps(rows).encode()).hexdigest()[:6]
    ids = sorted(set(chosen.sample_id))
    ids = [ids[i] for i in rng.permutation(len(ids))]
    code = {sample_id: f"I{n:02d}-{run}" for n, sample_id in enumerate(ids, 1)}
    images = pd.DataFrame({"code": list(code.values()), "hard": ""})
    key = pd.DataFrame({"code": list(code.values()), "sample_id": ids})

    unique = sorted({tuple(sorted(p)) for m in METHODS for p in method_pairs(chosen, m)})
    rows = []
    for n, i in enumerate(rng.permutation(len(unique)), 1):
        left, right = (code[x] for x in unique[i])
        if rng.random() < 0.5:
            left, right = right, left
        rows.append((f"P{n:03d}-{run}", left, right, ""))
    pairs = pd.DataFrame(rows, columns=["pair_code", "left_code", "right_code", "near_duplicate"])
    return images, pairs, key


def answers(df, id_col, col):
    """{mã: 'true'/'false'}; ô trống hoặc sai thì báo mã."""
    return {row[id_col]: flag(row[col], row[id_col]) for _, row in df.iterrows()}


def same_rows(a, b, cols):
    return sorted(map(tuple, a[cols].values)) == sorted(map(tuple, b[cols].values))


def export(chosen, images, pairs, key, manifest, seed=SEED):
    images0, pairs0, key0 = make_sheets(chosen, seed)
    for name, got, want, cols in (
        ("phiếu ảnh", images, images0, ["code"]),
        ("phiếu cặp", pairs, pairs0, ["pair_code", "left_code", "right_code"]),
        ("key.csv", key, key0, ["code", "sample_id"]),
    ):
        if not same_rows(got, want, cols):
            raise ValueError(f"{name} không khớp chosen.csv")
    hard = answers(images, "code", "hard")
    duplicate = answers(pairs, "pair_code", "near_duplicate")

    code = dict(zip(key.sample_id, key.code))
    scene = dict(zip(manifest.sample_id, manifest.group_id))
    pair_code = {frozenset((a, b)): p
                 for p, a, b in zip(pairs.pair_code, pairs.left_code, pairs.right_code)}
    selected = pd.DataFrame([
        (r.method, r.rank, r.sample_id, hard[code[r.sample_id]],
         "evidence/review_images.csv", scene[r.sample_id])
        for r in chosen[["method", "rank", "sample_id"]].itertuples(index=False)
    ], columns=["method", "rank", "sample_id", "verified", "reference", "scene_id"])
    out = pd.DataFrame([
        (m, a, b, duplicate[pair_code[frozenset((code[a], code[b]))]], "evidence/review_pairs.csv")
        for m in METHODS for a, b in method_pairs(chosen, m)
    ], columns=["method", "left_id", "right_id", "near_duplicate", "reference"])
    return selected, out


def write_new_sheets(images, pairs, folder, prefix):
    """Không ghi đè phiếu đã có câu trả lời."""
    for name, col in ((f"{prefix}_images.csv", "hard"), (f"{prefix}_pairs.csv", "near_duplicate")):
        path = Path(folder) / name
        if path.exists() and (read_csv(path)[col].str.strip() != "").any():
            raise FileExistsError(f"{name} đã có câu trả lời, không ghi đè")
    write_csv(images, Path(folder) / f"{prefix}_images.csv")
    write_csv(pairs, Path(folder) / f"{prefix}_pairs.csv")


def second_sheets(images, pairs, seed=SECOND_SEED):
    """10 ảnh và 20 cặp để duyệt lại, chỉ sau khi lần 1 đã điền hết."""
    answers(images, "code", "hard")
    answers(pairs, "pair_code", "near_duplicate")
    images, pairs = images.sort_values("code"), pairs.sort_values("pair_code")
    return (images.sample(10, random_state=seed).assign(hard="").reset_index(drop=True),
            pairs.sample(20, random_state=seed).assign(near_duplicate="").reset_index(drop=True))


def agreement(first, second, col):
    id_col = first.columns[0]
    a, b = answers(first, id_col, col), answers(second, id_col, col)
    return sum(a[c] == b[c] for c in b), len(b)


def consistency(images, pairs, images2, pairs2):
    want_images, want_pairs = second_sheets(images, pairs)
    if not (same_rows(images2, want_images, ["code"])
            and same_rows(pairs2, want_pairs, ["pair_code", "left_code", "right_code"])):
        raise ValueError("Phiếu lần 2 không khớp phiếu lần 1")
    return {"ảnh": agreement(images, images2, "hard"),
            "cặp": agreement(pairs, pairs2, "near_duplicate")}


def check_exported(selected, out, images, pairs, key, manifest):
    """selected.csv và pairs.csv phải đúng bằng bản xuất lại từ phiếu."""
    chosen = selected[["method", "rank", "sample_id"]]
    want = export(chosen, images, pairs, key, manifest)
    for name, got, expected in (("selected.csv", selected, want[0]), ("pairs.csv", out, want[1])):
        if not same_rows(got, expected, list(expected.columns)):
            raise ValueError(f"{name} khác phiếu duyệt, hãy chạy lại review.py export")


def write_together(tables):
    """Ghi mọi tệp hoặc không ghi tệp nào (ví dụ khi một tệp đang mở trong Excel)."""
    tables = {Path(path): df for path, df in tables.items()}
    old = {path: path.read_bytes() if path.exists() else None for path in tables}
    temp = {path: path.with_name(path.name + ".tmp") for path in tables}
    done = []
    try:
        for path, df in tables.items():
            write_csv(df, temp[path])
        for path in tables:
            os.replace(temp[path], path)
            done.append(path)
    except OSError:
        for path in done:
            if old[path] is None:
                path.unlink()
            else:
                path.write_bytes(old[path])
        raise
    finally:
        for path in temp.values():
            path.unlink(missing_ok=True)


def page(images, pairs, key, image_dir, prefix):
    sample = dict(zip(key.code, key.sample_id))
    pictures = {}
    for code in sorted(set(images.code) | set(pairs.left_code) | set(pairs.right_code)):
        buffer = io.BytesIO()
        with Image.open(Path(image_dir) / f"{sample[code]}.png") as file:
            file.convert("RGB").save(buffer, "JPEG", quality=90)
        pictures[code] = "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()
    data = {
        "prefix": prefix,
        "images": images.code.tolist(),
        "pairs": pairs[["pair_code", "left_code", "right_code"]].values.tolist(),
        "pictures": pictures,
    }
    # Khóa lưu tiến độ gắn với nội dung, để phiếu mới không dùng lại câu trả lời cũ.
    digest = hashlib.sha256(json.dumps(data).encode()).hexdigest()[:16]
    data["store"] = f"{prefix}-{digest}"
    template = (Path(__file__).parent / "review_page.html").read_text("utf-8")
    return template.replace("/*DATA*/", json.dumps(data))


def load(prefix):
    return read_csv(EVIDENCE / f"{prefix}_images.csv"), read_csv(EVIDENCE / f"{prefix}_pairs.csv")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["sheets", "second", "export"])
    command = parser.parse_args().command
    try:
        if command == "sheets":
            images, pairs, key = make_sheets(read_csv(WORK / "chosen.csv"), SEED)
            prefix = "review"
        else:
            images, pairs = load("review")
            key = read_csv(WORK / "key.csv")
        if command == "second":
            images, pairs = second_sheets(images, pairs)
            prefix = "review2"
        if command == "export":
            selected, out = export(read_csv(WORK / "chosen.csv"), images, pairs, key, read_csv(MANIFEST))
            write_together({EVIDENCE / "selected.csv": selected, EVIDENCE / "pairs.csv": out,
                            EVIDENCE / "key.csv": key})
            print(f"Đã xuất {len(selected)} dòng selected.csv và {len(out)} dòng pairs.csv")
            return
        html = page(images, pairs, key, IMAGES, prefix)
        write_new_sheets(images, pairs, EVIDENCE, prefix)
        write_csv(key, WORK / "key.csv")
        (WORK / f"{prefix}.html").write_text(html, "utf-8")
        print(f"{len(images)} ảnh, {len(pairs)} cặp. Mở {WORK / (prefix + '.html')} để duyệt, "
              f"rồi chép hai CSV tải về vào {EVIDENCE}")
    except FileNotFoundError as error:
        sys.exit(f"LỖI: thiếu {error.filename}")
    except (ValueError, KeyError, OSError) as error:
        sys.exit(f"LỖI: {error}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
