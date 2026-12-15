import argparse
import re
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument("--id", required=True, help="vd real_009")
ap.add_argument("--base", default="data/real_cv_private")
ap.add_argument("--dpi", type=int, default=150)
ap.add_argument("--contact-cls", type=int, default=0, help="id class contact_info")
args = ap.parse_args()

base = Path(args.base)
out_dir = base / "images_masked"
out_dir.mkdir(parents=True, exist_ok=True)
EMAIL = re.compile(r"\S+@\S+")
PHONE = re.compile(r"(\+?\d[\d .()\-]{6,}\d)")
LINK = re.compile(r"(https?://|www\.|linkedin|github|facebook|\.com|\.vn|\.org|\.net)", re.I)

doc = pymupdf.open(base / "pdf" / f"{args.id}.pdf")
scale = args.dpi / 72
tong = 0
for i, page in enumerate(doc, start=1):
    name = f"{args.id}_p{i}"
    img_path = base / "images" / f"{name}.png"
    lab_path = base / "labels" / f"{name}.txt"
    im = Image.open(img_path).convert("RGB")
    W, H = im.size
    contact = []
    if lab_path.exists():
        for line in lab_path.read_text(encoding="utf-8").split("\n"):
            p = line.split()
            if len(p) == 5 and int(p[0]) == args.contact_cls:
                cx, cy, w, h = map(float, p[1:])
                contact.append(((cx - w / 2) * W, (cy - h / 2) * H, (cx + w / 2) * W, (cy + h / 2) * H))

    words = page.get_text("words")  # (x0, y0, x1, y1, tu, ...) don vi point
    # Ghep cac tu tren cung 1 dong de bat duoc SDT bi tach boi dau cach ("090 123 4567")
    lines = {}
    for w in words:
        lines.setdefault((w[5], w[6]), []).append(w)
    che = set()
    for ws in lines.values():
        text = " ".join(w[4] for w in ws)
        for k, w in enumerate(ws):
            if EMAIL.search(w[4]) or LINK.search(w[4]):
                che.add(id(w))
        for m in PHONE.finditer(text):
            if sum(ch.isdigit() for ch in m.group(1)) >= 8:
                pos = 0
                for w in ws:
                    start = text.find(w[4], pos); end = start + len(w[4]); pos = end
                    if start < m.end() and end > m.start():
                        che.add(id(w))
    d = ImageDraw.Draw(im)
    n = 0
    for w in words:
        x0, y0, x1, y1 = (v * scale for v in w[:4])
        cxw, cyw = (x0 + x1) / 2, (y0 + y1) / 2
        trong_contact = any(a <= cxw <= c and b <= cyw <= e for a, b, c, e in contact)
        if trong_contact or id(w) in che:
            d.rectangle([x0 - 2, y0 - 1, x1 + 2, y1 + 2], fill=(150, 150, 150))
            n += 1
    im.save(out_dir / f"{name}.png")
    tong += n
    print(f"{name}: che {n} tu ({len(contact)} box contact_info) -> {out_dir / (name + '.png')}")
print(f"Tong che {tong} tu. MO ANH KIEM BANG MAT truoc khi dung.")
