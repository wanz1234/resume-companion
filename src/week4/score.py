"""Chấm điểm tuần 4: token F1 theo CV, class giữa dự đoán và đáp án.

- Chỉ chấm các class có trong đáp án của CV đó.
- "Tìm thấy": class có trong đáp án mà dự đoán khác rỗng.
- "Đoán thừa": class không có trong đáp án mà dự đoán khác rỗng.
- Gemini: tính từng lần chạy rồi báo trung bình +- độ lệch chuẩn qua các lần.
"""
import csv
import re
import statistics
from pathlib import Path

from common import (CLASSES, GEMINI_DIR, GT_DIR, OUT_DIR, PYMUPDF_DIR, load_columns,
                    load_json, token_f1)

RESULT_MD = Path("docs/week4_results.md")


def evaluate(gt, preds, cvs):
    """preds: {cv: {class: text}}. Trả về dict các chỉ số + danh sách dòng chi tiết."""
    rows = []
    fp = neg = 0
    for cv in cvs:
        g, p = gt[cv], preds[cv]
        for c in CLASSES:
            gold, pred = g.get(c, ""), (p or {}).get(c, "") if p else ""
            if gold.strip():
                rows.append({"cv": cv, "class": c, "f1": token_f1(pred, gold),
                             "found": int(bool(pred.strip()))})
            else:
                neg += 1
                fp += int(bool(pred.strip()))
    return rows, fp, neg


def summarize(rows, fp, neg, cols=None, col_value=None):
    if col_value is not None:
        rows = [r for r in rows if cols.get(r["cv"]) == col_value]
    if not rows:
        return None
    out = {
        "n_cv": len({r["cv"] for r in rows}),
        "n_pair": len(rows),
        "f1": statistics.mean(r["f1"] for r in rows),
        "found": statistics.mean(r["found"] for r in rows),
        "fp": (fp / neg) if (neg and col_value is None) else None,
    }
    for c in CLASSES:
        rc = [r["f1"] for r in rows if r["class"] == c]
        out[c] = statistics.mean(rc) if rc else None
        out["n_" + c] = len(rc)
    return out


def fmt(x):
    return "–" if x is None else f"{x:.3f}"


def fmt_ms(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return "–"
    if len(vals) == 1:
        return f"{vals[0]:.3f}"
    return f"{statistics.mean(vals):.3f} ± {statistics.stdev(vals):.3f}"


def main():
    gt = {p.stem: load_json(p) for p in sorted(GT_DIR.glob("*.json"))}
    if not gt:
        raise SystemExit(f"Chưa có đáp án trong {GT_DIR}. Chạy gt_text.py trước.")
    cols = load_columns()
    all_cvs = sorted(gt)

    # (B) PyMuPDF
    pym = {cv: load_json(PYMUPDF_DIR / f"{cv}.json") for cv in all_cvs
           if (PYMUPDF_DIR / f"{cv}.json").exists()}

    # (A) Gemini: {run: {cv: parsed}}
    gem = {}
    for f in GEMINI_DIR.glob("*_run*.json"):
        m = re.fullmatch(r"(real_\d{3})_run(\d+)", f.stem)
        if not m or m.group(1) not in gt:
            continue
        d = load_json(f)
        gem.setdefault(int(m.group(2)), {})[m.group(1)] = d.get("parsed") or {}
    runs = sorted(gem)
    gem_cvs = sorted(gem[1]) if 1 in gem else []
    incomplete = [k for k in runs if not set(gem_cvs) <= set(gem[k])]
    runs = [k for k in runs if k not in incomplete]
    if incomplete:
        print(f"[bỏ qua] lần chạy chưa đủ {len(gem_cvs)} CV: {incomplete}")

    lines = ["# Kết quả tuần 4: Gemini vs PyMuPDF (tự sinh bởi `src/week4/score.py`)", ""]
    lines.append(f"- Đáp án: {len(gt)} CV (bỏ real_009, bỏ trang trong `real_cv_loai_trang.txt`).")
    lines.append(f"- PyMuPDF: {len(pym)} CV. Gemini: {len(gem_cvs)} CV có đủ {len(runs)} lần chạy.")
    lines.append("- Chỉ số: token F1 trung bình trên các cặp (CV, class có trong đáp án). "
                 "Gemini: trung bình ± độ lệch chuẩn qua các lần chạy.")
    lines.append("")

    detail = []
    groups = [("Tất cả", None), ("CV 1 cột", "1"), ("CV 2 cột", "2+")]

    def pym_summary(cvs):
        rows, fp, neg = evaluate(gt, pym, cvs)
        return rows, {name: summarize(rows, fp, neg, cols, v) for name, v in groups}

    def gem_summaries(cvs):
        per_run = []
        for k in runs:
            rows, fp, neg = evaluate(gt, gem[k], cvs)
            per_run.append((k, rows, {name: summarize(rows, fp, neg, cols, v) for name, v in groups}))
        return per_run

    pym_rows, pym_all = pym_summary(sorted(pym))
    detail += [dict(r, method="pymupdf", run="") for r in pym_rows]

    # Bảng 1: tổng + 1 cột / 2 cột
    lines += ["## 1. F1 tổng và theo số cột", "",
              "| Cách | Tập CV | Nhóm | Số CV | F1 | Tìm thấy mục | Đoán thừa |",
              "|---|---|---|---|---|---|---|"]
    for name, _ in groups:
        s = pym_all[name]
        if s:
            lines.append(f"| PyMuPDF + luật tiêu đề | tất cả | {name} | {s['n_cv']} | {fmt(s['f1'])} "
                         f"| {fmt(s['found'])} | {fmt(s['fp'])} |")
    if gem_cvs:
        _, pym_sub = pym_summary(gem_cvs)
        per_run = gem_summaries(gem_cvs)
        for k, rows, _ in per_run:
            detail += [dict(r, method="gemini", run=k) for r in rows]
        for name, _ in groups:
            s = pym_sub[name]
            if s:
                lines.append(f"| PyMuPDF + luật tiêu đề | tập Gemini | {name} | {s['n_cv']} | "
                             f"{fmt(s['f1'])} | {fmt(s['found'])} | {fmt(s['fp'])} |")
        for name, _ in groups:
            ss = [p[2][name] for p in per_run if p[2][name]]
            if ss:
                lines.append(f"| Gemini ({len(runs)} lần) | tập Gemini | {name} | {ss[0]['n_cv']} | "
                             f"{fmt_ms([s['f1'] for s in ss])} | {fmt_ms([s['found'] for s in ss])} | "
                             f"{fmt_ms([s['fp'] for s in ss])} |")
    lines.append("")

    # Bảng 2: theo class
    lines += ["## 2. F1 theo class (nhóm Tất cả)", "",
              "| Class | Số cặp (PyMuPDF) | PyMuPDF | PyMuPDF (tập Gemini) | Gemini |",
              "|---|---|---|---|---|"]
    for c in CLASSES:
        a = pym_all["Tất cả"]
        sub = gem_val = "–"
        if gem_cvs:
            sub = fmt(pym_sub["Tất cả"][c])
            gem_val = fmt_ms([p[2]["Tất cả"][c] for p in per_run if p[2]["Tất cả"]])
        lines.append(f"| {c} | {a['n_' + c]} | {fmt(a[c])} | {sub} | {gem_val} |")
    lines.append("")
    lines.append("Ghi chú: \"Đoán thừa\" = tỉ lệ class không có trong đáp án nhưng dự đoán khác rỗng.")

    RESULT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUT_DIR / "scores_per_cv.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["method", "run", "cv", "class", "f1", "found"])
        w.writeheader()
        w.writerows(detail)
    print("\n".join(lines))
    print(f"\nĐã ghi {RESULT_MD} và {OUT_DIR / 'scores_per_cv.csv'}")


if __name__ == "__main__":
    main()
