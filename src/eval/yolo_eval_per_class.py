"""B1: số liệu YOLO từng class trên val (synthetic) và test (CV thật).

In và lưu: mAP50, mAP50-95, P, R, số trang, số box cho từng class, cả 2 tập;
tốc độ (ms/ảnh) trên máy đang chạy; kích thước model.

Chạy (Colab, sau khi giải nén dataset):
    python src/eval/yolo_eval_per_class.py --weights <best.pt> --data <data.yaml> --out <thư mục ra>
"""
import argparse
import csv
import os
from pathlib import Path

from ultralytics import YOLO


def count_boxes(data_yaml, split, nc):
    """Đếm số box từng class trong thư mục labels của split (images/... -> labels/...)."""
    import yaml
    d = yaml.safe_load(open(data_yaml, encoding="utf-8"))
    root = Path(d.get("path", Path(data_yaml).parent))
    if not root.is_absolute():
        root = Path(data_yaml).parent / root
    img_dir = root / d[split]
    lab_dir = Path(str(img_dir).replace("images", "labels"))
    counts = [0] * nc
    n_img = len([p for p in img_dir.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg")])
    for f in lab_dir.glob("*.txt"):
        for line in f.read_text().splitlines():
            if line.strip():
                counts[int(line.split()[0])] += 1
    return n_img, counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--imgsz", type=int, default=1024)
    ap.add_argument("--out", default="eval_per_class")
    ap.add_argument("--device", default=None, help="vd 0 (GPU) hoặc cpu")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    model = YOLO(args.weights)
    names = model.names
    nc = len(names)
    n_params = sum(p.numel() for p in model.model.parameters())
    size_mb = os.path.getsize(args.weights) / 1e6

    rows, lines = [], []
    for split in ["val", "test"]:
        m = model.val(data=args.data, split=split, imgsz=args.imgsz, batch=8,
                      device=args.device, plots=False, verbose=False,
                      project=str(out), name=f"val_{split}", exist_ok=True)
        b = m.box
        n_img, counts = count_boxes(args.data, split, nc)
        idx = list(b.ap_class_index)
        sp = m.speed
        lines += [f"## {split}  ({n_img} ảnh)", "",
                  f"Tốc độ: tiền xử lý {sp['preprocess']:.1f} ms, suy luận {sp['inference']:.1f} ms, "
                  f"hậu xử lý {sp['postprocess']:.1f} ms / ảnh", "",
                  "| Class | Số box | P | R | mAP50 | mAP50-95 |", "|---|---|---|---|---|---|",
                  f"| **all** | {sum(counts)} | {b.mp:.3f} | {b.mr:.3f} | {b.map50:.3f} | {b.map:.3f} |"]
        rows.append({"split": split, "class": "all", "boxes": sum(counts), "P": b.mp, "R": b.mr,
                     "mAP50": b.map50, "mAP50_95": b.map})
        for c in range(nc):
            if c in idx:
                i = idx.index(c)
                p, r, a50, a = b.p[i], b.r[i], b.ap50[i], b.ap[i]
                lines.append(f"| {names[c]} | {counts[c]} | {p:.3f} | {r:.3f} | {a50:.3f} | {a:.3f} |")
                rows.append({"split": split, "class": names[c], "boxes": counts[c], "P": p, "R": r,
                             "mAP50": a50, "mAP50_95": a})
            else:
                lines.append(f"| {names[c]} | {counts[c]} | – | – | – | – |")
        lines.append("")

    lines += [f"Model: {Path(args.weights).name}, {n_params / 1e6:.2f} triệu tham số, "
              f"file {size_mb:.1f} MB, imgsz {args.imgsz}."]
    with open(out / "per_class.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["split", "class", "boxes", "P", "R", "mAP50", "mAP50_95"])
        w.writeheader()
        w.writerows(rows)
    (out / "per_class.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nĐã lưu {out / 'per_class.md'} và {out / 'per_class.csv'}")


if __name__ == "__main__":
    main()
