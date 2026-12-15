
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
CLASSES = [c.strip() for c in (ROOT / "docs" / "classes.txt").read_text(encoding="utf-8").splitlines() if c.strip()]

COLORS = ["#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4",
          "#008080", "#f032e6", "#9a6324", "#808000"]


def draw_one(img_path, label_path, out_path):
    img = Image.open(img_path).convert("RGB")
    W, H = img.size
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 18)
    except OSError:
        font = ImageFont.load_default(size=18)
    n = 0
    for line in label_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        cid, xc, yc, bw, bh = line.split()
        cid = int(cid)
        xc, yc, bw, bh = float(xc) * W, float(yc) * H, float(bw) * W, float(bh) * H
        x0, y0, x1, y1 = xc - bw / 2, yc - bh / 2, xc + bw / 2, yc + bh / 2
        color = COLORS[cid % len(COLORS)]
        d.rectangle([x0, y0, x1, y1], outline=color, width=3)
        name = f"{cid} {CLASSES[cid]}"
        tw = d.textlength(name, font=font)
        d.rectangle([x1 - tw - 8, y0, x1, y0 + 22], fill=color)
        d.text((x1 - tw - 4, y0 + 2), name, fill="white", font=font)
        n += 1
    img.save(out_path)
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/synthetic/t1_test")
    args = ap.parse_args()
    data = Path(args.data)
    out = data / "check"
    out.mkdir(exist_ok=True)
    imgs = sorted((data / "images").glob("*.png"))
    for img_path in imgs:
        label_path = data / "labels" / (img_path.stem + ".txt")
        if not label_path.exists():
            print(f"THIẾU NHÃN: {img_path.name}")
            continue
        n = draw_one(img_path, label_path, out / img_path.name)
        print(f"{img_path.name}: vẽ {n} box")
    print(f"Đã lưu {len(imgs)} ảnh vào {out}/")


if __name__ == "__main__":
    main()
