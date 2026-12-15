# Tuần 4: so sánh cách lấy chữ theo mục khi chưa có YOLO

## Mục tiêu
Theo báo cáo: chạy cách so sánh ban đầu với Gemini đọc thẳng CV và PyMuPDF đọc chữ cả trang rồi tách mục theo tiêu đề.

## Cách làm
- Dữ liệu: 29 CV của tập test (bỏ real_009 vì là CV người thật). Chấm theo CV (ghép các trang đã tách).
- Đáp án: với mỗi box gán tay, lấy các từ PyMuPDF có tâm nằm trong box, ghép theo class (`src/week4/gt_text.py`). Không có box nào rỗng chữ.
- PyMuPDF: `page.get_text("text")` cả trang theo thứ tự mặc định; dòng ngắn (≤ 5 từ) khớp từ khoá tiêu đề (lấy từ hướng dẫn gán nhãn) thì mở mục mới; phần trước tiêu đề đầu tiên là `contact_info` (`src/week4/baseline_pymupdf.py`).
- Gemini: gửi PDF (đã cắt trang bị loại) + prompt, bắt trả JSON đúng 9 khoá, chữ nguyên văn (`src/week4/baseline_gemini.py`). Model gemini-3.8-flash. 10 CV chọn cân bằng (5 CV 1 cột, 5 CV 2 cột, seed 0), 1 lần chạy (lần 2–3 bị dừng do hết hạn mức ngày, xem Hạn chế).
-Chỉ số (`src/week4/score.py`): token F1 (chữ thường, bỏ dấu câu, đếm từ bằng Counter) cho mỗi cặp (CV, class có trong đáp án), lấy trung bình; tìm thấy mục = class có trong đáp án mà dự đoán khác rỗng; đoán thừa = class không có trong đáp án mà dự đoán khác rỗng.

## Kết quả

### F1 tổng và theo số cột

| Cách | Tập CV | Nhóm | Số CV | F1 | Tìm thấy mục | Đoán thừa |
|---|---|---|---|---|---|---|
| PyMuPDF + luật tiêu đề | 29 CV | Tất cả | 29 | 0.792 | 0.920 | 0.041 |
| PyMuPDF + luật tiêu đề | 29 CV | CV 1 cột | 16 | 0.767 | 0.908 | – |
| PyMuPDF + luật tiêu đề | 29 CV | CV 2 cột | 13 | 0.821 | 0.934 | – |
| PyMuPDF + luật tiêu đề | 10 CV của Gemini | Tất cả | 10 | 0.782 | 0.930 | 0.061 |
| PyMuPDF + luật tiêu đề | 10 CV của Gemini | CV 1 cột | 5 | 0.672 | 0.880 | – |
| PyMuPDF + luật tiêu đề | 10 CV của Gemini | CV 2 cột | 5 | 0.868 | 0.969 | – |
| Gemini (1 lần) | 10 CV | Tất cả | 10 | 0.895 | 1.000 | 0.152 |
| Gemini (1 lần) | 10 CV | CV 1 cột | 5 | 0.833 | 1.000 | – |
| Gemini (1 lần) | 10 CV | CV 2 cột | 5 | 0.944 | 1.000 | – |

### F1 theo class

| Class | Số cặp (29 CV) | PyMuPDF (29 CV) | PyMuPDF (10 CV) | Gemini (10 CV) |
|---|---|---|---|---|
| contact_info | 29 | 0.874 | 0.921 | 0.915 |
| summary | 12 | 0.633 | 0.846 | 0.899 |
| education | 27 | 0.884 | 0.841 | 0.837 |
| experience | 28 | 0.891 | 0.812 | 0.853 |
| skills | 24 | 0.698 | 0.549 | 0.935 |
| projects | 8 | 0.905 | 0.892 | 0.904 |
| certs_awards | 15 | 0.634 | 0.691 | 1.000 |
| publications | 3 | 0.935 | 0.804 | 0.977 |
| other | 17 | 0.651 | 0.717 | 0.864 |

### Phân tích lỗi PyMuPDF
8 CV có F1 thấp nhất (0.39–0.69): 6 CV 1 cột, 2 CV 2 cột. Ở 3 CV kém nhất, các mục `summary`, `certs_awards`, `other`, `skills` có tìm thấy = 0: luật tiêu đềkhông nhận ra tiêu đề (cách viết tiêu đề không có trong bảng từ khoá, hoặc tiêu đề không đứng thành một dòng riêng), nên chữ của mục đó bị dồn vào mục đứng trước. Ví dụ `summary` bị dồn vào `contact_info` làm F1 contact_info chỉ còn 0.11 và 0.23.

## Nhận xét
1. Kết quả khác dự đoán: PyMuPDF không tụt ở CV 2 cột (0.821 so với 0.767 ở 1 cột). Lý do có thể: (a) nhiều PDF 2 cột ghi chữ theo từng cột nên `get_text` không bị trộn; hiện tượng trộn cột ở N1 chỉ xảy ra ở một số CV; (b) token F1 không xét thứ tự từ, nên trộn dòng trong cùng một mục không bị trừ điểm. Muốn đo đúng tác hại của trộn cột cần chỉ số có xét thứ tự (ví dụ edit distance) hoặc đếm số dòng bị gán sai mục.
2. Điểm yếu thật của cách (B) là tách mục bằng luật tiêu đề: bảng từ khoá không bao hết cách viết tiêu đề thật; một tiêu đề bị bỏ sót làm hỏng 2 mục cùng lúc.
3. Gemini tốt hơn trên cùng 10 CV (0.895 so với 0.782), tìm thấy mọi mục, đặc biệt tốt ở `skills`, `certs_awards`, `other`, đúng các mục luật tiêu đề hay bỏ sót. Nhưng Gemini đoán thừa nhiều hơn (15% các class không có trong đáp án vẫn được điền chữ).
4. Gemini có cái giá riêng: phải gửi CV ra máy chủ bên ngoài (gói miễn phí có thể dùng dữ liệu để cải thiện sản phẩm -> không dùng được cho CV người thật như real_009), phụ thuộc hạn mức (gặp lỗi 503/429, bị 429 liên tục sau khoảng 15 lần gọi trong ngày), không tất định, và không trả về vị trí của mục trên trang.
5. Động lực cho YOLO + đọc chữ theo vùng: chạy cục bộ, có vị trí box, không phụ thuộc tiêu đề. Nhưng YOLO v1 hiện có mAP50 test 0.116 (domain gap), nên bước tiếp theo là giảm gap rồi chấm cùng chỉ số này để so trực tiếp với 0.792 / 0.895.

## Hạn chế
- Gemini chỉ chạy 1 lần trên 10 CV -> chưa có độ lệch chuẩn giữa các lần, so sánh trên 10 CV còn nhiễu.
- Đáp án thiên về PyMuPDF: đáp án lấy từ lớp chữ PyMuPDF, nên cách (B) dùng đúng cùng một cách tách từ; Gemini đọc bằng hình, viết lại khác một chút (dấu, gạch nối, ký tự đặc biệt) cũng bị tính sai. Khoảng cách thật giữa Gemini và PyMuPDF có thể còn lớn hơn.
- Token F1 bỏ qua thứ tự từ (xem Nhận xét 1).
- Tập test nhỏ, phần lớn là CV mẫu; `publications` chỉ có 3 cặp.
