"""Chép CV thật (PDF) vào data/real_cv_private/pdf/, đổi tên real_001.pdf..., ghi metadata."""
import argparse
import csv
import random
import re
import shutil
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent.parent
OUT_DIR = ROOT / "data" / "real_cv_private" / "pdf"
MAP_CSV = ROOT / "data" / "real_cv_private" / "import_map.csv"
META_CSV = ROOT / "docs" / "real_cv_metadata.csv"
META_COLS = ["id", "nguon", "link_bo_du_lieu", "giay_phep", "nguoi_that", "ngon_ngu",
             "so_trang", "so_cot", "loai_pdf", "ghi_chu"]


def pick_files(src, n, seed):
    rng = random.Random(seed)
    subdirs = sorted(d for d in src.iterdir() if d.is_dir())
    if not subdirs:
        files = sorted(src.glob("*.pdf"))
        rng.shuffle(files)
        return [(f, "") for f in files]  # trả về hết; hàm gọi tự dừng khi đủ n
    rng.shuffle(subdirs)
    # Vòng 1: mỗi thư mục con 1 file; nếu chưa đủ n thì vòng 2, 3...
    pools = {d: sorted(d.rglob("*.pdf")) for d in subdirs}
    for files in pools.values():
        rng.shuffle(files)
    out = []
    while any(pools.values()):
        for d in subdirs:
            if pools[d]:
                out.append((pools[d].pop(), d.name))
    return out


def pdf_info(path):
    """Số trang và PDF có lớp chữ hay chỉ là ảnh scan."""
    doc = pymupdf.open(path)
    pages = len(doc)
    n_words = sum(len(p.get_text("words")) for p in doc)
    doc.close()
    return pages, ("co chu" if n_words >= 20 else "scan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="thư mục chứa PDF (có thể có thư mục con)")
    ap.add_argument("--n", type=int, default=8, help="số CV cần lấy")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--nguon", required=True, help='vd "kaggle snehaanbhawal"')
    ap.add_argument("--link", default="", help="link bộ dữ liệu (không phải link từng người)")
    ap.add_argument("--giay-phep", required=True)
    ap.add_argument("--nguoi-that", default="khong ro", help="co / khong / khong ro")
    ap.add_argument("--ngon-ngu", default="")
    ap.add_argument("--ghi-thu-muc-con", action="store_true",
                    help="ghi tên thư mục con (vd ngành ACCOUNTANT) vào cột ghi_chu")
    args = ap.parse_args()

    src = Path(args.src)
    if not src.is_dir():
        raise SystemExit(f"Không thấy thư mục: {src}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    existing = [int(m.group(1)) for f in OUT_DIR.glob("real_*.pdf")
                if (m := re.fullmatch(r"real_(\d{3})\.pdf", f.name))]
    next_no = max(existing, default=0) + 1

    done = set()
    if MAP_CSV.exists():
        with MAP_CSV.open(encoding="utf-8", newline="") as f:
            done = {row["goc"] for row in csv.DictReader(f)}

    new_meta = not META_CSV.exists() or META_CSV.stat().st_size == 0
    if not new_meta and not META_CSV.read_bytes().endswith(b"\n"):
        with META_CSV.open("a", encoding="utf-8") as f:  # dòng cuối chưa xuống dòng (gõ tay trong VS Code)
            f.write("\n")
    new_map = not MAP_CSV.exists()
    added = 0
    with META_CSV.open("a", encoding="utf-8", newline="") as fm, \
         MAP_CSV.open("a", encoding="utf-8", newline="") as fp:
        wm, wp = csv.writer(fm), csv.writer(fp)
        if new_meta:
            wm.writerow(META_COLS)
        if new_map:
            wp.writerow(["id", "goc"])
        for path, sub in pick_files(src, args.n, args.seed):
            if added >= args.n:
                break
            if str(path.resolve()) in done:
                continue
            try:
                pages, kind = pdf_info(path)
            except Exception as e:  # PDF hỏng: bỏ qua
                print(f"BỎ QUA (không mở được): {path.name}: {e}")
                continue
            cid = f"real_{next_no:03d}"
            shutil.copy2(path, OUT_DIR / f"{cid}.pdf")
            wm.writerow([cid, args.nguon, args.link, args.giay_phep, args.nguoi_that, args.ngon_ngu,
                         pages, "", kind, sub if args.ghi_thu_muc_con else ""])
            wp.writerow([cid, str(path.resolve())])
            print(f"{cid}.pdf  <- {sub + '/' if sub else ''}{path.name}  ({pages} trang, {kind})")
            next_no += 1
            added += 1

    print(f"Đã chép {added} CV vào {OUT_DIR}")
    print(f"Đã ghi metadata vào {META_CSV} (còn điền tay: so_cot, ngon_ngu nếu trống, ghi_chu)")


if __name__ == "__main__":
    main()
