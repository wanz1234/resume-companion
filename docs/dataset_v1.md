# Dataset v1: phát hiện mục trong CV

Phiên bản: `dataset-v1`. Dùng để train và test YOLO tìm các mục trên ảnh trang CV, rồi cắt chữ theo từng mục.

## 1. Định dạng

- Ảnh PNG, mỗi ảnh là một trang CV, 150 dpi (A4 ≈ 1240×1754 px, Letter ≈ 1275×1650 px).
- Nhãn theo định dạng YOLO: mỗi box một dòng `class_id x_center y_center width height`, toạ độ chuẩn hoá về 0–1.
- Cấu trúc thư mục (Ultralytics):

```
data/dataset_v1/
  data.yaml
  split.csv
  images/{train,val,test}/*.png
  labels/{train,val,test}/*.txt
```

## 2. Các class (thứ tự id cố định)

| id | class | id | class |
|---|---|---|---|
| 0 | contact_info | 5 | projects |
| 1 | summary | 6 | certs_awards |
| 2 | education | 7 | publications |
| 3 | experience | 8 | other |
| 4 | skills | | |

Một box bao một mục, gồm cả tiêu đề và nội dung. Quy tắc chi tiết: `docs/labeling_guide_v1.md`.

## 3. Các tập và số lượng

| Tập | Nguồn | Số ảnh | Số box |
|---|---|---|---|
| train | synthetic | 850 | 5672 |
| val | synthetic | 150 | 971 |
| test | CV thật / CV mẫu công khai, gán tay | 48 (30 CV) | 224 |

Số box mỗi class:

| Tập | contact | summary | education | experience | skills | projects | certs_awards | publications | other |
|---|---|---|---|---|---|---|---|---|---|
| train | 850 | 607 | 841 | 841 | 843 | 508 | 426 | 247 | 509 |
| val | 150 | 97 | 149 | 150 | 150 | 89 | 70 | 39 | 77 |
| test | 42 | 13 | 30 | 42 | 30 | 9 | 22 | 4 | 32 |

Không rò rỉ giữa các tập: train/val chỉ có synthetic, chia theo từng trang (mỗi trang một seed riêng); test chỉ có CV thật, mỗi CV nằm trọn trong test. `src/dataset/validate_dataset.py` kiểm điều này.

## 4. Dữ liệu synthetic (train/val)

- Sinh bằng `src/synth/generate.py`: dữ liệu giả (Faker) -> HTML (Jinja2, 3 template: `t1_classic`, `t2_sidebar`, `t3_banner`, ngẫu nhiên font/màu/cỡ/thứ tự mục/khổ A4–Letter) -> Chromium (Playwright) đo box từng mục bằng JavaScript -> PDF -> PNG.
- Nhãn sinh tự động, kiểm tự động mỗi trang: mọi từ nằm trong một box (`word_coverage = 100%`) và không có hai box chồng nhau. Bộ v1: 1000 trang, seed 10000–10999, 0 trang lỗi.
- Kiểm bằng mắt: 120/120 ảnh ở N4 và một mẫu ảnh của bộ cuối.

## 5. Dữ liệu thật (test)

- 30 CV, 50 trang; loại 2 trang không phải CV, còn 48 trang. 17 CV 1 cột, 13 CV 2 cột / sidebar.
- Gán tay bằng Label Studio, chuyển sang YOLO bằng `src/real_cv/ls_to_yolo.py`.
- Độ nhất quán khi gán: gán lại trang 1 của 5 CV, so với lần đầu: IoU trung bình 0.930 (thấp nhất 0.791), ghép được 28/30 box, lệch class 1/28.

## 6. Dựng lại dataset

```powershell
python src\synth\generate.py --n 1000 --out data/synthetic/n8_final --seed 10000
python src\real_cv\ls_to_yolo.py --json data\real_cv_private\ls_export.json
python src\real_cv\mask_pii.py --id real_009
python src\dataset\build_dataset.py --synth data/synthetic/n8_final
python src\dataset\validate_dataset.py
```

Phần synthetic dựng lại được hoàn toàn từ seed. Phần CV thật cần PDF gốc và file xuất Label Studio.

## 7. Hạn chế

- Tập test nhỏ (48 trang) và phần lớn là CV mẫu công khai chứ không phải CV nộp thật; phần liên hệ của các mẫu Overleaf do nhóm điền lại. Kết quả trên test chỉ mang tính tham khảo.
- Một số class rất ít mẫu trong test: publications (4 box), projects (9 box).
- Synthetic chỉ có 3 kiểu template, nên có khoảng cách miền (domain gap) với CV thật.
- Nhãn tay có thể chặt hơn nhãn synthetic vài pixel (chân chữ).
- Chỉ có 1 CV tiếng Việt.
