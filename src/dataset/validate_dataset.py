"""Kiểm tra dataset v1 trước khi train."""
import argparse
import hashlib
import sys
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("--data", default="data/dataset_v1")
ap.add_argument("--real", default="data/real_cv_private")
ap.add_argument("--classes", default="docs/classes.txt")
ap.add_argument("--loai", default="docs/real_cv_loai_trang.txt")
ap.add_argument("--masked-ids", default="real_009")
args = ap.parse_args()

D = Path(args.data)
classes = [c.strip() for c in Path(args.classes).read_text(encoding="utf-8").splitlines() if c.strip()]
loai = {l.split("#")[0].strip() for l in Path(args.loai).read_text(encoding="utf-8").splitlines()} - {""}
masked = {m.strip() for m in args.masked_ids.split(",") if m.strip()}
loi, canh_bao = [], []
SPLITS = ["train", "val", "test"]

# 1. data.yaml
y = (D / "data.yaml")
if not y.exists():
    loi.append("thieu data.yaml")
else:
    txt = y.read_text(encoding="utf-8")
    names = {}
    for line in txt.splitlines():
        s = line.strip()
        if s[:1].isdigit() and ":" in s:
            k, v = s.split(":", 1)
            names[int(k)] = v.strip()
    if [names.get(i) for i in range(len(names))] != classes:
        loi.append(f"data.yaml names {names} khac docs/classes.txt")
    if f"nc: {len(classes)}" not in txt:
        loi.append("data.yaml: nc sai")

split_of, cnt, n_img = {}, {sp: Counter() for sp in SPLITS}, {}
sizes = Counter()
for sp in SPLITS:
    imgs = {p.stem: p for p in (D / "images" / sp).glob("*.png")}
    labs = {p.stem: p for p in (D / "labels" / sp).glob("*.txt")}
    n_img[sp] = len(imgs)
    # 2. cap anh - nhan
    for s in sorted(set(imgs) - set(labs)):
        loi.append(f"{sp}/{s}: co anh, thieu nhan")
    for s in sorted(set(labs) - set(imgs)):
        loi.append(f"{sp}/{s}: co nhan, thieu anh")
    for s in sorted(imgs):
        if s in split_of:
            loi.append(f"RO RI: {s} co o ca {split_of[s]} va {sp}")
        split_of[s] = sp
        # 4. anh
        try:
            with Image.open(imgs[s]) as im:
                w, h = im.size
            sizes[(w, h)] += 1
            if not (800 <= w <= 2000 and 1000 <= h <= 2600):
                canh_bao.append(f"{sp}/{s}: kich thuoc la {w}x{h}")
        except Exception as e:
            loi.append(f"{sp}/{s}: khong mo duoc anh ({e})")
        # 3. nhan
        if s not in labs:
            continue
        lines = [l for l in labs[s].read_text(encoding="utf-8").splitlines() if l.strip()]
        if not lines:
            canh_bao.append(f"{sp}/{s}: 0 box")
        if len(set(lines)) != len(lines):
            loi.append(f"{sp}/{s}: co dong nhan trung nhau")
        for k, line in enumerate(lines, 1):
            p = line.split()
            try:
                c = int(p[0]); cx, cy, bw, bh = map(float, p[1:])
                assert len(p) == 5
            except Exception:
                loi.append(f"{sp}/{s} dong {k}: sai dinh dang '{line}'")
                continue
            if not 0 <= c < len(classes):
                loi.append(f"{sp}/{s} dong {k}: class {c} ngoai 0..{len(classes) - 1}")
            if not (0 < bw <= 1 and 0 < bh <= 1):
                loi.append(f"{sp}/{s} dong {k}: rong/cao ngoai (0,1]")
            if cx - bw / 2 < -1e-4 or cx + bw / 2 > 1 + 1e-4 or cy - bh / 2 < -1e-4 or cy + bh / 2 > 1 + 1e-4:
                loi.append(f"{sp}/{s} dong {k}: box tran ra ngoai anh")
            cnt[sp][c] += 1

# 5. ro ri theo nguon
cv_split = defaultdict(set)
for s, sp in split_of.items():
    is_real = s.startswith("real_")
    if sp in ("train", "val") and is_real:
        loi.append(f"RO RI: CV that {s} nam trong {sp}")
    if sp == "test" and not is_real:
        loi.append(f"test chua trang synthetic {s}")
    if is_real:
        cv_split[s.rsplit("_p", 1)[0]].add(sp)
for cv, sps in cv_split.items():
    if len(sps) > 1:
        loi.append(f"RO RI: CV {cv} bi tach o {sorted(sps)}")

# 6. trang loai + anh da che
for s in loai & set(split_of):
    loi.append(f"{s} nam trong danh sach loai nhung van co trong {split_of[s]}")
md5 = lambda p: hashlib.md5(Path(p).read_bytes()).hexdigest()
for s, sp in split_of.items():
    if s.rsplit("_p", 1)[0] in masked:
        goc = Path(args.real) / "images" / f"{s}.png"
        che = Path(args.real) / "images_masked" / f"{s}.png"
        cur = D / "images" / sp / f"{s}.png"
        if goc.exists() and md5(cur) == md5(goc):
            loi.append(f"{s}: CV nguoi that nhung dang dung ANH CHUA CHE")
        elif che.exists() and md5(cur) != md5(che):
            loi.append(f"{s}: anh khac ban da che trong images_masked/")

# 7. moi class co mat
for i, c in enumerate(classes):
    if cnt["train"][i] == 0:
        loi.append(f"class {c} khong co box nao trong train")
    if cnt["test"][i] == 0:
        canh_bao.append(f"class {c} khong co box nao trong test")

print("Tap   | so anh | so box | box moi class")
for sp in SPLITS:
    print(f"{sp:5} | {n_img[sp]:6} | {sum(cnt[sp].values()):6} | " +
          " ".join(f"{i}:{cnt[sp][i]}" for i in range(len(classes))))
print(f"Kich thuoc anh pho bien: {sizes.most_common(3)}")
print(f"CV that trong test: {len(cv_split)} CV")
if canh_bao:
    print(f"\n{len(canh_bao)} CANH BAO:")
    for c in canh_bao[:30]:
        print("  -", c)
if loi:
    print(f"\n{len(loi)} LOI:")
    for c in loi[:50]:
        print("  -", c)
    sys.exit(1)
print("\nOK: 0 loi. Dataset hop le.")
