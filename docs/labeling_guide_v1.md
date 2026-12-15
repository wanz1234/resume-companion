## 1. Mục tiêu

Vẽ hộp bao quanh từng mục của CV trên ảnh từng trang. Mỗi box thuộc đúng một class.
Nhãn của CV thật phải theo cùng quy tắc với nhãn tự động của bộ synthetic. Nếu không, khi đánh giá, mô hình bị tính sai dù dự đoán đúng.

## 2. Danh sách class

| id | Phím | Class | Gồm những gì | Tiêu đề thường gặp |
|---|---|---|---|---|
| 0 | 1 | contact_info | Họ tên, chức danh ngay dưới tên, SĐT, email, địa chỉ, link, ngày/nơi sinh, khối "thông tin cá nhân" | (thường không có tiêu đề); Contact; Personal info; Personal Profile |
| 1 | 2 | summary | Giới thiệu bản thân, mục tiêu nghề nghiệp/nghiên cứu | Summary, Objective, About me, Profile, CAREER OBJECTIVE |
| 2 | 3 | education | Học vấn, bằng cấp, quá trình học | Education, DEGREES, ACADEMIC DETAILS |
| 3 | 4 | experience | Kinh nghiệm làm việc, thực tập, giảng dạy | Experience, Work experience, Employment History, Industrial Training |
| 4 | 5 | skills | Kỹ năng chuyên môn, kỹ năng mềm, công cụ, ngôn ngữ lập trình | Skills, TECHNICAL SKILLS, PROGRAMMING, TOOLS, Soft Skills, Strengths & Skills |
| 5 | 6 | projects | Dự án | Projects, TECHNICAL PROJECTS, Portfolio |
| 6 | 7 | certs_awards | Chứng chỉ, giải thưởng, khóa học, học bổng | CERTIFICATIONS, Awards, HONORS, COURSES, Certificates & Prizes, MOST PROUD OF |
| 7 | 8 | publications | Bài báo, sách, báo cáo hội nghị, bài nói, peer review | PUBLICATIONS, Research Publications, TALKS, Academic Peer Reviews |
| 8 | 9 | other | Mọi mục còn lại | Languages, Interests, Hobbies, Extracurricular, Memberships, References, STRENGTHS (chỉ có tính cách), Life Philosophy |

## 3. Quy tắc vẽ box

1. Một mục = một box, gồm cả tiêu đề và nội dung. Box phủ từ dòng tiêu đề đến dòng cuối của mục.
2. Trang trí của tiêu đề được bao trong box: đường kẻ dưới tiêu đề, nền màu ngay sau tiêu đề, vạch màu bên trái tiêu đề, icon cạnh tiêu đề.
3. Nền của cả vùng KHÔNG bao: banner màu đầu trang, nền sidebar, khung viền trang. Box vẫn ôm sát chữ của mục, dù mục nằm trên nền màu.
4. CV 2 cột / có sidebar: mỗi mục là một box nằm trong cột của nó. Không vẽ box bao qua cả 2 cột.
5. Tiêu đề nằm ở cột trái hẹp, nội dung ở cột phải (kiểu moderncv, t3 banner): box bao cả tiêu đề lẫn nội dung, tức là kéo rộng sang trái để lấy tiêu đề. Cột ngày tháng bên trái cũng được bao.
6. Mục nằm cạnh hoặc chồng nhau: box ôm sát chữ của từng mục; chồng nhẹ được chấp nhận, không cố tách.
7. Mục bị ngắt sang cột/trang khác: mỗi phần là một box riêng, cùng class, trên trang chứa nó. Phần nối tiếp không có tiêu đề vẫn gán class của mục.
8. Mục con không tách: cả mục (Experience có nhiều công việc, Publications có Journal/Conference) là một box.
9. Họ tên thuộc `contact_info`. Chức danh ngay dưới tên (ví dụ "Network Engineer") cũng thuộc `contact_info`. Tên và khối liên hệ liền nhau -> 1 box; cách xa nhau rõ (tên ở banner, liên hệ ở sidebar; hoặc liên hệ ở chân trang) -> nhiều box cùng class.
10. Ảnh không gán nhãn và không nằm trong box: ảnh chân dung (kể cả hình người xám thay thế), logo trường/công ty đứng riêng, mã QR, biểu đồ trang trí. Box `contact_info` chỉ ôm chữ, không ôm ảnh. Icon nhỏ nằm trong dòng chữ của mục thì được bao theo.
11. Kỹ năng/ngôn ngữ vẽ bằng thanh, chấm tròn, thẻ (tag), biểu đồ bong bóng: bao cả phần hình cùng chữ, vì đó là nội dung của mục.
12. CV nhiều trang: mỗi trang là một ảnh. Gán tất cả các trang (50 trang của 30 CV). (đổi so với v1 "tối đa 2 trang đầu": ảnh đã import đủ 50 trang, chỉ thêm 6 trang)
13. Box ôm sát chữ, chừa vài pixel; không lấy thêm khoảng trắng thừa.
14. Không gán nhãn: số trang, chân trang chỉ có ngày/số trang, chữ ký, chữ ẩn, dải đầu trang lặp lại ở trang 2+ (chỉ nhắc lại tên/chức danh, ví dụ "Marco Ferri · Engineer · Curriculum Vitae"), dòng chú thích QR kiểu "Download my CV via the QR below".

## 4. Quy tắc cho trường hợp khó

| Trường hợp | Cách xử lý | Ví dụ |
|---|---|---|
| Tiêu đề ghép 2 ý | Gán theo ý chính (ý đứng trước). Có tiêu đề con tách rõ -> 2 box | "Học vấn và hoạt động" -> `education` |
| Tiêu đề lặp lại | Mỗi lần xuất hiện là một box riêng, cùng class | 2 mục "Interests" |
| Tiêu đề sai chính tả | Gán theo nghĩa | "CARRER OBJECTIVE" -> `summary` |
| Tiêu đề là chức danh, nội dung là tóm tắt | `summary` | "FULL STACK DEVELOPER" |
| Khối "nhãn : giá trị" ở header, hoặc mục "Personal Profile" (ngày sinh, địa chỉ, ngôn ngữ) | `contact_info` | real_029 |
| Mục "Languages" đứng riêng | `other` | |
| Mục "STRENGTHS" chỉ có tính cách | `other`. Nếu là kỹ năng nghề ("Strengths & Skills: DSP, C…") -> `skills` | |
| Mục "Extra Curricular Activities" | `other` | |
| Mục "About me" ở sidebar | `summary` | real_023 |
| Mục "Download my CV" + QR | Không gán | real_023 |
| Mục không chắc thuộc class nào | `other`, và ghi vào mục 5 | |

## 5. Trường hợp khó đã gặp khi gán

(Điền khi gán: id trang, mục nào, xử lý ra sao, lý do. Không chép nội dung CV.)
- real_002_p1: CV Kaggle chỉ có chức danh ở đầu (đã xoá tên) -> chức danh gán contact_info, box riêng. Áp dụng cho real_001–008.
- real_029_p1: dòng chú thích thang điểm và tag kỹ năng nằm dưới mục Skill -> bao vào box skills.
- real_018_p3: thư xin việc (cover letter), không phải CV -> LOẠI khỏi bộ dữ liệu, không gán.
- real_016_p1: lần gán lại gộp "Personal info" + "Links" thành 1 box; bản chính tách 2 box (đúng quy tắc) -> giữ bản chính.
- Bài học: lỗi gán nhãn hay gặp là tách/gộp mục, không phải lệch vị trí box.