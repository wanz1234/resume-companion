# YOLO26n v1 so với PyMuPDF và Gemini 

## Tóm tắt

- **Domain gap rất lớn.** YOLO26n đạt mAP50 0.993 trên val synthetic nhưng 0.116 trên 48 trang CV thật.
- **Trên PDF sạch, YOLO v1 thua cả hai cách kia** (token F1 0.218, PyMuPDF 0.782, Gemini 0.896, cùng 10 CV).
- **Trên ảnh scan nghiêng và giả ảnh chụp, PyMuPDF về 0, nhưng Gemini gần như không giảm** (0.912 và 0.906). YOLO v1 giảm còn khoảng 0.10.
- **Biết đúng vùng của từng mục thì có ích.** Thay box YOLO bằng box gán tay, vẫn dùng OCR đó, F1 cao hơn OCR + luật tiêu đề 0.33–0.41 ở cả bốn bộ ảnh (29 CV).
- **Nhưng mức trần đó vẫn dưới Gemini trên ảnh** (0.786 và 0.739). Phần thiếu chủ yếu là lỗi OCR. Vì vậy lợi thế thực tế của hướng YOLO là chạy offline, nhẹ và nhanh ở khâu tìm vùng, chưa phải độ chính xác.

## 1. YOLO26n trên val và test

Colab T4, imgsz 1024. Val: 150 trang synthetic. Test: 48 trang CV thật gán tay.

| Class | Box val | mAP50 val | mAP50-95 val | Box test | mAP50 test | mAP50-95 test | Chênh mAP50 |
|---|---|---|---|---|---|---|---|
| **Tất cả** | 971 | 0.993 | 0.983 | 224 | 0.116 | 0.068 | 0.877 |
| contact_info | 150 | 1.000 | 0.997 | 42 | 0.465 | 0.302 | 0.535 |
| summary | 97 | 0.980 | 0.948 | 13 | 0.104 | 0.054 | 0.876 |
| education | 149 | 1.000 | 0.999 | 30 | 0.089 | 0.065 | 0.911 |
| experience | 150 | 1.000 | 0.998 | 42 | 0.068 | 0.041 | 0.932 |
| skills | 150 | 1.000 | 0.986 | 30 | 0.095 | 0.060 | 0.905 |
| projects | 89 | 1.000 | 1.000 | 9 | 0.007 | 0.006 | 0.993 |
| certs_awards | 70 | 0.999 | 0.999 | 22 | 0.059 | 0.028 | 0.940 |
| publications | 39 | 0.979 | 0.973 | 4 | 0.100 | 0.028 | 0.879 |
| other | 77 | 0.981 | 0.946 | 32 | 0.055 | 0.032 | 0.926 |

Gap có ở mọi class. `projects` (9 box) và `publications` (4 box) có quá ít mẫu trên test để kết luận riêng.

## 2. Quy ba cách về cùng thước đo

Gemini và PyMuPDF không trả bounding box, nên không tính mAP được. Cái ứng dụng cần cuối cùng là chữ của từng mục, vì vậy cả ba cách được đưa về mức chữ:

1. **Đáp án:** các từ trong lớp chữ PDF có tâm nằm trong box gán tay, ghép theo class.
2. **YOLO:** các từ có tâm nằm trong box dự đoán, ghép theo class. Từ nằm trong nhiều box chỉ tính một lần, cho box có độ tự tin cao nhất.
3. **Gemini:** trả JSON gồm chữ nguyên văn của 9 mục. **PyMuPDF:** đọc chữ cả trang rồi tách mục theo tiêu đề.
4. **Điểm:** token F1 (chữ thường, bỏ dấu câu) cho từng cặp (CV, mục có trong đáp án), rồi lấy trung bình.

"Tìm thấy mục" là tỉ lệ mục có trong đáp án mà cách đó trả về chữ. "Đoán thừa" là tỉ lệ mục không có trong đáp án mà cách đó vẫn trả về chữ. Ngưỡng conf của YOLO (0.701) được chọn trên val, không chọn trên test.

**Trên PDF gốc, cùng 10 CV** (5 CV một cột, 5 CV hai cột):

| Cách | F1 | CV 1 cột | CV 2 cột | Tìm thấy mục | Đoán thừa |
|---|---|---|---|---|---|
| PyMuPDF + luật tiêu đề | 0.782 | 0.672 | 0.868 | 0.930 | 0.061 |
| YOLO26n + chữ theo vùng | 0.218 | 0.137 | 0.281 | 0.474 | 0.545 |
| Gemini (trung bình 2 lần) | **0.896** | 0.833 | 0.944 | 1.000 | 0.152 |

Hai lần chạy Gemini gần như trùng nhau (độ lệch chuẩn dưới 0.001): 5 trong 10 CV có câu trả lời giống hệt từng chữ, 5 CV còn lại chỉ khác ít.

Trên đủ 29 CV: PyMuPDF 0.792, YOLO 0.236. Hạ conf xuống 0.25 (mặc định của Ultralytics) thì YOLO lên 0.287 nhưng đoán thừa tăng từ 0.520 lên 0.653, nên vấn đề không nằm ở ngưỡng.

## 3. Thời gian và kích thước

| Cách | Trung vị mỗi trang | Kích thước | Chạy ở đâu |
|---|---|---|---|
| PyMuPDF + luật tiêu đề | 6–10 ms | không có model | CPU laptop |
| YOLO26n, PDF có lớp chữ | 101–190 ms | 5.5 MB, 2.54 triệu tham số | CPU laptop |
| YOLO26n + OCR, ảnh | khoảng 2.000–2.500 ms, trong đó OCR khoảng 1.900–2.300 ms | như trên, thêm Tesseract | CPU laptop |
| Gemini 3.8 Flash | khoảng 200.000 ms | không công bố | máy chủ Google |

- CPU: Intel Core Ultra 5 225U. Hai số ở mỗi khoảng của PyMuPDF và YOLO là trung vị của hai buổi đo; thời gian thay đổi theo trạng thái máy. Trên Colab T4, riêng YOLO mất khoảng 11 ms/ảnh.
- Thời gian YOLO + OCR là tổng ước tính từ hai khâu đo riêng.
- **Số của Gemini không phải tốc độ bình thường của model.** Nó đo ngày 27–28/12 trên gói miễn phí, lúc máy chủ thường xuyên báo quá tải (lỗi 503). Mỗi lần gọi mất từ 53 đến 508 giây cho một CV 1–3 trang. Hôm 14/12 có lần gọi chưa tới 30 giây.

## 4. Ảnh scan và ảnh chụp

Tập test hiện tại toàn PDF có lớp chữ, chưa có CV dạng ảnh để tách ra. Vì vậy 29 CV (47 trang) được chuyển thành ảnh 200 dpi và làm xấu bằng code:

- **Scan nghiêng:** xoay 2–5 độ, ảnh xám, nhiễu nhẹ.
- **Mờ + nhiễu:** mờ, nhiễu mạnh, bạc màu, nén JPEG mạnh.
- **Giả ảnh chụp:** méo phối cảnh, sáng không đều, mờ.

Ảnh không có lớp chữ nên PyMuPDF đọc ra rỗng. Luật tiêu đề và YOLO dùng chung một kết quả OCR (Tesseract). Gemini đọc thẳng ảnh.

**Token F1, cùng 10 CV:**

| Cách | PDF gốc | Ảnh sạch | Scan nghiêng | Mờ + nhiễu | Giả ảnh chụp |
|---|---|---|---|---|---|
| PyMuPDF đọc thẳng | 0.782 | 0 | 0 | 0 | 0 |
| OCR + luật tiêu đề | – | 0.657 | 0.363 | 0.466 | 0.394 |
| YOLO26n + OCR | 0.218 | 0.239 | 0.108 | 0.000 | 0.102 |
| Gemini | 0.896 | chưa chạy | **0.912** | chưa chạy | **0.906** |
| *Box gán tay + OCR (mức trần)* | – | 0.962 | 0.786 | 0.807 | 0.739 |

**Token F1, đủ 29 CV:**

| Cách | PDF gốc | Ảnh sạch | Scan nghiêng | Mờ + nhiễu | Giả ảnh chụp |
|---|---|---|---|---|---|
| PyMuPDF đọc thẳng | 0.792 | 0 | 0 | 0 | 0 |
| OCR + luật tiêu đề | – | 0.603 | 0.311 | 0.393 | 0.420 |
| YOLO26n + OCR | 0.236 | 0.250 | 0.132 | 0.000 | 0.094 |
| *Box gán tay + OCR (mức trần)* | – | 0.962 | 0.692 | 0.799 | 0.746 |

Cột PDF gốc của YOLO lấy chữ từ lớp chữ PDF, không qua OCR. Dòng "Box gán tay" không phải kết quả của mô hình nào; nó cho biết hướng "tìm vùng rồi đọc chữ" đạt được bao nhiêu nếu vùng luôn đúng, với OCR hiện tại.

## 5. YOLO để làm gì?

- **PDF có lớp chữ:** PyMuPDF là đủ. YOLO v1 không có lợi thế.
- **Ảnh, được phép gửi lên API:** Gemini tốt nhất trong thí nghiệm này. Kể cả YOLO hoàn hảo, đi kèm OCR hiện tại, cũng chưa bằng.
- **Ảnh, phải chạy offline vì dữ liệu cá nhân:** đây là chỗ còn trống. Cách offline tốt nhất hiện có là OCR + luật tiêu đề, chỉ đạt 0.31–0.42 trên ba bộ ảnh xấu, trong khi mức trần của hướng tìm vùng là 0.69–0.80 (29 CV). YOLO v1 chưa lấp được khoảng này.

## 6. Hạn chế

- Ảnh xấu là mô phỏng, chưa có ảnh chụp thật.
- Gemini chỉ chạy trên 10 CV: 2 lần trên PDF, 1 lần trên scan và giả ảnh chụp. Chưa chạy trên ảnh sạch và bộ mờ + nhiễu.
- OCR chưa có bước nắn thẳng ảnh, nên số ở cột scan của các cách dùng OCR có thể còn tăng được.
- Đáp án lấy từ lớp chữ PDF nên có lợi cho PyMuPDF trên PDF gốc. Token F1 không xét thứ tự từ.
- Phần lớn tập test là CV mẫu. Một CV của người thật không được gửi lên Gemini, nên các bảng mức chữ dùng 29 CV thay vì 30.

## 7. Đề xuất cho v2

1. Thêm xoay, phối cảnh, nhiễu, mờ, sáng không đều vào tập train.
2. Thêm nhiều template synthetic hơn (hiện chỉ có 3), và thử đưa một phần CV thật vào train, chia theo CV.
3. Thêm bước nắn thẳng ảnh và thử OCR tốt hơn, vì OCR đang giới hạn mức trần.
4. Chụp thật 5–10 CV bằng điện thoại để kiểm lại kết luận trên ảnh mô phỏng.

Mốc cần vượt là OCR + luật tiêu đề trên cùng các bộ ảnh này.
