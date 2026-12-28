"""Mức trần của hướng tìm vùng rồi đọc chữ: thay box YOLO bằng box gán tay.

Box gán tay được đưa qua đúng phép xoay/phối cảnh đã dùng khi tạo ảnh, rồi lấy khung
chữ nhật thẳng bao ngoài. Chữ lấy từ kết quả OCR đã lưu.
Từ nằm trong nhiều box thì cho box nhỏ hơn.
"""
import re
import zlib

import cv2
import numpy as np
import pymupdf

from baseline_yolo import words_to_sections
from common import (CLASSES, DIRTY_DIR, DIRTY_OUT, LABEL_DIR, PDF_DIR, VARIANTS, check_root,
                    list_cvs, load_json, save_json)
from gt_text import read_boxes
from make_dirty import DPI, MAKERS


def main():
    check_root()
    for v in VARIANTS:
        n = 0
        for cv_id in list_cvs():
            doc = pymupdf.open(PDF_DIR / f"{cv_id}.pdf")
            parts = {c: [] for c in CLASSES}
            files = sorted((DIRTY_DIR / v).glob(f"{cv_id}_p*.jpg"), key=lambda f: int(f.stem.split("_p")[1]))
            for f in files:
                page = doc[int(re.search(r"_p(\d+)$", f.stem).group(1)) - 1]
                pix = page.get_pixmap(dpi=DPI, colorspace=pymupdf.csGRAY)
                w, h = pix.width, pix.height
                # tạo lại phép biến đổi từ cùng số ngẫu nhiên (nội dung ảnh không quan trọng)
                rng = np.random.default_rng(zlib.crc32(f"{v}/{f.stem}".encode()))
                out, _, par = MAKERS[v](np.zeros((h, w, 3), np.uint8), rng)
                M, (H, W) = par.get("H", np.eye(3)), out.shape[:2]
                assert cv2.imread(str(f)).shape[:2] == (H, W), f"Ảnh {f.name} khác kích thước, chạy lại make_dirty.py"
                boxes = []
                for cls, x0, y0, x1, y1 in read_boxes(LABEL_DIR / f"{f.stem}.txt"):
                    c = np.float32([[[x0 * w, y0 * h], [x1 * w, y0 * h], [x1 * w, y1 * h], [x0 * w, y1 * h]]])
                    q = cv2.perspectiveTransform(c, M)[0]
                    (a, b), (d, e) = q.min(0), q.max(0)
                    boxes.append((cls, 1 / max((d - a) * (e - b), 1), a / W, b / H, d / W, e / H))
                words = load_json(DIRTY_OUT / v / "ocr" / f"{f.stem}.json")["words"]
                for c, ws in words_to_sections(words, boxes, W, H).items():
                    parts[c] += ws
                n += 1
            save_json(DIRTY_OUT / v / "oracle" / f"{cv_id}.json", {c: " ".join(x) for c, x in parts.items()})
        print(f"{v}: {n} trang", flush=True)
    print("Xong. Chạy lại: python src/week4/score_dirty.py")


if __name__ == "__main__":
    main()
