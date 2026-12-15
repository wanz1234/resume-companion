"""Tạo đáp án chữ theo mục từ nhãn gán tay.

Với mỗi box YOLO (toạ độ 0-1) -> nhân với kích thước trang PDF (point),
lấy các từ PyMuPDF có TÂM nằm trong box, ghép lại thành chữ của class đó.
Nhiều box cùng class trên một CV -> ghép nối.
"""
import pymupdf

from common import (CLASSES, GT_DIR, LABEL_DIR, PDF_DIR, check_root, kept_pages,
                    list_cvs, save_json, skipped_pages)


def read_boxes(label_file):
    boxes = []
    for line in label_file.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) != 5:
            continue
        cls = int(parts[0])
        cx, cy, w, h = map(float, parts[1:])
        boxes.append((cls, cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2))
    return boxes


def main():
    check_root()
    skip = skipped_pages()
    n_cv = n_box = n_empty = 0
    no_text = []
    for cv_id in list_cvs():
        doc = pymupdf.open(PDF_DIR / f"{cv_id}.pdf")
        parts = {c: [] for c in CLASSES}
        for i in kept_pages(doc, cv_id, skip):
            label_file = LABEL_DIR / f"{cv_id}_p{i + 1}.txt"
            if not label_file.exists():
                print(f"[cảnh báo] thiếu nhãn {label_file.name}")
                continue
            page = doc[i]
            W, H = page.rect.width, page.rect.height
            words = page.get_text("words", sort=True)  # (x0,y0,x1,y1,từ,block,line,wno)
            for cls, x0, y0, x1, y1 in read_boxes(label_file):
                bx0, by0, bx1, by1 = x0 * W, y0 * H, x1 * W, y1 * H
                inside = [w[4] for w in words
                          if bx0 <= (w[0] + w[2]) / 2 <= bx1 and by0 <= (w[1] + w[3]) / 2 <= by1]
                n_box += 1
                if not inside:
                    n_empty += 1
                    print(f"[cảnh báo] {cv_id}_p{i + 1}: box {CLASSES[cls]} không có chữ (ảnh/chữ vẽ?)")
                parts[CLASSES[cls]].append(" ".join(inside))
        gt = {c: " ".join(t for t in parts[c] if t).strip() for c in CLASSES}
        if not any(gt.values()):
            no_text.append(cv_id)
            continue
        save_json(GT_DIR / f"{cv_id}.json", gt)
        n_cv += 1
    print(f"Xong: {n_cv} CV, {n_box} box ({n_empty} box không có chữ) -> {GT_DIR}")
    if no_text:
        print(f"CV không có lớp chữ (ảnh scan), bị bỏ: {no_text}")


if __name__ == "__main__":
    main()
