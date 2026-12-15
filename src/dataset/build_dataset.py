"""Ghép dataset v1 cho YOLO từ: synthetic (train/val) + CV thật đã gán nhãn (test)."""
import argparse
import csv
import json
import random
import shutil
from collections import Counter
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--synth", required=True, help="thu muc synthetic (co images/ labels/ meta/)")
ap.add_argument("--real", default="data/real_cv_private")
ap.add_argument("--out", default="data/dataset_v1")
ap.add_argument("--val-frac", type=float, default=0.15)
ap.add_argument("--seed", type=int, default=42)
ap.add_argument("--masked-ids", default="real_009", help="CV nguoi that, phai dung anh da che (cach nhau dau phay)")
ap.add_argument("--classes", default="docs/classes.txt")
ap.add_argument("--loai", default="docs/real_cv_loai_trang.txt")
args = ap.parse_args()

classes = [c.strip() for c in Path(args.classes).read_text(encoding="utf-8").splitlines() if c.strip()]
loai = {l.split("#")[0].strip() for l in Path(args.loai).read_text(encoding="utf-8").splitlines()} - {""}
masked = {m.strip() for m in args.masked_ids.split(",") if m.strip()}
synth, real, out = Path(args.synth), Path(args.real), Path(args.out)

if out.exists():
    shutil.rmtree(out)  # dung lai tu dau moi lan, tranh sot file cu
for kind in ["images", "labels"]:
    for sp in ["train", "val", "test"]:
        (out / kind / sp).mkdir(parents=True, exist_ok=True)

# --- synthetic -> train/val
ids, bo_loi = [], []
for lab in sorted((synth / "labels").glob("*.txt")):
    sid = lab.stem
    meta_p = synth / "meta" / f"{sid}.json"
    if meta_p.exists():
        m = json.loads(meta_p.read_text(encoding="utf-8"))
        if m.get("word_coverage", 1) < 0.999 or m.get("overlap_pairs", 0) > 0:
            bo_loi.append(sid)
            continue
    if not (synth / "images" / f"{sid}.png").exists():
        raise SystemExit(f"Thieu anh cho {sid}")
    ids.append(sid)
rng = random.Random(args.seed)
rng.shuffle(ids)
n_val = round(len(ids) * args.val_frac)
split_of = {sid: ("val" if k < n_val else "train") for k, sid in enumerate(ids)}

rows = []
for sid, sp in sorted(split_of.items()):
    shutil.copy2(synth / "images" / f"{sid}.png", out / "images" / sp / f"{sid}.png")
    shutil.copy2(synth / "labels" / f"{sid}.txt", out / "labels" / sp / f"{sid}.txt")
    rows.append([sid, sp, "synthetic", sid.rsplit("_", 1)[0]])

# --- CV that -> test
for lab in sorted((real / "labels").glob("real_*.txt")):
    pid = lab.stem
    if pid in loai:
        continue
    cv = pid.rsplit("_p", 1)[0]
    src = real / ("images_masked" if cv in masked else "images") / f"{pid}.png"
    if not src.exists():
        raise SystemExit(f"Thieu anh {src}" + (" -> chay mask_pii.py truoc" if cv in masked else ""))
    shutil.copy2(src, out / "images" / "test" / f"{pid}.png")
    shutil.copy2(lab, out / "labels" / "test" / f"{pid}.txt")
    rows.append([pid, "test", "real" + (" (da che)" if cv in masked else ""), cv])

with open(out / "split.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["trang", "tap", "nguon", "nhom"])
    w.writerows(rows)

names = "\n".join(f"  {i}: {c}" for i, c in enumerate(classes))
(out / "data.yaml").write_text(
    f"# Dataset v1 - Resume Companion. Sinh boi src/dataset/build_dataset.py\n"
    f"# Tren Colab: sua 'path' thanh noi giai nen dataset (vd /content/dataset_v1)\n"
    f"path: {out.resolve().as_posix()}\ntrain: images/train\nval: images/val\ntest: images/test\n"
    f"nc: {len(classes)}\nnames:\n{names}\n", encoding="utf-8")

# --- thong ke
print(f"Bo {len(bo_loi)} trang synthetic bi danh dau loi" + (f": {', '.join(bo_loi[:5])}..." if bo_loi else ""))
for sp in ["train", "val", "test"]:
    labs = list((out / "labels" / sp).glob("*.txt"))
    cnt = Counter()
    for l in labs:
        for line in l.read_text(encoding="utf-8").split("\n"):
            if line.strip():
                cnt[int(line.split()[0])] += 1
    print(f"{sp:5}: {len(labs):4} anh, {sum(cnt.values()):5} box | " +
          " ".join(f"{classes[i][:7]}={cnt[i]}" for i in range(len(classes))))
print(f"\nDa ghi {out}/ (data.yaml, split.csv). Tiep theo: python src/dataset/validate_dataset.py")
