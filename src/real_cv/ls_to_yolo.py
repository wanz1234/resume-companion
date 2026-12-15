"""Chuyển nhãn Label Studio -> nhãn YOLO cho bộ CV thật."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("--json", required=True, help="file JSON xuat tu Label Studio")
ap.add_argument("--images", default="data/real_cv_private/images")
ap.add_argument("--out", default="data/real_cv_private")
ap.add_argument("--classes", default="docs/classes.txt")
ap.add_argument("--loai", default="docs/real_cv_loai_trang.txt")
ap.add_argument("--so-trang", type=int, default=50, help="so trang mong doi trong JSON")
args = ap.parse_args()

classes = [c.strip() for c in Path(args.classes).read_text(encoding="utf-8").splitlines() if c.strip()]
cid = {c: i for i, c in enumerate(classes)}
loai = set()
for line in Path(args.loai).read_text(encoding="utf-8").splitlines():
    line = line.split("#")[0].strip()
    if line:
        loai.add(line)

tasks = json.loads(Path(args.json).read_text(encoding="utf-8"))
lab_dir, chk_dir = Path(args.out) / "labels", Path(args.out) / "check"
lab_dir.mkdir(parents=True, exist_ok=True)
chk_dir.mkdir(parents=True, exist_ok=True)

COLORS = ["#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4", "#42d4f4", "#f032e6", "#9a6324", "#808000"]
try:
    font = ImageFont.truetype("arial.ttf", 18)
except OSError:
    font = ImageFont.load_default()

seen, dem_class, canh_bao = set(), Counter(), []
so_box_tong = 0
for t in tasks:
    m = re.search(r"(real_\d{3}_p\d+)\.png$", t["data"]["image"])
    if not m:
        canh_bao.append(f"task {t['id']}: khong doc duoc ten anh ({t['data']['image']})")
        continue
    page = m.group(1)
    if page in seen:
        canh_bao.append(f"{page}: xuat hien 2 lan trong JSON")
    seen.add(page)
    if page in loai:
        continue

    anns = [a for a in t.get("annotations", []) if not a.get("was_cancelled")]
    if not anns:
        canh_bao.append(f"{page}: CHUA GAN (khong co annotation)")
        continue
    if len(anns) > 1:
        canh_bao.append(f"{page}: co {len(anns)} annotation, dung ban cap nhat sau cung")
    ann = max(anns, key=lambda a: a.get("updated_at") or a.get("created_at") or "")

    lines, boxes = [], []
    for r in ann["result"]:
        if r.get("type") != "rectanglelabels":
            continue
        v = r["value"]
        name = v["rectanglelabels"][0]
        if name not in cid:
            canh_bao.append(f"{page}: nhan la '{name}' khong co trong classes.txt")
            continue
        if abs(v.get("rotation", 0)) > 0.5:
            canh_bao.append(f"{page}: box {name} bi xoay {v['rotation']:.1f} do")
        x0 = max(0.0, v["x"] / 100); y0 = max(0.0, v["y"] / 100)
        x1 = min(1.0, (v["x"] + v["width"]) / 100); y1 = min(1.0, (v["y"] + v["height"]) / 100)
        w, h = x1 - x0, y1 - y0
        if w < 0.01 or h < 0.005:
            canh_bao.append(f"{page}: box {name} qua nho ({w:.3f} x {h:.3f}) - co the ve nham")
            continue
        lines.append(f"{cid[name]} {x0 + w / 2:.6f} {y0 + h / 2:.6f} {w:.6f} {h:.6f}")
        boxes.append((name, x0, y0, x1, y1))
        dem_class[name] += 1

    if not lines:
        canh_bao.append(f"{page}: 0 box (neu trang khong phai CV thi them vao {args.loai})")
    if not any(b[0] == "contact_info" for b in boxes) and page.endswith("_p1"):
        canh_bao.append(f"{page}: trang 1 khong co contact_info - kiem lai")
    (lab_dir / f"{page}.txt").write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    so_box_tong += len(lines)

    img_path = Path(args.images) / f"{page}.png"
    if img_path.exists():
        im = Image.open(img_path).convert("RGB")
        d = ImageDraw.Draw(im)
        W, H = im.size
        for name, x0, y0, x1, y1 in boxes:
            col = COLORS[cid[name]]
            d.rectangle([x0 * W, y0 * H, x1 * W, y1 * H], outline=col, width=3)
            d.text((x0 * W + 4, y0 * H + 2), name, fill=col, font=font)
        im.save(chk_dir / f"{page}.png")
    else:
        canh_bao.append(f"{page}: khong thay anh {img_path} (bo qua anh kiem)")

thieu = args.so_trang - len(seen)
print(f"JSON co {len(seen)} trang (mong doi {args.so_trang}), loai {len(loai & seen)} trang, "
      f"ghi nhan {len(seen) - len(loai & seen)} trang, tong {so_box_tong} box")
if thieu:
    canh_bao.append(f"thieu {thieu} trang so voi mong doi - kiem lai Export")
print("So box moi class:")
for c in classes:
    print(f"  {cid[c]} {c:<13} {dem_class[c]}")
print(f"\nNhan: {lab_dir}   Anh kiem: {chk_dir}")
if canh_bao:
    print(f"\n{len(canh_bao)} CANH BAO:")
    for c in canh_bao:
        print("  -", c)
else:
    print("\n0 canh bao")
