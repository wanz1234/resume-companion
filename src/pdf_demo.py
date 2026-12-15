"""Demo PyMuPDF + pdfplumber.
  1. In từng từ kèm tọa độ (PyMuPDF).
  2. Render trang ra PNG, có thể vẽ khung vùng cắt và khung từng từ (PyMuPDF).
  3. Cắt chữ trong một vùng chữ nhật (pdfplumber).
"""
import argparse
from pathlib import Path

import pdfplumber
import pymupdf 


def list_words(pdf_path, page_no, limit):
    """Bước 1: in từ + tọa độ. Trả về danh sách từ của cả trang."""
    with pymupdf.open(pdf_path) as doc:
        page = doc[page_no]
        words = page.get_text("words")
        print(f"Trang {page_no}: {page.rect.width:.0f} x {page.rect.height:.0f} pt, "
              f"{len(words)} từ")
        print(f"{'từ':<22}{'x0':>8}{'y0':>8}{'x1':>8}{'y1':>8}")
        for x0, y0, x1, y1, text, *_ in words[:limit]:
            print(f"{text:<22}{x0:>8.1f}{y0:>8.1f}{x1:>8.1f}{y1:>8.1f}")
        if len(words) > limit:
            print(f"... (còn {len(words) - limit} từ nữa)")
    return words


def render_png(pdf_path, page_no, dpi, out_path, region=None, draw_words=False):
    """Bước 2: render trang ra PNG. Khung vẽ chỉ nằm trong ảnh, không sửa file PDF."""
    with pymupdf.open(pdf_path) as doc:
        page = doc[page_no]
        if draw_words:
            for x0, y0, x1, y1, *_ in page.get_text("words"):
                page.draw_rect(pymupdf.Rect(x0, y0, x1, y1), color=(0, 0.4, 1), width=0.5)
        if region is not None:
            page.draw_rect(pymupdf.Rect(*region), color=(1, 0, 0), width=1.5)
        pix = page.get_pixmap(dpi=dpi)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        pix.save(out_path)
        print(f"Đã lưu {out_path}  ({pix.width} x {pix.height} px)")


def crop_text(pdf_path, page_no, region):
    """Bước 3: lấy chữ trong vùng (x0, top, x1, bottom) bằng pdfplumber."""
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[page_no]
        x0, top, x1, bottom = region
        x0, x1 = max(0, x0), min(page.width, x1)
        top, bottom = max(0, top), min(page.height, bottom)
        cropped = page.crop((x0, top, x1, bottom))
        return cropped.extract_text() or ""


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pdf", type=Path, help="đường dẫn file PDF")
    ap.add_argument("--page", type=int, default=0, help="số trang, tính từ 0")
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--limit", type=int, default=30, help="số từ in ra ở bước 1")
    ap.add_argument("--region", type=float, nargs=4, metavar=("X0", "Y0", "X1", "Y1"),
                    help="vùng cắt, đơn vị point; mặc định là 1/3 phía trên của trang")
    ap.add_argument("--draw-words", action="store_true", help="vẽ khung quanh từng từ")
    ap.add_argument("--out", type=Path, default=Path("data/raw/pdf_demo"),
                    help="thư mục lưu PNG (mặc định nằm trong .gitignore)")
    args = ap.parse_args()

    print("=== 1. Từ và tọa độ (PyMuPDF) ===")
    list_words(args.pdf, args.page, args.limit)

    with pymupdf.open(args.pdf) as doc:
        rect = doc[args.page].rect
    region = tuple(args.region) if args.region else (0, 0, rect.width, rect.height / 3)

    print("\n=== 2. Render PNG (PyMuPDF) ===")
    out_png = args.out / f"{args.pdf.stem}_p{args.page}.png"
    render_png(args.pdf, args.page, args.dpi, out_png, region, args.draw_words)

    print(f"\n=== 3. Chữ trong vùng {tuple(round(v) for v in region)} (pdfplumber) ===")
    print(crop_text(args.pdf, args.page, region))


if __name__ == "__main__":
    main()
