# Thiết kế: Chọn mẫu đa dạng trong ngân sách gán nhãn (Day 16, Đề C)

Trạng thái: đã duyệt 2026-11-30. Ký hiệu: **[Chốt]** đã thống nhất, **[Đề xuất]** người viết tự chọn, có thể đổi khi duyệt.

## 1. Mục đích

Với cùng kho và cùng 20 ảnh, cách chọn kết hợp đa dạng và độ khó có phủ nhiều cảnh hơn, ít cặp gần trùng hơn chọn ngẫu nhiên không, và tỷ lệ mẫu khó thay đổi thế nào?

Người làm: một người. Cần đủ tệp theo mẫu nộp, chạy lại được và giải thích được khi demo.

**Ngoài phạm vi:** huấn luyện detector, vẽ nhãn mới, kết luận về mAP.

**Coi là hỏng nếu:** dùng nhãn khi chọn ảnh; dùng cụm hoặc embedding để chấm đa dạng; tự điền kết quả duyệt mắt; đổi seed, K hoặc luật sau khi xem kết quả. Kết quả xấu vẫn báo đúng.

## 2. Dữ liệu

**[Chốt]** KITTI Raw, bản synced+rectified, camera 02.

**Cập nhật 2026-12-01 [Chốt]:** chỉ dùng sáu đoạn 0001, 0002, 0020, 0048, 0052, 0060. Kho giảm từ 10 xuống 6 đoạn ngày 2026-12-01 vì dung lượng tải (dùng mạng di động). Quyết định có trước khi chấm điểm và chọn ảnh, khi mới có 8 ảnh của đoạn 0048. Phần dưới là kho mười đoạn ban đầu, giữ lại để đối chiếu.

**[Đề xuất]** Mười đoạn ngày 2011_09_26. Dung lượng zip đo bằng HTTP HEAD ngày 2026-11-30:

| Đoạn | MB | Đoạn | MB |
|---|---|---|---|
| 0001 | 459 | 0035 | 512 |
| 0002 | 320 | 0046 | 487 |
| 0005 | 646 | 0048 | 84 |
| 0017 | 470 | 0052 | 285 |
| 0020 | 367 | 0060 | 299 |

- Tổng tải khoảng 3,9 GB, ổ C còn 4,2 GB. Xử lý **từng đoạn**: tải, trích ảnh camera 02 và nhãn, xóa zip. Dừng nếu ổ còn dưới 1,5 GB.
- Lấy mọi khung có chỉ số chia hết cho 3. Kho ước tính khoảng 300 ảnh; ghi số thật sau khi tải.
- Số khung không đều giữa các đoạn được giữ nguyên và ghi là giới hạn.
- Mười đoạn chọn vì nhẹ và có nhãn, không đại diện cho toàn bộ KITTI.
- Nếu một đoạn lỗi, bỏ đoạn đó và ghi lại trước khi chọn ảnh. Không thay đoạn sau khi đã thấy kết quả.

**Quyền sử dụng.** Trang chủ KITTI (đọc 2026-11-30) ghi CC BY-NC-SA 3.0 và chỉ dùng cho mục đích học thuật. Trang raw data yêu cầu **đăng nhập** để tải.

- Người làm tự đăng ký, đọc điều khoản và tải. Script nhận zip đã tải, không tải vòng qua bước đăng nhập.
- `rights_checked_by`, `rights_status` và `share_allowed` do người làm xác nhận. Trước đó để `review` và `role=excluded`, không chạy bước chọn.
- Repo không chứa kho ảnh. Ảnh đã chọn chỉ được hiển thị khi người làm xác nhận được chia sẻ, kèm ghi nguồn và giấy phép.
- Cần kiểm và ghi quyền của trọng số mô hình torchvision.

## 3. Phương án đã cân nhắc

| Phương án | Được | Mất |
|---|---|---|
| **K-means 20 cụm, lấy ảnh khó nhất mỗi cụm (chọn)** | Không cần trọng số, dễ demo | Cụm toàn ảnh dễ vẫn chiếm suất |
| Top-100 khó rồi k-center | Giữ độ khó tốt hơn | Thêm tham số 100, dễ chọn ảnh dị biệt |
| Tổng có trọng số | Linh hoạt | Trọng số khó biện minh, dễ bị chỉnh theo kết quả |

Đối chứng **[Chốt]**: ngẫu nhiên, seed 16. Cách "chỉ độ khó" là kết quả phụ, không ghi vào `selected.csv`.

## 4. Pipeline

```
Zip KITTI -> prepare -> data_manifest.csv (pool)
                          |
        +-----------------+----------------+
   ResNet50          Faster R-CNN        Random
        |                 |             (seed 16)
   K-means 20         Điểm khó             |
        +--------+--------+                |
      Ảnh khó nhất mỗi cụm                 |
             (proposed)               (baseline)
                 +-----------+-------------+
                 Trộn, ẩn method, duyệt mắt
                             |
               selected.csv + pairs.csv -> chỉ số
```

Embedding và điểm khó độc lập với nhau. Bước chọn chỉ đọc ảnh, **không** đọc nhãn hay mã đoạn.

1. **Embedding:** ResNet50 ImageNet của torchvision, vector 2048 chiều trước lớp phân loại, chuẩn hóa L2.
2. **Điểm khó:** Faster R-CNN ResNet50-FPN COCO. Giữ các khung thuộc lớp person, bicycle, car, motorcycle, bus, truck có điểm s từ 0,05. Độ bất định mỗi khung: `1 - |2s - 1|`. Điểm ảnh là **tổng** trên các khung; ảnh không có khung nhận 0. **[Đề xuất]** Giới hạn: tổng thiên về ảnh đông vật thể.
3. **Proposed:** k-means 20 cụm, `n_init=10`, `random_state=16`. Mỗi cụm lấy ảnh điểm cao nhất, hòa thì lấy `sample_id` nhỏ hơn. Xếp hạng theo điểm giảm dần. Nếu có cụm rỗng thì dừng và báo lỗi.
4. **Baseline:** sắp kho theo `sample_id`, lấy 20 ảnh không hoàn lại bằng `numpy.random.default_rng(16)`. Rank theo thứ tự rút.
5. Hai danh sách được phép có ảnh chung.

## 5. Luật xác minh, chốt trước khi chọn ảnh

- **Mẫu khó:** có ít nhất một xe, người đi bộ hoặc người đi xe bị che một phần trở lên bởi vật khác và vẫn nhận ra được. Bị cắt ở mép ảnh không tính.
- **Gần trùng:** cùng địa điểm và góc nhìn, bố cục và các vật chính gần như không đổi.
- **Cảnh:** `scene_id` và `group_id` trong manifest là mã đoạn lái xe. Giới hạn: một đoạn dài có thể chứa nhiều nơi khác nhau.
- **Cặp:** kiểm đủ 190 cặp mỗi cách.

Phiếu duyệt trộn ảnh của hai cách, xóa trùng, dùng mã ẩn và không hiện method, điểm hay cụm. Cặp của hai cách cũng trộn theo seed cố định. Người làm điền toàn bộ. Cách ít nhất vài giờ, duyệt lại 10 ảnh và 20 cặp ngẫu nhiên, báo tỷ lệ nhất quán. Ô bỏ trống thì script xuất CSV báo lỗi.

Nhãn che khuất của KITTI tracklet là đối chiếu phụ. Cột `verified` lấy từ duyệt mắt. Cách mã hóa che khuất phải được kiểm trong devkit; nếu không rõ, bỏ phần đối chiếu và ghi lại.

## 6. Kết quả

Cho mỗi cách: số cảnh trên tổng số cảnh trong kho, số cặp gần trùng/190, số mẫu khó/20. Một lần chạy nhỏ, không tuyên bố ý nghĩa thống kê.

Kết quả phụ: số cảnh (và nhãn che khuất nếu dùng được) của 1000 lần random seed 0–999, vị trí của proposed trong phân bố đó, và cách "chỉ độ khó". Kết quả này không đổi danh sách nộp.

## 7. Cấu trúc và đầu ra

```
src/prepare.py    zip -> ảnh + manifest
src/features.py   embedding + điểm khó
src/choose.py     hai danh sách
src/review.py     phiếu duyệt ẩn + xuất evidence
src/evaluate.py   chỉ số + kết quả phụ
src/validate.py   kiểm định dạng bài nộp
tests/            chọn ảnh, cặp, kiểm định dạng (dữ liệu giả)
work/             ảnh và trung gian, không đưa lên git
```

Giữ nguyên `data_manifest.csv`, `evidence/*.csv`, `submission.json`, tên cột và tiêu đề. JSON điền `k=20`, baseline seed 16, proposed seed 16 (k-means có ngẫu nhiên). Cột `reference` trỏ tới phiếu duyệt đã điền trong `evidence/`.

`validate.py` kiểm: cột, rank 1–20, ID có trong manifest với `role=pool` và `rights_status=allowed`, cặp không trùng (kể cả đảo chiều), hai ảnh cùng method, đủ 190 cặp, cờ `true`/`false`.

Môi trường: Python 3.12, torch 2.3.0, torchvision 0.18.0, scikit-learn 1.7.2, RTX 3050 4 GB; có đường lùi sang CPU.

## 8. Phân công

| Việc | Ai |
|---|---|
| Đăng ký, tải KITTI, xác nhận quyền | Người làm |
| Mã, test, bảng kết quả | Claude |
| Duyệt 40 ảnh và 380 cặp (ít hơn nếu có trùng) | Người làm |
| Nháp báo cáo sáu mục, khai báo có dùng AI | Claude viết, người làm sửa và chịu trách nhiệm |
| Ít nhất một tài liệu kỹ thuật | Claude gợi ý, người làm đọc |
| Demo, giải thích một ca sai, tạo repo | Người làm |

## 9. Còn mở

- Làm solo: được phép (người làm xác nhận). `group_id`, hạn nộp, kênh nộp: hỏi Lab Coach.
- Môn học có yêu cầu khai báo hoặc giới hạn dùng AI không.
