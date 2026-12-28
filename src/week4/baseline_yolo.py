"""YOLO tìm vùng từng mục, rồi lấy chữ PyMuPDF nằm trong vùng.

- Trang PDF -> ảnh 150 dpi (giống lúc tạo tập test) -> YOLO -> box + class.
- Mỗi từ có tâm nằm trong box thì thuộc class của box đó. Từ nằm trong nhiều box
  chỉ tính một lần, cho box có độ tự tin cao nhất.
- Ngưỡng conf chọn trên VAL (synthetic), không chọn trên test.
"""
import argparse
import tempfile
from pathlib import Path

import numpy as np
import pymupdf

from common import (CLASSES, OUT_DIR, PDF_DIR, YOLO_DIR, check_root, kept_pages, list_cvs,
                    save_json, skipped_pages)

DPI = 150


def render_bgr(page, dpi=DPI):
    pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
    rgb = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3)
    return np.ascontiguousarray(rgb[:, :, ::-1])  # ultralytics nhận mảng BGR


def predict_boxes(model, img, imgsz, conf, device):
    """Trả về [(class, độ tự tin, x0, y0, x1, y1)] với toạ độ chuẩn hoá 0-1."""
    r = model.predict(img, imgsz=imgsz, conf=conf, device=device, verbose=False)[0]
    return [(int(c), float(s), *map(float, b)) for c, s, b in
            zip(r.boxes.cls.tolist(), r.boxes.conf.tolist(), r.boxes.xyxyn.tolist())]


def words_to_sections(words, boxes, W, H):
    """words: danh sách từ của PyMuPDF (đơn vị point). Trả về {class: [từ, ...]}."""
    out = {c: [] for c in CLASSES}
    boxes = sorted(boxes, key=lambda b: -b[1])
    for w in words:
        cx, cy = (w[0] + w[2]) / 2 / W, (w[1] + w[3]) / 2 / H
        for cls, _, x0, y0, x1, y1 in boxes:
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                out[CLASSES[cls]].append(w[4])
                break
    return out


def pick_conf(model, data_yaml, imgsz, device):
    """Ngưỡng conf cho F1 (theo box, IoU 0.5) trung bình các class cao nhất trên val."""
    import yaml
    d = yaml.safe_load(Path(data_yaml).read_text(encoding="utf-8"))
    d["path"] = str(Path(data_yaml).resolve().parent)
    with tempfile.TemporaryDirectory() as tmp:
        y = Path(tmp) / "data.yaml"
        y.write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")
        m = model.val(data=str(y), split="val", imgsz=imgsz, device=device, batch=4,
                      workers=0, plots=False, verbose=False, project=tmp, name="v")
    f1 = np.asarray(m.box.f1_curve).mean(0)
    i = int(f1.argmax())
    print(f"\nVal: F1 (box) cao nhất {f1[i]:.3f} tại conf = {float(m.box.px[i]):.3f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", default="models/best.pt")
    ap.add_argument("--data", default="data/dataset_v1/data.yaml", help="chỉ dùng cho --pick-conf")
    ap.add_argument("--imgsz", type=int, default=1024)
    ap.add_argument("--conf", type=float)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--tag", default="", help="lưu vào thư mục riêng yolo_<tag>, không ghi đè kết quả chính")
    ap.add_argument("--pick-conf", action="store_true")
    args = ap.parse_args()
    check_root()
    if not Path(args.weights).exists():
        raise SystemExit(f"Không thấy {args.weights}. Tải best.pt từ Drive về đúng chỗ này.")
    from ultralytics import YOLO
    model = YOLO(args.weights)
    if args.pick_conf:
        pick_conf(model, args.data, args.imgsz, args.device)
        return
    if args.conf is None:
        raise SystemExit("Thiếu --conf. Chạy --pick-conf trước để chọn ngưỡng trên val.")

    out_dir = OUT_DIR / f"yolo_{args.tag}" if args.tag else YOLO_DIR
    skip = skipped_pages()
    n_cv = n_page = n_box = n_none = 0
    for cv_id in list_cvs():
        doc = pymupdf.open(PDF_DIR / f"{cv_id}.pdf")
        parts = {c: [] for c in CLASSES}
        for i in kept_pages(doc, cv_id, skip):
            page = doc[i]
            boxes = predict_boxes(model, render_bgr(page), args.imgsz, args.conf, args.device)
            words = page.get_text("words", sort=True)
            for c, ws in words_to_sections(words, boxes, page.rect.width, page.rect.height).items():
                parts[c] += ws
            n_page += 1
            n_box += len(boxes)
            n_none += not boxes
        save_json(out_dir / f"{cv_id}.json", {c: " ".join(v) for c, v in parts.items()})
        n_cv += 1
    print(f"Xong: {n_cv} CV, {n_page} trang, {n_box} box dự đoán "
          f"({n_none} trang không có box nào), conf {args.conf} -> {out_dir}")


if __name__ == "__main__":
    main()
