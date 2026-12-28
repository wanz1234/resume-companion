"""Bảng token F1 của mọi cách trên từng bộ ảnh. Đáp án vẫn là chữ từ PDF sạch.
"""
from pathlib import Path

from common import (DIRTY_OUT, GEMINI_DIR, GT_DIR, OUT_DIR, PYMUPDF_DIR, VARIANTS,
                    YOLO_DIR, load_json, token_f1)
from score import evaluate, fmt, summarize

NAMES = {"clean": "ảnh sạch", "scan": "scan nghiêng", "noise": "mờ + nhiễu", "photo": "giả ảnh chụp"}
METHODS = [("ocr_rule", "OCR + luật tiêu đề"), ("yolo", "YOLO + OCR (conf 0.701)"),
           ("yolo_conf025", "YOLO + OCR (conf 0.25)"),
           ("oracle", "Box chuẩn + OCR (trần của YOLO)"), ("gemini", "Gemini đọc ảnh (1 lần)")]


def load_dir(d, gem=False):
    out = {}
    for f in d.glob("real_*_run1.json" if gem else "real_*.json"):
        x = load_json(f)
        out[f.stem[:8]] = (x.get("parsed") or {}) if gem else x
    return out


def main():
    gt = {p.stem: load_json(p) for p in sorted(GT_DIR.glob("*.json"))}
    data = {("pdf", "ocr_rule"): load_dir(PYMUPDF_DIR), ("pdf", "yolo"): load_dir(YOLO_DIR),
            ("pdf", "yolo_conf025"): load_dir(OUT_DIR / "yolo_conf025"),
            ("pdf", "gemini"): load_dir(GEMINI_DIR, True)}
    for v in VARIANTS:
        for m, _ in METHODS:
            data[v, m] = load_dir(DIRTY_OUT / v / m, m == "gemini")
    conds = ["pdf"] + VARIANTS

    def cell(v, m, cvs):
        p = data.get((v, m), {})
        if not cvs or not set(cvs) <= set(p):
            return None
        return summarize(*evaluate(gt, p, cvs))

    def table(title, cvs, key):
        out = [f"### {title}", "", "| Cách | PDF gốc (có lớp chữ) | " + " | ".join(NAMES[v] for v in VARIANTS) + " |",
               "|---|" + "---|" * len(conds)]
        if key != "fp":
            out.append("| PyMuPDF đọc thẳng | " + fmt(cell("pdf", "ocr_rule", cvs)[key]) + " |" + " 0.000 |" * len(VARIANTS))
        for m, label in METHODS:
            vals = [cell(v, m, cvs) for v in conds]
            if m == "ocr_rule":
                vals[0] = None
            if any(vals):
                out.append(f"| {label} | " + " | ".join(fmt(s[key]) if s else "–" for s in vals) + " |")
        return out + [""]

    allc = sorted(gt)
    lines = ["# Kết quả trên ảnh scan / ảnh chụp mô phỏng (tự sinh bởi `src/week4/score_dirty.py`)", "",
             "- Bốn bộ ảnh tạo từ cùng các CV, đáp án là chữ của PDF sạch. Ảnh không có lớp chữ nên PyMuPDF đọc thẳng ra rỗng.",
             "- OCR (Tesseract, có khử nhiễu nhẹ trước) dùng chung cho luật tiêu đề và YOLO. Cột PDF gốc của YOLO dùng lớp chữ PDF, không qua OCR.",
             "- Ảnh do code mô phỏng, không phải ảnh chụp thật.", "", f"## Tất cả {len(allc)} CV", ""]
    for t, k in [("Token F1", "f1"), ("Tìm thấy mục", "found"), ("Đoán thừa", "fp")]:
        lines += table(t, allc, k)
    # tập CV mà Gemini đã chạy đủ ở mọi bộ ảnh
    gcond = [v for v in conds if data[v, "gemini"]]
    sub = sorted(set(gt).intersection(*(set(data[v, "gemini"]) for v in gcond))) if len(gcond) > 1 else []
    if sub:
        lines += [f"## {len(sub)} CV có đủ Gemini", ""]
        for t, k in [("Token F1", "f1"), ("Tìm thấy mục", "found"), ("Đoán thừa", "fp")]:
            lines += table(t, sub, k)

    lines += ["## Chất lượng OCR", "",
              "F1 giữa toàn bộ chữ OCR và toàn bộ chữ trong các mục của đáp án, không xét mục (mức trần gần đúng cho hai cách dùng OCR):", "",
              "| " + " | ".join(NAMES[v] for v in VARIANTS) + " |", "|" + "---|" * len(VARIANTS)]
    vals = []
    for v in VARIANTS:
        p = data[v, "ocr_rule"]
        f = [token_f1(" ".join(p[c].values()), " ".join(gt[c].values())) for c in allc if c in p]
        vals.append(sum(f) / len(f) if f else None)
    lines += ["| " + " | ".join(fmt(x) for x in vals) + " |"]
    Path("docs/week4_dirty.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines) + "\n\nĐã ghi docs/week4_dirty.md")


if __name__ == "__main__":
    main()
