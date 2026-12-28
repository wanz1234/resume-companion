"""B3: thời gian xử lý một trang (ms) và kích thước model của 3 cách.

- PyMuPDF: đọc chữ + luật tiêu đề. YOLO: tạo ảnh + suy luận + lấy chữ theo vùng.
  Mỗi trang đo --repeat lần, lấy trung vị; trang đầu chạy nháp trước để khởi động model.
- Gemini: số giây của lần gọi thành công ("seconds_last_try", gồm mạng), chia cho số trang.
  File lưu bởi bản script cũ không có số này (lẫn thời gian chờ thử lại) nên bị bỏ hết.
  Không lọc theo độ dài: loại các lần gọi lâu sẽ làm Gemini trông nhanh hơn thật.

Chạy: python src/week4/timing.py --weights models/best.pt --conf <ngưỡng>
Ra:   docs/week4_timing.md
"""
import argparse
import os
import platform
import re
import statistics as st
import time
from pathlib import Path

import pymupdf

from baseline_pymupdf import split_sections
from baseline_yolo import predict_boxes, render_bgr, words_to_sections
from common import (GEMINI_DIR, PDF_DIR, check_root, kept_pages, list_cvs, load_json,
                    skipped_pages)


def ms(fn):
    t = time.perf_counter()
    r = fn()
    return (time.perf_counter() - t) * 1000, r


def row(name, vals, size):
    vals = sorted(vals)
    p90 = vals[min(len(vals) - 1, int(0.9 * len(vals)))]
    return f"| {name} | {len(vals)} | {st.median(vals):.1f} | {st.mean(vals):.1f} | {p90:.1f} | {size} |"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", default="models/best.pt")
    ap.add_argument("--conf", type=float, required=True)
    ap.add_argument("--imgsz", type=int, default=1024)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--repeat", type=int, default=3)
    args = ap.parse_args()
    check_root()
    from ultralytics import YOLO
    model = YOLO(args.weights)
    n_params = sum(p.numel() for p in model.model.parameters()) / 1e6
    size = f"{os.path.getsize(args.weights) / 1e6:.1f} MB, {n_params:.2f} triệu tham số"

    skip = skipped_pages()
    n_pages, pym, yolo = {}, [], []
    steps = {"tạo ảnh": [], "suy luận": [], "lấy chữ": []}
    warm = False
    for cv_id in list_cvs():
        path = PDF_DIR / f"{cv_id}.pdf"
        with pymupdf.open(path) as d:
            keep = kept_pages(d, cv_id, skip)
        n_pages[cv_id] = len(keep)
        for i in keep:
            a, b = [], []
            for _ in range(args.repeat):
                # mở lại file mỗi lần để không hưởng bộ nhớ đệm của PyMuPDF
                with pymupdf.open(path) as d:
                    a.append(ms(lambda: split_sections(d[i].get_text("text")))[0])
                pymupdf.TOOLS.store_shrink(100)
                with pymupdf.open(path) as d:
                    page = d[i]
                    if not warm:
                        predict_boxes(model, render_bgr(page), args.imgsz, args.conf, args.device)
                        warm = True
                        pymupdf.TOOLS.store_shrink(100)
                    t1, img = ms(lambda: render_bgr(page))
                    t2, boxes = ms(lambda: predict_boxes(model, img, args.imgsz, args.conf, args.device))
                    t3, _ = ms(lambda: words_to_sections(page.get_text("words", sort=True), boxes,
                                                         page.rect.width, page.rect.height))
                    b.append((t1 + t2 + t3, t1, t2, t3))
                pymupdf.TOOLS.store_shrink(100)
            pym.append(st.median(a))
            mid = sorted(b)[len(b) // 2]
            yolo.append(mid[0])
            for k, v in zip(steps, mid[1:]):
                steps[k].append(v)

    gem, dropped = [], 0
    for f in sorted(GEMINI_DIR.glob("*_run*.json")):
        m = re.fullmatch(r"(real_\d{3})_run\d+", f.stem)
        if not m or m.group(1) not in n_pages:
            continue
        d = load_json(f)
        s = d.get("seconds_last_try")
        if s is None:
            dropped += 1
            continue
        gem.append(s * 1000 / n_pages[m.group(1)])

    lines = ["# Thời gian và kích thước (tự sinh bởi `src/week4/timing.py`)", "",
             f"Máy: {platform.processor() or platform.machine()}, {os.cpu_count()} luồng, "
             f"YOLO chạy trên `{args.device}`, imgsz {args.imgsz}.", "",
             "| Cách | Số mẫu | Trung vị (ms/trang) | Trung bình | P90 | Kích thước model |",
             "|---|---|---|---|---|---|",
             row("PyMuPDF + luật tiêu đề", pym, "không có model"),
             row("YOLO26n + chữ theo vùng", yolo, size)]
    if gem:
        lines.append(row("Gemini (qua API, gồm mạng)", gem, "không công bố, chạy trên máy chủ"))
    lines += ["", "YOLO theo từng bước (trung vị): " +
              ", ".join(f"{k} {st.median(v):.1f} ms" for k, v in steps.items()) + ".",
              "", "Mẫu của PyMuPDF và YOLO là một trang; mẫu của Gemini là một lần gọi (cả CV), chia cho số trang."]
    if dropped:
        lines.append(f"Gemini: bỏ {dropped} lần gọi cũ vì thời gian lưu lẫn cả lúc chờ thử lại.")
    Path("docs/week4_timing.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines) + "\n\nĐã ghi docs/week4_timing.md")


if __name__ == "__main__":
    main()
