"""Chuyển PDF CV thật -> ảnh PNG từng trang để gán nhãn trong Label Studio."""
import argparse
import csv
from pathlib import Path

import pymupdf

ap = argparse.ArgumentParser()
ap.add_argument("--pdf", default="data/real_cv_private/pdf")
ap.add_argument("--out", default="data/real_cv_private/images")
ap.add_argument("--dpi", type=int, default=150)
args = ap.parse_args()

pdf_dir, out_dir = Path(args.pdf), Path(args.out)
out_dir.mkdir(parents=True, exist_ok=True)
pdfs = sorted(pdf_dir.glob("real_*.pdf"))
if not pdfs:
    raise SystemExit(f"Khong thay file real_*.pdf trong {pdf_dir}")

rows, trang_trong = [], []
for f in pdfs:
    doc = pymupdf.open(f)
    for i, page in enumerate(doc, start=1):
        name = f"{f.stem}_p{i}.png"
        pix = page.get_pixmap(dpi=args.dpi)
        pix.save(out_dir / name)
        rows.append([f.stem, i, name, pix.width, pix.height])
        if len(page.get_text().strip()) < 20:
            trang_trong.append(name)
    print(f"{f.name}: {doc.page_count} trang")

with open(out_dir / "pages.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["id", "trang", "anh", "rong_px", "cao_px"])
    w.writerows(rows)

print(f"\nTong: {len(pdfs)} CV, {len(rows)} trang -> {out_dir}")
if trang_trong:
    print("Trang gan nhu khong co chu (kiem tra bang mat):", ", ".join(trang_trong))
