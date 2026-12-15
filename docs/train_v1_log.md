# Train YOLO26n v1

Dữ liệu: tag dataset-v1 (train 850 / val 150 synthetic, test 48 trang CV thật).
Model: yolo26n.pt (pretrained COCO), Ultralytics 8.4.235, Colab T4.
Tham số: epochs 60 (patience 15), imgsz 1024, batch 16, fliplr 0, mosaic 0, degrees 0, scale 0.2, translate 0.05, seed 0.
Lý do: không lật ngang (đảo bố cục trái/phải), không mosaic (giữ cả trang), ảnh 1024 (chữ nhỏ).

## Kết quả
| Tập  | mAP50 | mAP50-95 | P     | R     |
|------|-------|----------|-------|-------|
| val  | 0.993 | 0.983    | 0.975 | 0.980 |
| test | 0.116 | 0.068    | 0.154 | 0.327 |

mAP50 trên test theo class: contact_info 0.465, summary 0.104 (R 0.846, P 0.051), education 0.089,
experience 0.068, skills 0.095, projects 0.007 (9 box), certs_awards 0.059, publications 0.100 (4 box), other 0.055.

## Nhận xét
- Domain gap rất lớn: mô hình học thuộc 3 template synthetic, không tổng quát sang CV thật.
- Đoán thừa summary (đoạn nào cũng cho là summary); thiếu contact_info ở nhiều trang.
- contact_info tốt nhất vì vị trí ổn