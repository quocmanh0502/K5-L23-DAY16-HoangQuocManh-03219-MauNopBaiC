"""Chọn K ảnh theo hai cách. Chỉ dùng vector và điểm khó, không dùng nhãn hay mã cảnh."""
import sys

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from common import K, MANIFEST, ROOT, SEED, WORK, read_csv, write_csv


def check_size(ids, k):
    if len(ids) < k:
        raise ValueError(f"Kho chỉ có {len(ids)} ảnh, cần ít nhất {k}")


def choose_random(ids, k, seed):
    check_size(ids, k)
    return [str(x) for x in np.random.default_rng(seed).choice(sorted(ids), k, replace=False)]


def choose_hard(ids, hard, k):
    """K ảnh điểm cao nhất; hòa thì lấy sample_id nhỏ hơn."""
    check_size(ids, k)
    return [i for _, i in sorted(zip([-h for h in hard], ids))][:k]


def choose_proposed(ids, emb, hard, k, seed):
    """Chia kho thành k cụm, mỗi cụm lấy ảnh khó nhất, xếp hạng theo điểm giảm dần."""
    check_size(ids, k)
    order = np.argsort(ids)  # để kết quả không phụ thuộc thứ tự đầu vào
    ids = [ids[i] for i in order]
    emb = np.asarray(emb)[order]
    hard = [hard[i] for i in order]
    labels = KMeans(n_clusters=k, n_init=10, random_state=seed).fit_predict(emb)
    if len(set(labels)) < k:
        raise ValueError(f"Chỉ tạo được {len(set(labels))}/{k} cụm, có cụm rỗng")
    best = []
    for c in range(k):
        members = [i for i in range(len(ids)) if labels[i] == c]
        best += choose_hard([ids[i] for i in members], [hard[i] for i in members], 1)
    score = dict(zip(ids, hard))
    return choose_hard(best, [score[i] for i in best], k)


def build_chosen(baseline, proposed):
    rows = [(method, str(rank), sample_id)
            for method, chosen in (("baseline", baseline), ("proposed", proposed))
            for rank, sample_id in enumerate(chosen, 1)]
    return pd.DataFrame(rows, columns=["method", "rank", "sample_id"])


def load_inputs(work, pool_ids):
    emb = np.load(work / "emb.npy")
    scores = read_csv(work / "scores.csv")
    ids = scores.sample_id.tolist()
    hard = [float(h) for h in scores.hardness]
    if len(emb) != len(ids) or ids != sorted(pool_ids):
        raise ValueError("emb.npy, scores.csv và kho không khớp, hãy chạy lại features.py")
    if not (np.isfinite(emb).all() and np.isfinite(hard).all()):
        raise ValueError("Vector hoặc điểm khó có giá trị lỗi, hãy chạy lại features.py")
    return ids, emb, hard


def write_chosen(df, path, sheet):
    """Không đổi danh sách khi đã có phiếu duyệt. Chạy lại ra đúng danh sách cũ thì được."""
    if path.exists() and sheet.exists() and not read_csv(path).equals(df):
        raise FileExistsError("Danh sách mới khác danh sách đang được duyệt, không ghi đè chosen.csv")
    write_csv(df, path)


def main():
    try:
        manifest = read_csv(MANIFEST)
        pool = manifest[(manifest.role == "pool") & (manifest.rights_status == "allowed")]
        ids, emb, hard = load_inputs(WORK, pool.sample_id.tolist())
        baseline = choose_random(ids, K, SEED)
        proposed = choose_proposed(ids, emb, hard, K, SEED)
        write_chosen(build_chosen(baseline, proposed), WORK / "chosen.csv",
                     ROOT / "evidence" / "review_images.csv")
    except FileNotFoundError as error:
        sys.exit(f"LỖI: thiếu {error.filename}, hãy chạy features.py trước")
    except (ValueError, OSError) as error:
        sys.exit(f"LỖI: {error}")
    print(f"Đã chọn {K} ảnh mỗi cách, {len(set(baseline) & set(proposed))} ảnh chung.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
