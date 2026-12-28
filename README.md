# Resume Companion: CV Section Detection

Phần AI của dự án Resume Companion: từ ảnh trang CV, tìm vị trí từng mục (học vấn, kinh nghiệm, kỹ năng...), rồi đọc chữ theo từng mục.

## 1. Bài toán tổng quát

Đọc chữ cả trang PDF bằng PyMuPDF, pdfplumber bị trộn cột khi CV có 2 cột hoặc sidebar: dòng của cột trái và cột phải xen vào nhau, nên không tách được mục nào là mục nào.
Hướng giải quyết: tìm vùng của từng mục trước (bounding box + class), sau đó mới đọc chữ trong từng vùng.

9 class: `0 contact_info`;`1 summary`;`2 education`;`3 experience`;`4 skills`;`5 projects`;`6 certs_awards`;`7 publications`;`8 other`

## 2. Pipeline

```
Dữ liệu train:
    Faker -> HTML -> Chromium (Playwright) đo toạ độ từng mục bằng JS -> PDF -> PNG 150 dpi + nhãn YOLO tự động -> kiểm tự động (word_coverage, box chồng nhau) + kiểm bằng mắt

Dữ liệu test: 
    PDF CV mẫu công khai -> PNG 150 dpi -> Label Studio (gán tay) -> nhãn YOLO -> đo độ nhất quán gán nhãn (IoU giữa 2 lần gán)

dataset v1 -> YOLO26n (Ultralytics, Colab T4) -> đánh giá val (synthetic) / test (thật)
```

## 3. Dataset v1

| Tập | Nguồn | Số trang |
|---|---|---|
| train | synthetic | 850 |
| val | synthetic | 150 |
| test | CV mẫu công khai, gán tay | 48 (30 CV) |

- Nhãn test: 224 box; độ nhất quán gán nhãn khi gán lại 5 trang IoU 0.930.
- CV thật chỉ nằm trong test.
- Thẻ mô tả dataset: [`docs/dataset_v1.md`](docs/dataset_v1.md). Nguồn và giấy phép các CV mẫu: [`docs/cv_sources_public.csv`](docs/cv_sources_public.csv).

## 4. Cấu trúc thư mục

```
src/synth/        sinh CV synthetic (generate.py, fake_cv.py, templates/*.j2)
src/real_cv/      nhập PDF, render trang, chuyển nhãn Label Studio -> YOLO, đo IoU, che PII
src/dataset/      build_dataset.py, validate_dataset.py
src/week4/        so sánh Gemini vs PyMuPDF (đáp án, 2 baseline, chấm điểm)
docs/             hướng dẫn gán nhãn, log từng mốc, kết quả
```

## 5. Cách chạy

Python 3.12, Windows PowerShell (Linux/macOS tương tự).

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install faker jinja2 playwright pymupdf pillow google-genai
playwright install chromium
```

Sinh dữ liệu synthetic và dựng dataset: `docs/dataset_v1.md`.
Train: notebook Colab. So sánh ở tuần 4

```powershell
python src/week4/gt_text.py
python src/week4/baseline_pymupdf.py
$env:GEMINI_API_KEY = "<key>"
python src/week4/baseline_gemini.py --model <tên-model> --runs 3
python src/week4/score.py
```

## 6. Kết quả

### 6.1 YOLO26n

| Tập | mAP50 |
|---|---|
| val (synthetic) | **0.993** |
| test (CV thật) | **0.116** |

Test theo class (mAP50): contact_info 0.465 · summary 0.104 · education 0.089 · experience 0.068 · skills 0.095 · projects 0.007 · certs_awards 0.059 · publications 0.100 · other 0.055.

-> Domain gap rất lớn: mô hình gần như hoàn hảo trên synthetic nhưng kém trên CV thật. Sẽ nhầm mô hình đã tốt khi chỉ nhìn vào val.[`docs/train_v1_log.md`](docs/train_v1_log.md).

### 6.2 So sánh cách lấy chữ theo mục khi chưa dùng YOLO

Hai cách, chấm bằng token F1 giữa chữ dự đoán và chữ trong box gán tay (theo CV, class):
- (B) PyMuPDF: đọc chữ cả trang, tách mục bằng luật tiêu đề, không dùng mô hình.
- (A) Gemini (gemini-3.8-flash): gửi PDF, yêu cầu trả JSON 9 mục, chữ nguyên văn.

| Cách | Số CV | F1 | CV 1 cột | CV 2 cột | Tìm thấy mục | Đoán thừa |
|---|---|---|---|---|---|---|
| PyMuPDF + luật tiêu đề | 29 | 0.792 | 0.767 | 0.821 | 0.920 | 0.041 |
| PyMuPDF + luật tiêu đề | 10 (tập Gemini) | 0.782 | 0.672 | 0.868 | 0.930 | 0.061 |
| Gemini (1 lần) | 10 | 0.895 | 0.833 | 0.944 | 1.000 | 0.152 |

- Gemini tốt hơn PyMuPDF trên cùng 10 CV, nhất là ở `skills`, `certs_awards`, `other`. Ngược lại, Gemini đoán thừa nhiều hơn, phải gửi CV ra ngoài, phụ thuộc hạn mức API, và không cho vị trí mục.
- PyMuPDF hỏng chủ yếu vì luật tiêu đề bỏ sót tiêu đề (6/8 CV kém nhất là CV 1 cột), không phải vì trộn cột. Token F1 không xét thứ tự từ nên chưa đo được đầy đủ tác hại của trộn cột.
=> mốc để so khi ghép YOLO + đọc chữ theo vùng .

[`docs/week4_log.md`](docs/week4_log.md).

### 6.3 Số liệu bổ sung

So sánh YOLO, PyMuPDF và Gemini trên cùng thước đo, kèm tốc độ, kích thước model và kết quả trên ảnh scan / giả ảnh chụp: [`docs/bao_cao_so_lieu_v1.md`](docs/bao_cao_so_lieu_v1.md).

## 7. Hạn chế

- Tập test nhỏ (30 CV, 48 trang), phần lớn là CV mẫu/template, chỉ 1 CV tiếng Việt.
- Ít mẫu `publications`, `projects` -> chỉ số theo class này dao động mạnh.
- Synthetic chỉ có 3 template -> chưa đủ đa dạng, là nguyên nhân chính của domain gap.
- So sánh Gemini phụ thuộc model và thời điểm gọi.


## 8. Liên kết

- Notebook train (Colab): [!-- LINK COLAB --](https://colab.research.google.com/drive/1wYMT8S0EJzp6SjtDd1n7MoDvXds2BaeN?usp=sharing)
- Google Drive: [!-- LINK DRIVE --](https://drive.google.com/drive/folders/1r4HA1q3BIvlb8DEDIIAGQuEZOCt2SLXe?usp=sharing)

## 9. Kết nối với backend

Phần AI nhận PDF hoặc ảnh trang CV, trả về danh sách (trang, box, class, độ tin cậy, chữ trong box). Backend dùng chữ theo mục để so với mô tả công việc.
