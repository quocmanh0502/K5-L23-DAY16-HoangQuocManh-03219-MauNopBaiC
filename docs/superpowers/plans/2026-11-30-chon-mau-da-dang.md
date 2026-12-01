# Chọn mẫu đa dạng Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Công cụ chạy lại được để chọn 20 ảnh theo hai cách, duyệt mắt ẩn danh và xuất đúng mẫu nộp Đề C.

**Architecture:** Sáu script trong `src/` nối nhau bằng tệp trong `work/`. Hàm thuần được tách khỏi mô hình và đọc/ghi đĩa để test bằng dữ liệu giả. Ba điểm dừng cần người làm: xác nhận quyền, duyệt mắt lần 1, duyệt mắt lần 2.

**Tech Stack:** Python 3.12, torch 2.3.0, torchvision 0.18.0, scikit-learn 1.7.2, numpy 1.26.4, pandas 2.3.3, pytest 8.4.1.

**Spec:** `docs/superpowers/specs/2026-11-30-chon-mau-da-dang-design.md`

## Global Constraints

- K = 20; seed = 16; 190 cặp mỗi cách; khung có chỉ số chia hết cho 3; camera `image_02`.
- Đoạn: 0001 0002 0005 0017 0020 0035 0046 0048 0052 0060 (ngày 2011_09_26).
- `choose.py` không đọc nhãn, `group_id` hay mã đoạn.
- Script không tải KITTI. Claude không điền kết quả duyệt mắt hay xác nhận quyền.
- Giữ nguyên tên tệp và tiêu đề cột của mẫu nộp. CSV UTF-8, cờ `true`/`false`.
- `work/` không đưa lên git. Không `git init`, commit hay push nếu người làm chưa yêu cầu; khi được yêu cầu, commit sau mỗi task.
- `sample_id` = `kitti-XXXX-FFFFFF` (đoạn, khung). Mã này lộ đoạn, nên phiếu duyệt chỉ dùng mã ẩn.
- Chạy test từ thư mục C: `python -m pytest tests -v`.

## Review Focus

1. Zip hỏng hoặc thiếu `image_02`: báo tên zip, không ghi manifest dở dang (Task 1).
2. Ổ đĩa còn dưới 1,5 GB: dừng trước khi trích (Task 1).
3. Ảnh không có khung phát hiện nào: điểm 0, không NaN (Task 2).
4. Excel lưu phiếu thành `TRUE` hoặc thêm BOM: đọc được, xuất `true` (Task 4).
5. Chạy lại bước tạo phiếu khi phiếu đã điền: từ chối ghi đè (Task 4).

---

### Task 1: Chuẩn bị kho và quyền

**Files:** Create `requirements.txt`, `.gitignore` (`work/`, `*.zip`), `src/common.py`, `src/prepare.py`, `conftest.py` (trống, để import `src`); Test `tests/test_prepare.py`

**Interfaces — Produces:**
- `common.py`: `K=20`, `SEED=16`, `DRIVES: list[str]`, `WORK: Path`, `MANIFEST: Path`, `MANIFEST_COLUMNS: list[str]` (16 cột theo mẫu), `read_csv(path) -> DataFrame` (utf-8-sig, mọi cột là str), `write_csv(df, path)`
- `extract_drive(zip_path: Path, out_dir: Path, min_free: int = 1_500_000_000) -> list[Path]`
- `build_manifest(image_paths: list[Path]) -> DataFrame`
- `confirm_rights(df, checker: str, date: str, share: str) -> DataFrame`

- [x] **Step 1: Viết test lỗi** (zip giả tạo trong `tmp_path`)
  - `test_every_third_frame`: zip có khung 0–6 của `image_02` và `image_03` → trích đúng 0, 3, 6 của `image_02`
  - `test_bad_zip_named`: zip hỏng → `ValueError` chứa tên tệp, thư mục ra rỗng
  - `test_missing_camera`: zip không có `image_02` → `ValueError`
  - `test_low_disk`: `min_free=10**18` → `RuntimeError`, không trích gì
  - `test_manifest_defaults`: đủ 16 cột đúng thứ tự; `rights_status == "review"`, `role == "excluded"`, `share_allowed == "review"`, `group_id == "0001"`, checksum SHA-256 đúng của tệp
  - `test_confirm_rights`: thành `allowed`/`pool`, ghi người và ngày kiểm; `share="maybe"` → `ValueError`
- [x] **Step 2:** Chạy `python -m pytest tests/test_prepare.py -v`. Kỳ vọng: FAIL do thiếu module
- [x] **Step 3: Cài đặt** các hàm trên. CLI: `python src/prepare.py extract <zip>` (không tự xóa zip, in lời nhắc), `manifest`, `confirm --checker TEN --date YYYY-MM-DD --share yes|no|review`. `license_ref=CC BY-NC-SA 3.0`, `approved_use=lab`, `transformations=none`
- [x] **Step 4:** Chạy lại test. Kỳ vọng: PASS

**Ghi chú thực hiện (2026-11-30):** 14 test đạt. Lệch so với kế hoạch:
- `build_manifest` thêm `access_date`; lệnh `manifest` bắt buộc `--access-date` vì ngày tải chỉ người làm biết.
- Thêm `write_new_manifest`: không ghi đè manifest đã xác nhận quyền.
- `extract` từ chối đoạn ngoài danh sách đã chốt.
- Không worktree, commit hay sổ SDD vì chưa có git repo.

### Task 2: Đặc trưng và điểm khó

**Files:** Create `src/features.py`; Test `tests/test_features.py`

**Interfaces — Consumes:** `common`. **Produces:** `hardness(scores: list[float]) -> float`; `keep_scores(labels, scores) -> list[float]`; `work/emb.npy` (N×2048, L2) và `work/scores.csv` (`sample_id,hardness`), cùng thứ tự, sắp theo `sample_id`

- [x] **Step 1: Viết test lỗi**

```python
def test_hardness():
    assert hardness([]) == 0.0
    assert hardness([0.5]) == pytest.approx(1.0)
    assert hardness([1.0]) == pytest.approx(0.0)
    assert hardness([0.5, 0.75]) == pytest.approx(1.5)

def test_keep_scores():  # COCO: 1 person 2 bicycle 3 car 4 motorcycle 6 bus 8 truck
    assert keep_scores([1, 3, 5, 8], [0.9, 0.04, 0.9, 0.05]) == [0.9, 0.05]
```

- [x] **Step 2:** Chạy `python -m pytest tests/test_features.py -v`. Kỳ vọng: FAIL
- [x] **Step 3: Cài đặt.** `resnet50(ResNet50_Weights.IMAGENET1K_V2)` bỏ `fc`; `fasterrcnn_resnet50_fpn(COCO_V1)`, `box_score_thresh=0.05`; batch 1, GPU rồi lùi CPU khi hết bộ nhớ. Manifest không có dòng `pool` → dừng với thông báo chạy `confirm`
- [x] **Step 4:** Chạy lại test. Kỳ vọng: PASS

**Ghi chú thực hiện (2026-11-30):** lệch so với kế hoạch:
- ResNet50: cạnh ngắn 224, không cắt giữa. Cách cắt mặc định chỉ giữ khoảng 29% bề ngang ảnh KITTI.
- Kiểm checksum từng ảnh trước khi chạy, dừng nếu ảnh thiếu hoặc bị đổi.
- Kiểm cả hai kiến trúc trên GPU với trọng số ngẫu nhiên; trọng số thật tải ở Task 6.

### Task 3: Chọn ảnh

**Files:** Create `src/choose.py`; Test `tests/test_choose.py`

**Interfaces — Produces:** `choose_random(ids, k, seed) -> list[str]`; `choose_proposed(ids, emb, hard, k, seed) -> list[str]`; `choose_hard(ids, hard, k) -> list[str]`; `work/chosen.csv` (`method,rank,sample_id`, hai method)

- [x] **Step 1: Viết test lỗi**
  - `test_random_repeatable`: cùng seed cho cùng kết quả, kể cả khi `ids` vào đảo thứ tự; 20 ảnh không trùng
  - `test_one_per_cluster`: 3 cụm tách rõ, k=3 → mỗi cụm đúng ảnh khó nhất, thứ tự theo điểm giảm dần
  - `test_tie_break`: điểm bằng nhau → `sample_id` nhỏ hơn
  - `test_empty_cluster`: mọi embedding giống nhau, k=3 → `ValueError`
  - `test_pool_too_small`: 5 ảnh, k=20 → `ValueError`
  - `test_no_labels_used`: mã nguồn `choose.py` không chứa `group_id` hoặc `tracklet`
- [x] **Step 2:** Chạy `python -m pytest tests/test_choose.py -v`. Kỳ vọng: FAIL
- [x] **Step 3: Cài đặt.** Random: `default_rng(seed).choice(sorted(ids), k, replace=False)`. K-means: `n_init=10`, `random_state=seed`
- [x] **Step 4:** Chạy lại test. Kỳ vọng: PASS

**Ghi chú thực hiện (2026-11-30):** thêm so với kế hoạch:
- `load_inputs` dừng nếu vector, điểm và kho không khớp hoặc có NaN.
- `choose_proposed` sắp ảnh theo `sample_id` trước k-means để không phụ thuộc thứ tự đầu vào.

### Task 4: Phiếu duyệt ẩn

**Files:** Create `src/review.py`; Test `tests/test_review.py`

**Interfaces — Produces:**
- `make_sheets(chosen, seed) -> (images, pairs, key)`; `images`: `code,hard`; `pairs`: `pair_code,left_code,right_code,near_duplicate`
- `export(chosen, images, pairs, key, manifest) -> (selected, pairs_out)`
- `agreement(first, second, col) -> (same, total)`
- Đầu ra: `evidence/review_images.csv`, `evidence/review_pairs.csv`, `work/review.html`, `work/key.csv`

- [x] **Step 1: Viết test lỗi**
  - `test_blind`: phiếu không có cột `method`, `sample_id`, `rank`; mã không chứa số đoạn
  - `test_shared_once`: ảnh và cặp chung hai cách chỉ xuất hiện một lần trong phiếu nhưng xuất đủ cho cả hai method
  - `test_all_pairs`: 190 cặp mỗi method, không cặp nào lặp kể cả đảo chiều
  - `test_blank_rejected`: ô trống → `ValueError` nêu mã còn thiếu
  - `test_excel_bool`: `TRUE` và BOM → `true`; giá trị `x` → `ValueError`
  - `test_no_overwrite`: phiếu đã có ô điền → `FileExistsError`
  - `test_agreement`: 10 ảnh, khác 1 → `(9, 10)`
- [x] **Step 2:** Chạy `python -m pytest tests/test_review.py -v`. Kỳ vọng: FAIL
- [x] **Step 3: Cài đặt.** CLI `sheets`, `second` (10 ảnh và 20 cặp, seed 17, ghi `evidence/review2_*.csv`), `export`. `review.html` chạy offline, nhúng ảnh dạng base64 để đường dẫn không lộ đoạn, hiện luật mục 5 của spec, bấm phím Y/N và nút tải CSV đã điền, lưu tiến độ bằng `localStorage`. Cặp hiện hai ảnh cạnh nhau. `reference` của `selected` trỏ `evidence/review_images.csv`, của `pairs` trỏ `evidence/review_pairs.csv`
- [x] **Step 4:** Chạy lại test. Kỳ vọng: PASS

**Ghi chú thực hiện (2026-11-30):** lệch so với kế hoạch:
- Hai ảnh của một cặp xếp trên dưới thay vì cạnh nhau, vì ảnh KITTI rất dẹt.
- Trang dùng ảnh JPEG chất lượng 90 thay PNG để nhẹ; tệp gốc không đổi.
- `export` dựng lại phiếu từ `chosen.csv` và từ chối phiếu hoặc khóa không khớp.
- Thêm tệp `src/review_page.html` làm khuôn trang.
- Đã chạy Task 1-4 bằng lệnh thật trong bản sao tạm (ảnh giả, trọng số ngẫu nhiên) và bấm thử trang trong Edge.

### Task 5: Chỉ số và kiểm định dạng

**Files:** Create `src/evaluate.py`, `src/validate.py`; Test `tests/test_evaluate.py`, `tests/test_validate.py`

**Interfaces — Consumes:** `choose_random`, `choose_hard`, CSV đã xuất. **Produces:** `metrics(selected, pairs, pool_scenes) -> DataFrame`; `random_scene_counts(manifest, k, n=1000) -> list[int]`; `validate(root: Path) -> list[str]` (rỗng là đạt)

- [x] **Step 1: Viết test lỗi**
  - `test_metrics`: dữ liệu giả 4 ảnh/cách → đúng tử số và mẫu số của số cảnh, cặp gần trùng, mẫu khó
  - `test_random_counts`: 1000 giá trị, seed 0–999, lặp lại được
  - `test_valid_passes`: bộ giả hợp lệ → `[]`
  - `test_invalid` (parametrize, mỗi ca cho đúng một lỗi nêu tên tệp): sai tiêu đề cột; rank thiếu 20; ID không có trong manifest; `role=excluded`; `rights_status=review`; cặp đảo chiều; hai ảnh khác method; 189 cặp; cờ `TRUE`; `k=15` trong JSON; `group_id` trống
- [x] **Step 2:** Chạy `python -m pytest tests/test_evaluate.py tests/test_validate.py -v`. Kỳ vọng: FAIL
- [x] **Step 3: Cài đặt.** `evaluate.py` in bảng Markdown và ghi `evidence/results.md`, gồm vị trí của proposed trong 1000 lần random và số cảnh của "chỉ độ khó". Nhãn che khuất: chỉ thêm nếu người làm cung cấp devkit xác nhận cách mã hóa; nếu không, ghi "không dùng"
- [x] **Step 4:** Chạy toàn bộ `python -m pytest tests -v`. Kỳ vọng: PASS

**Ghi chú thực hiện (2026-11-30):** lệch so với kế hoạch:
- `evaluate.py` tạo `selected_baseline.jpg` và `selected_proposed.jpg` vì đề yêu cầu hiển thị ảnh đã chọn. Chỉ đặt vào `evidence/` khi mọi ảnh có `share_allowed=yes`, nếu không thì vào `work/`.
- Không dùng nhãn che khuất KITTI; kết quả phụ chỉ so số cảnh.
- `validate.py` kiểm thêm chỗ giữ chỗ trong README và cột manifest còn trống.

### Task 6: Chạy thật và hồ sơ nộp

**Files:** Modify `submission.json`, `data_manifest.csv`, `evidence/*.csv`, `README.md` (chỉ phần Khung báo cáo)

- [ ] **Step 1 (người làm):** Đăng ký KITTI, đọc điều khoản, tải từng zip, chạy `extract`, xóa zip
- [ ] **Step 2:** `python src/prepare.py manifest`; kiểm số dòng bằng số PNG trong `work/`
- [ ] **Step 3 (người làm):** `python src/prepare.py confirm ...`
- [ ] **Step 4:** Điền `protocol` trong `submission.json` **trước** khi chọn ảnh, chép luật mục 5 của spec; `status` giữ `draft`
- [ ] **Step 5:** `features.py`, `choose.py`, `review.py sheets`. Chạy `choose.py` hai lần, `chosen.csv` phải giống hệt
- [ ] **Step 6 (người làm):** Duyệt ảnh và cặp; vài giờ sau duyệt lần 2
- [ ] **Step 7:** `review.py export`, `evaluate.py`
- [ ] **Step 8:** Nháp 6 mục báo cáo từ `results.md`, gồm quyền của trọng số torchvision, khai báo dùng AI, ca sai lấy từ dữ liệu thật
- [ ] **Step 9 (người làm):** Đọc tài liệu kỹ thuật, sửa báo cáo, điền `group_id`, đổi `status`
- [ ] **Step 10:** `python src/validate.py`. Kỳ vọng: in `OK`, mã thoát 0
