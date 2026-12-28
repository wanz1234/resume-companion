"""Do do nhat quan khi gan nhan: so lan gan chinh (real_cv_v1) voi lan gan lai (real_cv_recheck).

import argparse
import json
import re
from pathlib import Path
"""

def load(path):
    """-> {trang: [(class, x0, y0, x1, y1), ...]} toa do 0-1, ban annotation moi nhat."""
    out = {}
    for t in json.loads(Path(path).read_text(encoding="utf-8")):
        m = re.search(r"(real_\d{3}_p\d+)\.png$", t["data"]["image"])
        anns = [a for a in t.get("annotations", []) if not a.get("was_cancelled")]
        if not m or not anns:
            continue
        ann = max(anns, key=lambda a: a.get("updated_at") or a.get("created_at") or "")
        boxes = []
        for r in ann["result"]:
            if r.get("type") != "rectanglelabels":
                continue
            v = r["value"]
            x0, y0 = v["x"] / 100, v["y"] / 100
            x1, y1 = x0 + v["width"] / 100, y0 + v["height"] / 100
            if v["width"] / 100 < 0.01 or v["height"] / 100 < 0.005:
                continue  # box bam nham, giong ls_to_yolo.py
            boxes.append((v["rectanglelabels"][0], x0, y0, x1, y1))
        out[m.group(1)] = boxes
    return out


def iou(a, b):
    ix = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    iy = max(0.0, min(a[4], b[4]) - max(a[2], b[2]))
    inter = ix * iy
    ua = (a[3] - a[1]) * (a[4] - a[2]) + (b[3] - b[1]) * (b[4] - b[2]) - inter
    return inter / ua if ua > 0 else 0.0


ap = argparse.ArgumentParser()
ap.add_argument("--a", required=True, help="JSON lan gan chinh")
ap.add_argument("--b", required=True, help="JSON lan gan lai")
ap.add_argument("--nguong", type=float, default=0.5, help="IoU toi thieu de coi 2 box la cung 1 muc")
args = ap.parse_args()

A, B = load(args.a), load(args.b)
pages = sorted(set(A) & set(B))
if not pages:
    raise SystemExit("Khong co trang nao chung giua 2 file JSON")

all_iou, lech_class, chi_a, chi_b = [], [], 0, 0
for p in pages:
    pairs = sorted(((iou(a, b), i, j) for i, a in enumerate(A[p]) for j, b in enumerate(B[p])), reverse=True)
    used_a, used_b, page_iou = set(), set(), []
    for v, i, j in pairs:  # ghep tham lam: cap IoU cao nhat truoc
        if v < args.nguong or i in used_a or j in used_b:
            continue
        used_a.add(i); used_b.add(j); page_iou.append(v)
        if A[p][i][0] != B[p][j][0]:
            lech_class.append(f"{p}: lan 1 = {A[p][i][0]}, lan 2 = {B[p][j][0]} (IoU {v:.2f})")
    na, nb = len(A[p]) - len(used_a), len(B[p]) - len(used_b)
    chi_a += na; chi_b += nb
    all_iou += page_iou
    tb = sum(page_iou) / len(page_iou) if page_iou else 0
    print(f"{p}: lan 1 {len(A[p])} box, lan 2 {len(B[p])} box, ghep duoc {len(page_iou)}, "
          f"IoU TB {tb:.3f}, chi co o lan 1: {na}, chi co o lan 2: {nb}")

n1 = sum(len(A[p]) for p in pages)
print(f"\nTONG {len(pages)} trang: IoU trung binh {sum(all_iou) / len(all_iou):.3f} tren {len(all_iou)} cap box"
      f" (thap nhat {min(all_iou):.3f})")
print(f"Ghep duoc {len(all_iou)}/{n1} box lan 1 ({len(all_iou) / n1:.0%}); "
      f"chi co o lan 1: {chi_a}; chi co o lan 2: {chi_b}")
print(f"Lech class: {len(lech_class)}/{len(all_iou)} cap ghep")
for s in lech_class:
    print("  -", s)
