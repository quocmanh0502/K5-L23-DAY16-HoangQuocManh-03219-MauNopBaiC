"""Tính chỉ số từ evidence/ và ghi evidence/results.md."""
import sys

import pandas as pd
from PIL import Image, ImageDraw

from choose import choose_hard, choose_random, load_inputs
from common import IMAGES, K, MANIFEST, ROOT, WORK, read_csv
from review import EVIDENCE, METHODS, check_exported, consistency, load


CREDIT = ("KITTI Raw Data (Geiger et al., cvlibs.net/datasets/kitti), CC BY-NC-SA 3.0. "
          "Resized and tiled.")


def pool_of(manifest):
    return manifest[(manifest.role == "pool") & (manifest.rights_status == "allowed")]


def metrics(selected, pairs, pool_scenes):
    rows = []
    for method in METHODS:
        s, p = selected[selected.method == method], pairs[pairs.method == method]
        rows.append({
            "method": method,
            "scenes": len(set(s.scene_id) - {"unknown"}), "pool_scenes": pool_scenes,
            "near_duplicates": int((p.near_duplicate == "true").sum()), "pairs": len(p),
            "hard": int((s.verified == "true").sum()), "images": len(s),
        })
    return pd.DataFrame(rows)


def scene_count(ids, manifest):
    return int(manifest[manifest.sample_id.isin(ids)].group_id.nunique())


def random_scene_counts(manifest, k, n=1000):
    pool = pool_of(manifest)
    scene = dict(zip(pool.sample_id, pool.group_id))
    ids = sorted(scene)
    return [len({scene[i] for i in choose_random(ids, k, seed)}) for seed in range(n)]


def ratio(a, b):
    return f"{a}/{b} ({a / b:.1%})" if b else f"{a}/{b}"


def report(table, random_counts, hard_only_scenes, agreed):
    rows = table.set_index("method")
    lines = ["# Kết quả", "", "| Chỉ số | Baseline (ngẫu nhiên) | Proposed (đa dạng + khó) |", "|---|---|---|"]
    for title, a, b in (("Số cảnh", "scenes", "pool_scenes"),
                        ("Cặp gần trùng", "near_duplicates", "pairs"),
                        ("Mẫu khó", "hard", "images")):
        cells = [ratio(rows.loc[m, a], rows.loc[m, b]) for m in METHODS]
        lines.append(f"| {title} | {cells[0]} | {cells[1]} |")
    ours = rows.loc["proposed", "scenes"]
    less = sum(c < ours for c in random_counts)
    same = sum(c == ours for c in random_counts)
    lines += [
        "", "## Kết quả phụ (không đổi danh sách nộp)", "",
        f"- {len(random_counts)} lần chọn ngẫu nhiên, số lần có số cảnh so với proposed: "
        f"ít hơn: {less}, bằng: {same}, nhiều hơn: {len(random_counts) - less - same}.",
        f"- Số cảnh nếu chọn theo cách khác. Chỉ độ khó: {hard_only_scenes}.",
        "- Nhãn che khuất KITTI: không dùng, vì chưa xác nhận cách mã hóa trong devkit.",
    ]
    if agreed:
        lines += [f"- Nhất quán khi duyệt lại {name}: {ratio(*value)}." for name, value in agreed.items()]
    else:
        lines.append("- Nhất quán khi duyệt lại: chưa duyệt lần 2.")
    return "\n".join(lines) + "\n"


def contact_sheet(ids, image_dir, columns=2, width=620):
    tiles = []
    for rank, sample_id in enumerate(ids, 1):
        with Image.open(image_dir / f"{sample_id}.png") as file:
            image = file.convert("RGB")
        tiles.append((f"{rank}. {sample_id}", image.resize((width, round(width * image.height / image.width)))))
    step = max(image.height for _, image in tiles) + 24
    sheet = Image.new("RGB", (columns * width, step * -(-len(tiles) // columns) + 24), "white")
    draw = ImageDraw.Draw(sheet)
    for i, (label, image) in enumerate(tiles):
        x, y = i % columns * width, i // columns * step
        draw.text((x + 4, y + 5), label, fill="black")
        sheet.paste(image, (x, y + 24))
    draw.text((4, sheet.height - 19), CREDIT, fill="black")
    return sheet


def save_sheets(selected, folder, image_dir, evidence):
    for method in METHODS:
        name = f"selected_{method}.jpg"
        if folder != evidence:  # quyền chia sẻ đã rút: bỏ bản cũ khỏi thư mục nộp
            (evidence / name).unlink(missing_ok=True)
        chosen = selected[selected.method == method].sample_id.tolist()
        contact_sheet(chosen, image_dir).save(folder / name, quality=88)


def sheet_folder(selected, manifest):
    """Chỉ đặt ảnh vào evidence/ (sẽ nộp) khi mọi ảnh đã chọn được phép chia sẻ."""
    share = manifest[manifest.sample_id.isin(selected.sample_id)].share_allowed
    return EVIDENCE if (share == "yes").all() else WORK


def main():
    try:
        manifest = read_csv(MANIFEST)
        selected, pairs = read_csv(EVIDENCE / "selected.csv"), read_csv(EVIDENCE / "pairs.csv")
        if selected.empty or pairs.empty:
            raise ValueError("selected.csv hoặc pairs.csv còn trống, hãy chạy review.py export")
        pool = pool_of(manifest)
        ids, _, hard = load_inputs(WORK, pool.sample_id.tolist())
        images, pairs1 = load("review")
        check_exported(selected, pairs, images, pairs1, read_csv(EVIDENCE / "key.csv"), manifest)
        agreed = {}
        if (EVIDENCE / "review2_images.csv").exists():
            agreed = consistency(images, pairs1, *load("review2"))
        text = report(metrics(selected, pairs, pool.group_id.nunique()),
                      random_scene_counts(manifest, K),
                      scene_count(choose_hard(ids, hard, K), pool), agreed)
        (EVIDENCE / "results.md").write_text(text, "utf-8")
        folder = sheet_folder(selected, manifest)
        save_sheets(selected, folder, IMAGES, EVIDENCE)
    except FileNotFoundError as error:
        sys.exit(f"LỖI: thiếu {error.filename}")
    except (ValueError, KeyError, OSError) as error:
        sys.exit(f"LỖI: {error}")
    print(text)
    print(f"Ảnh đã chọn nằm trong {folder.relative_to(ROOT)}/")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
