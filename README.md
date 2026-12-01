# Day 16 · Đề C · Chọn mẫu đa dạng trong ngân sách gán nhãn

So sánh hai cách chọn cùng số ảnh. Đo mức đa dạng và xem mỗi cách còn giữ được bao nhiêu mẫu khó. Đây là bài làm theo nhóm.

## Nộp bài theo 4 bước

1. Sao chép cả thư mục mẫu của đề C. Giữ nguyên tên tệp và tiêu đề cột CSV.
2. Mở `submission.json`. Điền mã nhóm vào `group_id` và cấu hình thử nghiệm vào mục `protocol`. Giữ nguyên `schema` và `track`. Đổi `status` thành `completed` nếu đã hoàn thành, hoặc `partial` nếu nộp phần đã làm. Với bài chạy lỗi, ghi bước lỗi, log và hướng sửa trong báo cáo.
3. Điền `data_manifest.csv` và các bảng trong `evidence/` rồi lưu CSV dạng UTF-8. Hoàn thành phần **Khung báo cáo nộp bài** bên dưới.
4. Chuẩn bị một link repo hoặc notebook mà người chấm có quyền xem. Đặt README, JSON và CSV cùng bài nộp. Nếu dùng notebook, đính kèm hoặc liên kết tới các tệp minh chứng từ notebook. Xem thông báo của Lab Coach về kênh nộp, thời hạn và ai cần gửi link.

## Cách làm và ghi kết quả

- Chốt `K` trong khoảng **15–25 ảnh** và dùng cùng kho cho cả hai cách. Đối chứng có thể chọn ngẫu nhiên hoặc chỉ chọn theo điểm tin cậy thấp.
- Điền `evidence/selected.csv`. Ghi `method=baseline` hoặc `method=proposed`, đánh `rank` từ 1 đến `K` cho mỗi cách. `verified=true` khi đã xác minh ảnh là mẫu khó, `false` khi đã kiểm và ảnh không khó. Dùng `scene_id=unknown` nếu chưa xác định được cảnh.
- Trong `evidence/pairs.csv`, cả `left_id` và `right_id` phải có trong `selected.csv` với cùng `method`. Ghi mỗi cặp một lần. Cùng cách lấy và kiểm cặp cho hai phương pháp. Nếu chỉ kiểm một phần, ghi số cặp đã kiểm của mỗi cách.
- Báo số nhóm cảnh, số cặp gần trùng trên số cặp đã kiểm và tỷ lệ mẫu khó. Hiển thị các ảnh đã chọn bằng tư liệu được phép chia sẻ. Dùng nhãn hoặc nhận xét độc lập để kiểm chứng độ đa dạng.

## Các cột dễ nhầm

| Trường | Cách điền |
| --- | --- |
| `group_id` | Trong `submission.json` là mã **nhóm học viên**. Trong `data_manifest.csv` là mã **cảnh, chuyến, phiên thu hoặc người tham gia** dùng để gom mẫu liên quan. Dùng `unknown` khi chưa xác định. |
| `sample_id`, `source_item_id` | `sample_id` là mã nhóm đặt để nối manifest với các bảng minh chứng. `source_item_id` là mã mẫu tại nguồn. |
| `role` | `train` = huấn luyện, `dev` = phát triển, `pool` = kho ứng viên hoặc nguồn đang phân tích, `test` = kiểm tra độc lập, `excluded` = loại khỏi thử nghiệm. Mẫu trong danh sách đã chọn phải thuộc `pool`. Tách các nhóm mẫu liên quan khi chúng thuộc những tập cần độc lập. |
| Quyền sử dụng | Ghi nguồn, URL, giấy phép hoặc điều khoản dùng, mục đích dùng, ngày và người kiểm quyền. `rights_status` dùng `allowed`, `review` hoặc `blocked`. `share_allowed` dùng `yes`, `no` hoặc `review`. Đưa mẫu chưa rõ quyền dùng vào `excluded`. Chỉ chia sẻ tư liệu gốc khi có quyền chia sẻ. |
| `seed`, `reference` | `seed` là số nguyên để có thể lặp lại lựa chọn ngẫu nhiên. Dùng `null` cho cách chạy tất định. `reference` ghi vị trí bằng chứng đã kiểm trong báo cáo hoặc tệp được phép chia sẻ. Các cờ trong CSV dùng `true` hoặc `false`. |

## Ví dụ điền mẫu

Các ID, số liệu và nguồn dưới đây là dữ liệu giả lập. Khi nộp, thay bằng dữ liệu của nhóm.

`submission.json`

```json
{
  "schema": "day16-codex-v1",
  "group_id": "NHOM-DEMO",
  "track": "C",
  "status": "completed",
  "protocol": {
    "pool": "kho-demo-v1",
    "evaluation_unit": "image",
    "baseline": {
      "name": "Chọn ngẫu nhiên",
      "seed": 16
    },
    "proposed": {
      "name": "Chọn từ nhiều cụm ảnh",
      "seed": 16
    },
    "split_rule": "Cả hai cách chọn từ cùng kho ứng viên.",
    "verification_rule": "Dùng nhãn xem lại bằng mắt để xác nhận cảnh và các mẫu khó.",
    "k": 15,
    "pair_review_rule": "Lấy cùng số cặp theo một quy tắc cho mỗi cách rồi kiểm bằng mắt.",
    "hard_sample_rule": "Mẫu khó có đối tượng mục tiêu bị che khuất một phần."
  }
}
```

`data_manifest.csv` minh họa một dòng. Thêm một dòng cho mỗi mẫu dùng trong các bảng minh chứng.

```csv
sample_id,source_name,source_url,source_version,source_item_id,access_date,license_ref,rights_status,approved_use,rights_checked_on,rights_checked_by,share_allowed,transformations,checksum,role,group_id
img-01,DuLieuDemo,https://example.org/day16-demo,v1,goc-01,2026-11-29,Giay-phep-demo,allowed,lab,2026-11-29,Nguoi-kiem-demo,no,none,,pool,scene-01
```

Bảng `selected.csv` trích hai dòng đầu của mỗi cách. Với `K=15`, tiếp tục điền hạng 3 đến 15 cho mỗi cách, rồi thêm các cặp thực sự đã kiểm.

`evidence/selected.csv`

```csv
method,rank,sample_id,verified,reference,scene_id
baseline,1,img-01,true,README.md,scene-01
baseline,2,img-02,false,README.md,scene-01
proposed,1,img-16,true,README.md,scene-08
proposed,2,img-17,false,README.md,scene-09
```

`evidence/pairs.csv`

```csv
method,left_id,right_id,near_duplicate,reference
baseline,img-01,img-02,true,README.md
proposed,img-16,img-17,false,README.md
```

Trong các dòng minh họa, cặp đối chứng gần trùng còn cặp đề xuất không gần trùng. Tính tỷ lệ mẫu khó và số nhóm cảnh sau khi điền đủ danh sách của hai cách.

## Khung báo cáo nộp bài

> **Trạng thái: nộp một phần (`partial`).** Đã xong bài toán, luật so sánh, công cụ và kiểm thử. **Chưa chọn ảnh, chưa duyệt bằng mắt, chưa có số liệu so sánh hai cách.** `selected.csv` và `pairs.csv` vì vậy chỉ có tiêu đề. Không có số nào trong báo cáo này là kết quả so sánh.

### Vấn đề và nghiên cứu

**Phạm vi.** Với ngân sách K = 20 ảnh, so sánh hai cách chọn ảnh từ cùng một kho ảnh đường phố. Bài không huấn luyện mô hình và không kết luận về độ chính xác của mô hình.

**Câu hỏi.** Chọn theo "đa dạng + khó" có phủ nhiều cảnh hơn, ít cặp gần trùng hơn chọn ngẫu nhiên không, và tỷ lệ mẫu khó thay đổi ra sao?

**Giả thuyết.** Ít cặp gần trùng hơn, nhiều cảnh hơn, mẫu khó không giảm. Giả thuyết chưa được kiểm.

**Phương pháp.** Chia kho thành 20 cụm bằng k-means trên embedding ResNet50, rồi mỗi cụm lấy ảnh có điểm khó cao nhất. Đã cân nhắc hai phương án khác:

| Phương án | Lý do không chọn |
|---|---|
| Lọc 100 ảnh khó nhất rồi k-center | Thêm một tham số, dễ chọn ảnh dị biệt |
| Tổng có trọng số của độ khó và đa dạng | Trọng số khó biện minh, dễ bị chỉnh theo kết quả |

**Tài liệu liên quan.** O. Sener, S. Savarese, *Active Learning for Convolutional Neural Networks: A Core-Set Approach*, ICLR 2018, arXiv:1708.00489. Tài liệu này đặt việc chọn ảnh thành bài toán core-set và là cơ sở của phương án k-center nêu trên. Trích dẫn và phần tóm tắt đã đối chiếu với trang arXiv ngày 2026-12-01 bằng trợ lý AI. Phần đọc và nhận xét của người làm: chưa ghi nhận.

### Dữ liệu và quyền sử dụng

**Nguồn.** KITTI Raw Data, ngày 2011_09_26, bản synced+rectified, camera `image_02`. Chọn KITTI vì có khung hình liên tiếp (sinh cặp gần trùng tự nhiên) và có mã đoạn lái xe để đếm cảnh.

**Kho dự kiến.** Sáu đoạn 0001, 0002, 0020, 0048, 0052, 0060, lấy mọi khung có chỉ số chia hết cho 3. Mỗi đoạn là một cảnh. Kho giảm từ 10 xuống 6 đoạn ngày 2026-12-01 vì dung lượng tải (dùng mạng di động). Quyết định có trước khi chấm điểm và chọn ảnh, khi mới có 8 ảnh của đoạn 0048.

**Kho hiện có.** 1/6 đoạn (0048), 8 ảnh, mỗi ảnh 1242×375. Đã liệt kê trong `data_manifest.csv` với `role=excluded`, vì bước xác nhận quyền chưa được ghi.

**Quyền dữ liệu.** Trang chủ KITTI (https://www.cvlibs.net/datasets/kitti/, đọc ngày 2026-11-30) ghi giấy phép CC BY-NC-SA 3.0 và chỉ dùng cho mục đích học thuật. Trang tải yêu cầu đăng nhập. Repo không chứa ảnh KITTI.

**Quyền mô hình.** Dự kiến dùng trọng số ResNet50 `IMAGENET1K_V2` và Faster R-CNN ResNet50-FPN `COCO_V1` của torchvision. Mã torchvision theo giấy phép BSD 3-Clause. README của torchvision (https://github.com/pytorch/vision, đọc ngày 2026-12-01) không nêu một giấy phép chung cho trọng số, mà ghi rằng trọng số có thể mang điều khoản riêng theo dữ liệu huấn luyện và người dùng tự xác định quyền. Trọng số chưa được tải, việc dùng chúng cho mục đích học tập chờ người làm xác nhận.

**Chia tập.** Không huấn luyện nên không chia train/test. Bước chọn chỉ đọc ảnh, không đọc nhãn hay mã đoạn.

**Giới hạn.** Các đoạn được chọn vì nhẹ, không đại diện cho toàn bộ KITTI. Số khung giữa các đoạn không đều. Một đoạn dài có thể chứa nhiều nơi.

### Cài đặt và chạy lại

Python 3.12, các thư viện trong `requirements.txt`. torch và torchvision trên máy làm bài là bản `cu121`, chạy với RTX 3050 4 GB và có đường lùi sang CPU.

```powershell
pip install -r requirements.txt
python -m pytest tests -q -W ignore

python src/prepare.py extract "<đường dẫn>\2011_09_26_drive_0048_sync.zip"   # lặp cho từng đoạn
python src/prepare.py manifest --access-date <YYYY-MM-DD> --drive-date 0048=2026-11-30
python src/prepare.py confirm --checker "<tên>" --date <YYYY-MM-DD> --share <yes|no|review>
python src/features.py          # embedding và điểm khó
python src/choose.py            # 20 ảnh mỗi cách, seed 16
python src/review.py sheets     # duyệt work/review.html, chép phiếu vào evidence/
python src/review.py second     # vài giờ sau: duyệt work/review2.html
python src/review.py export
python src/evaluate.py
python src/validate.py
```

Cấu hình và các luật nằm trong `submission.json`, ghi trước khi chọn ảnh. **Bước chạy lại được khi demo:** lệnh `extract` với đoạn 0048, kỳ vọng in ra `Đã trích 8 ảnh`.

### Đối chứng và kết quả

**Điều kiện so sánh.**

| | Đối chứng (baseline) | Đề xuất (proposed) |
|---|---|---|
| Kho, K | Cùng kho, K = 20 | Cùng kho, K = 20 |
| Cách chọn | Ngẫu nhiên không hoàn lại | Mỗi cụm lấy ảnh khó nhất |
| Seed | 16 | 16 |

Điểm khó của ảnh là tổng `1 − |2s − 1|` trên các khung phát hiện người và xe có độ tin cậy s từ 0,05. Điểm này chỉ dùng để chọn. Mẫu khó được xác minh bằng mắt, cặp gần trùng kiểm đủ 190 cặp mỗi cách, phiếu duyệt trộn và giấu tên cách chọn. Số cảnh đếm theo mã đoạn, không đếm theo cụm, vì mỗi cụm lấy một ảnh nên số cụm luôn đạt tối đa.

**Kết quả so sánh: chưa có.**

| Chỉ số | Đối chứng | Đề xuất |
|---|---|---|
| Số cảnh | chưa đo | chưa đo |
| Cặp gần trùng / 190 | chưa đo | chưa đo |
| Mẫu khó / 20 | chưa đo | chưa đo |

**Phần đã kiểm chứng.**

| Nội dung | Kết quả |
|---|---|
| Test tự động | 122/122 đạt |
| Chạy hết các bước bằng ảnh giả và trọng số ngẫu nhiên | Chạy được, chỉ kiểm công cụ |
| Trích đoạn KITTI thật 0048 | 8 ảnh, cả 8 mở được |
| Rà soát độc lập bằng một phiên AI khác | 8 lỗi quan trọng, đã sửa kèm test tái hiện |

### Phân tích lỗi và bước tiếp theo

**Bước bị dừng.** Tạo kho ảnh (bước 1). Log của `manifest` ngày 2026-12-01:

```
Manifest có 8 ảnh. Đoạn thiếu: ['0001', '0002', '0020', '0052', '0060']
```

Log của `features.py` ngày 2026-12-01:

```
LỖI: Kho trống. Hãy chạy prepare.py confirm sau khi kiểm quyền
```

**Nguyên nhân.** Quyền dùng chưa được xác nhận nên cả 8 ảnh còn `excluded`. Kể cả khi đã xác nhận, mới tải được 1/6 đoạn, tức 8 ảnh, trong khi cần ít nhất 20 ảnh để chọn K = 20. Phần còn lại khoảng 1,73 GB. Không hạ K hay lấy dày khung của một đoạn để lấp chỗ trống, vì khi đó chỉ có một cảnh và phép so sánh không còn ý nghĩa.

**Một lỗi đã gặp và sửa.** Tiền xử lý mặc định của ResNet50 cắt phần giữa, trong khi ảnh KITTI rất dẹt, nên mô hình chỉ thấy khoảng 29% bề ngang. Hai ảnh khác nhau ở hai bên đường có thể bị coi là giống nhau. Đã đổi sang thu nhỏ giữ tỷ lệ, không cắt, và thêm test.

**Giới hạn của phương pháp.**
- Cụm toàn ảnh dễ vẫn chiếm một suất.
- Điểm khó lấy tổng nên thiên về ảnh đông vật thể.
- Chọn ngẫu nhiên có thể đã phủ gần hết 6 đoạn, nên số cảnh có thể khó phân biệt hai cách.
- Một người duyệt và người đó biết thuật toán. Mẫu nhỏ, không kết luận thống kê.

**Bước tiếp theo.** Tải đủ đoạn, xác nhận quyền, chọn ảnh, duyệt hai lượt, tính chỉ số, phân tích một ca sai từ kết quả thật.

### Demo và đóng góp

**Đóng góp.** Bài làm cá nhân (mã 03219), Lab Coach đã cho phép làm một mình.

| Việc | Người thực hiện |
|---|---|
| Chọn đề, sơ đồ pipeline ban đầu, duyệt thiết kế, tải dữ liệu | Người làm |
| Bản thiết kế, mã nguồn, test, slide và bản nháp báo cáo | Trợ lý AI (Claude), theo phương án người làm duyệt |
| Xác nhận quyền, duyệt bằng mắt | Người làm, chưa thực hiện |

**Demo.** Slide ở `slides/thuyet-trinh.html`. Phần demo chạy được là trích đoạn 0048 và chạy test. Chưa có ca sai từ kết quả thật để giải thích, nên phần demo giải thích lỗi cắt ảnh nêu ở trên.
