"""Tạo bảng NGUỒN + GIẤY PHÉP của các CV mẫu để đưa lên repo public.
"""
import csv
import re
from pathlib import Path

SRC = Path("docs/real_cv_metadata.csv")
DST = Path("docs/cv_sources_public.csv")
KEEP_WORDS = ["ma", "id", "nguon", "source", "url", "link", "giay_phep", "license",
              "licence", "so_cot", "so_trang", "loai", "template", "ngon_ngu"]
DROP_IDS = {"real_009"}


def main():
    with open(SRC, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    cols = list(rows[0])
    keep = [c for c in cols if any(w in c.lower() for w in KEEP_WORDS)]
    drop = [c for c in cols if c not in keep]
    out = []
    for r in rows:
        if any(re.fullmatch(r"real_\d{3}", str(v).strip()) and str(v).strip() in DROP_IDS
               for v in r.values()):
            continue
        out.append({c: r[c] for c in keep})
    with open(DST, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keep)
        w.writeheader()
        w.writerows(out)
    print(f"Giữ cột: {keep}")
    print(f"Bỏ cột:  {drop}")
    print(f"{len(out)} dòng -> {DST}. Mở file ra đọc lại trước khi commit.")


if __name__ == "__main__":
    main()
