"""Chạy các cách trên 4 bộ ảnh (clean, scan, noise, photo).

Ảnh không có lớp chữ, nên PyMuPDF đọc thẳng ra rỗng. Vì vậy phải OCR (Tesseract):
  ocr_rule : OCR cả trang + luật tiêu đề (thay cho cách PyMuPDF)
  yolo_*   : YOLO tìm vùng trên chính ảnh đó + các từ OCR có tâm trong vùng
Trước OCR, mọi ảnh đều được làm mờ nhẹ để khử nhiễu; nếu không Tesseract
gần như không đọc được bộ noise. Mức mờ chọn trên trang giả, không chọn trên tập test.
Hai cách dùng CHUNG một kết quả OCR, nên chênh lệch chỉ đến từ cách tách mục.
"""
import argparse
import csv
import io
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import cv2

from baseline_pymupdf import split_sections
from baseline_yolo import predict_boxes, words_to_sections
from common import (CLASSES, DIRTY_DIR, DIRTY_OUT, VARIANTS, YOLO_CONFS, check_root,
                    list_cvs, load_json, save_json)


def find_tesseract():
    cand = [shutil.which("tesseract"), r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Programs\Tesseract-OCR\tesseract.exe")]
    for c in cand:
        if c and Path(c).exists():
            return c
    raise SystemExit("Chưa cài Tesseract (xem hướng dẫn).")


def ocr(exe, img_path, lang):
    """Trả về [x0, y0, x1, y1, từ, khối, đoạn, dòng] theo thứ tự đọc của Tesseract (pixel)."""
    g = cv2.GaussianBlur(cv2.imread(str(img_path), cv2.IMREAD_GRAYSCALE), (0, 0), 1.0)
    png = cv2.imencode(".png", g)[1].tobytes()
    r = subprocess.run([exe, "stdin", "stdout", "-l", lang, "--dpi", "200", "tsv"],
                       input=png, capture_output=True)
    if r.returncode:
        raise SystemExit("Tesseract lỗi: " + r.stderr.decode("utf-8", "replace")[:300])
    rows = csv.DictReader(io.StringIO(r.stdout.decode("utf-8")), delimiter="\t", quoting=csv.QUOTE_NONE)
    out = []
    for d in rows:
        if d["level"] == "5" and (d["text"] or "").strip():
            x, y, w, h = (int(d[k]) for k in ("left", "top", "width", "height"))
            out.append([x, y, x + w, y + h, d["text"].strip(),
                        int(d["block_num"]), int(d["par_num"]), int(d["line_num"])])
    return out


def to_lines(words):
    lines, last = [], None
    for w in words:
        if tuple(w[5:8]) != last:
            lines.append([])
            last = tuple(w[5:8])
        lines[-1].append(w[4])
    return "\n".join(" ".join(x) for x in lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", default="models/best.pt")
    ap.add_argument("--imgsz", type=int, default=1024)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--lang", default="eng")
    args = ap.parse_args()
    check_root()
    exe = find_tesseract()
    from ultralytics import YOLO
    model = YOLO(args.weights)

    for v in VARIANTS:
        pages = {}
        for f in (DIRTY_DIR / v).glob("*.jpg"):
            m = re.fullmatch(r"(real_\d{3})_p(\d+)", f.stem)
            pages.setdefault(m.group(1), []).append((int(m.group(2)), f))
        n_box = n_word = 0
        t_ocr = []
        for cv_id in list_cvs():
            texts = []
            parts = {k: {c: [] for c in CLASSES} for k in YOLO_CONFS}
            for _, f in sorted(pages.get(cv_id, [])):
                cache = DIRTY_OUT / v / "ocr" / f"{f.stem}.json"
                if cache.exists():
                    d = load_json(cache)
                else:
                    t = time.perf_counter()
                    words = ocr(exe, f, args.lang)
                    d = {"ms": round((time.perf_counter() - t) * 1000, 1), "words": words}
                    save_json(cache, d)
                t_ocr.append(d["ms"])
                n_word += len(d["words"])
                texts.append(to_lines(d["words"]))
                img = cv2.imread(str(f))
                H, W = img.shape[:2]
                boxes = predict_boxes(model, img, args.imgsz, min(YOLO_CONFS.values()), args.device)
                for k, conf in YOLO_CONFS.items():
                    bs = [b for b in boxes if b[1] >= conf]
                    n_box += len(bs) if conf == max(YOLO_CONFS.values()) else 0
                    for c, ws in words_to_sections(d["words"], bs, W, H).items():
                        parts[k][c] += ws
            save_json(DIRTY_OUT / v / "ocr_rule" / f"{cv_id}.json", split_sections("\n".join(texts)))
            for k in YOLO_CONFS:
                save_json(DIRTY_OUT / v / k / f"{cv_id}.json", {c: " ".join(w) for c, w in parts[k].items()})
        t_ocr.sort()
        print(f"{v:6s}: {len(t_ocr)} trang, {n_word} từ OCR, {n_box} box YOLO (conf cao), "
              f"OCR trung vị {t_ocr[len(t_ocr) // 2]:.0f} ms/trang", flush=True)
    print("Xong. Chạy tiếp: python src/week4/score_dirty.py")


if __name__ == "__main__":
    main()
