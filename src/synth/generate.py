"""Sinh CV giả: HTML (Jinja2) -> PDF (Chromium qua Playwright) -> PNG + nhãn YOLO.
"""
import argparse
import json
import random
from pathlib import Path

import pymupdf
from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import sync_playwright

from fake_cv import make_cv

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
CLASSES = [c.strip() for c in (ROOT / "docs" / "classes.txt").read_text(encoding="utf-8").splitlines() if c.strip()]
CLS_ID = {c: i for i, c in enumerate(CLASSES)}

TEMPLATES = ["t1_classic", "t2_sidebar", "t3_banner"]
PAGE_SIZES_MM = {"A4": (210, 297), "Letter": (215.9, 279.4)}
PX_TO_PT = 72 / 96                  # Chromium dùng 96 px/inch, PDF dùng 72 pt/inch
BOTTOM_MARGIN_PX = 50               # mục nào tràn qua đây thì bỏ (CV giả chỉ 1 trang)
PAD_PX = 3                          # box chừa vài pixel quanh chữ (quy tắc 9)
DPI = 150

# Font có sẵn trên Windows; danh sách sau dấu phẩy là font dự phòng
FONTS = ["Arial, Helvetica, sans-serif", "Calibri, Carlito, sans-serif",
         "'Times New Roman', Times, serif", "Georgia, serif", "'Segoe UI', sans-serif",
         "Verdana, sans-serif", "Cambria, Caladea, serif"]
ACCENTS = ["#1f3a5f", "#2b6777", "#7a2e2e", "#333333", "#3c5a14", "#4b2c6f"]

# JS: [đáy thấp nhất của mọi mục, đáy thấp nhất của cột chính].
# Trang 2 cột (t2): "đầy" tính theo cột chính (.main), vì sidebar dài không làm trang trông đầy.
BOTTOM_JS = """() => {
  const bot = sel => Math.max(0, ...[...document.querySelectorAll(sel)].map(e => e.getBoundingClientRect().bottom));
  return [bot('[data-cls]'), document.querySelector('.main') ? bot('.main [data-cls]') : bot('[data-cls]')];
}"""
MAX_RICH = 8
MIN_MAIN_SECTIONS = 3  # t2: cột chính ít nhất 3 mục, nếu không thì chuyển bớt mục từ sidebar sang

# JS chạy trong trang: bỏ mục tràn trang, rồi đo box ôm sát chữ của từng mục.
MEASURE_JS = """
([limit, pad, W, H]) => {
  // 1) Bỏ các mục có đáy vượt quá giới hạn trang
  const dropped = [];
  for (const el of [...document.querySelectorAll('[data-cls]')]) {
    if (el.getBoundingClientRect().bottom > limit) { dropped.push(el.dataset.cls); el.remove(); }
  }
  // 2) Với mỗi mục: hợp (union) các hình chữ nhật của mọi đoạn chữ bên trong
  const boxes = [];
  for (const el of document.querySelectorAll('[data-cls]')) {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (!node.textContent.trim()) continue;
      const r = document.createRange();
      r.selectNodeContents(node);
      for (const rect of r.getClientRects()) {
        if (rect.width === 0 || rect.height === 0) continue;
        x0 = Math.min(x0, rect.left); y0 = Math.min(y0, rect.top);
        x1 = Math.max(x1, rect.right); y1 = Math.max(y1, rect.bottom);
      }
    }
    // Đường kẻ/hình trang trí trong mục (viền tiêu đề, nền tiêu đề, thanh kỹ năng, icon): bao theo.
    // Nền/viền của CHÍNH phần tử mục (el) thì không tính, để box vẫn ôm sát chữ.
    for (const sub of [el, ...el.querySelectorAll('*')]) {
      const cs = getComputedStyle(sub);
      const hasBg = cs.backgroundColor !== 'rgba(0, 0, 0, 0)' && cs.backgroundColor !== 'transparent';
      const deco = ['IMG', 'svg'].includes(sub.tagName) || sub.classList.contains('deco') ||
        (sub !== el && (parseFloat(cs.borderBottomWidth) > 0 || parseFloat(cs.borderTopWidth) > 0 ||
                        parseFloat(cs.borderLeftWidth) > 0 || hasBg));
      if (!deco) continue;
      const rect = sub.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) continue;
      x0 = Math.min(x0, rect.left); y0 = Math.min(y0, rect.top);
      x1 = Math.max(x1, rect.right); y1 = Math.max(y1, rect.bottom);
    }
    if (x0 === Infinity) continue;
    boxes.push({cls: el.dataset.cls,
      x0: Math.max(0, x0 - pad), y0: Math.max(0, y0 - pad),
      x1: Math.min(W, x1 + pad), y1: Math.min(H, y1 + pad)});
  }
  return {boxes, dropped};
}
"""


def random_style(rng, tpl_name):
    """Kiểu trình bày ngẫu nhiên. Các tỉ lệ là đề xuất của Claude, chỉnh được."""
    style = {
        "font": rng.choice(FONTS),
        "size": rng.choice([12, 12.5, 13, 13.5, 14]),
        "accent": rng.choice(ACCENTS),
        "case": rng.choice(["uppercase", "none"]),
        "gap": rng.randint(8, 16),
        # Thêm từ N4
        "page": "Letter" if rng.random() < 0.3 else "A4",
        "lh": rng.choice([1.25, 1.3, 1.35, 1.4, 1.5]),
        "head": rng.choices(["underline", "plain", "filled", "bar"], weights=[4, 2, 2, 2])[0],
        "skill_view": rng.choice(["tags", "chips", "bars", "list"]),
    }
    style["page_w_mm"], style["page_h_mm"] = PAGE_SIZES_MM[style["page"]]
    if tpl_name == "t2_sidebar":
        style["side"] = rng.choice(["left", "right"])
        style["side_w"] = rng.randint(28, 36)
        style["side_bg"] = rng.choice(["dark", "light", "none"])
        style["contact_pos"] = rng.choice(["top", "side"])
        # skills luôn ở sidebar; các mục ngắn khác vào sidebar theo xác suất
        style["side_cls"] = ["skills"] + [c for c, p in [("other", 0.9), ("certs_awards", 0.7),
                                                         ("education", 0.4), ("summary", 0.2)]
                                          if rng.random() < p]
        style["size"] = min(style["size"], 13)  # 2 cột chật hơn
    elif tpl_name == "t3_banner":
        style["banner_align"] = rng.choice(["left", "center"])
        style["gutter"] = rng.random() < 0.7
        style["gutter_w"] = rng.randint(18, 24)
    return style


def overlap_pairs(boxes_pt):
    """Đếm số cặp box chồng lên nhau (CV giả không được có; khác 0 là lỗi template)."""
    n = 0
    for i in range(len(boxes_pt)):
        for j in range(i + 1, len(boxes_pt)):
            a, b = boxes_pt[i], boxes_pt[j]
            if min(a[2], b[2]) - max(a[0], b[0]) > 1 and min(a[3], b[3]) - max(a[1], b[1]) > 1:
                n += 1
    return n


def to_yolo(box_pt, page_w_pt, page_h_pt):
    x0, y0, x1, y1 = box_pt
    return ((x0 + x1) / 2 / page_w_pt, (y0 + y1) / 2 / page_h_pt,
            (x1 - x0) / page_w_pt, (y1 - y0) / page_h_pt)


def word_coverage(pdf_path, boxes_pt):
    """Tỉ lệ từ trong PDF có tâm nằm trong ít nhất 1 box. Nên ~1.0."""
    page = pymupdf.open(pdf_path)[0]
    words = page.get_text("words")
    if not words:
        return 0.0
    inside = 0
    for w in words:
        cx, cy = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
        if any(b[0] <= cx <= b[2] and b[1] <= cy <= b[3] for b in boxes_pt):
            inside += 1
    return inside / len(words)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=5, help="số mẫu cần sinh")
    ap.add_argument("--out", default="data/synthetic/test")
    ap.add_argument("--seed", type=int, default=1000, help="seed đầu; mẫu i dùng seed+i")
    ap.add_argument("--template", default="all",
                    help="all (trộn cả 3) hoặc tên template, nhiều tên cách nhau dấu phẩy, vd t2_sidebar")
    args = ap.parse_args()
    tpl_names = TEMPLATES if args.template == "all" else \
        [t.strip().removesuffix(".html.j2") for t in args.template.split(",")]

    out = Path(args.out)
    for sub in ["pdf", "images", "labels", "meta"]:
        (out / sub).mkdir(parents=True, exist_ok=True)

    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=True)
    tpls = {t: env.get_template(f"{t}.html.j2") for t in tpl_names}
    n_bad = 0

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.emulate_media(media="print")  # đo layout ở chế độ in, giống lúc xuất PDF

        for i in range(args.n):
            seed = args.seed + i
            tpl_name = random.Random(seed * 104729).choice(tpl_names)  # rng riêng để chọn template
            sid = f"{tpl_name}_{seed:06d}"
            rng = random.Random(seed * 7919)
            style = random_style(rng, tpl_name)
            # Trang thật thường đầy 65–95%: chọn mức "đầy" mục tiêu bằng rng riêng
            target_fill = random.Random(seed * 15485863).uniform(0.65, 0.95)

            # Cỡ khung nhìn = cỡ trang (A4 hoặc Letter) ở 96 px/inch
            page_w_px = round(style["page_w_mm"] / 25.4 * 96)
            page_h_px = round(style["page_h_mm"] / 25.4 * 96)
            limit = page_h_px - BOTTOM_MARGIN_PX
            page.set_viewport_size({"width": page_w_px, "height": page_h_px})

            if tpl_name == "t2_sidebar":
                # Danh sách mục không đổi theo rich, nên xét 1 lần với rich=0
                present = [s["cls"] for s in make_cv(seed)["sections"]]
                for c in ["education", "certs_awards", "summary", "other"]:
                    if sum(x not in style["side_cls"] for x in present) >= MIN_MAIN_SECTIONS:
                        break
                    if c in style["side_cls"] and c in present:
                        style["side_cls"].remove(c)

            # t2: chỉ làm dày các mục ở cột chính, để sidebar không tràn trước khi cột chính kịp đầy
            all_cls = list(CLASSES)
            rich_only = [c for c in all_cls if c not in style["side_cls"]] if tpl_name == "t2_sidebar" else None

            def render(rich):
                cv = make_cv(seed, rich, rich_only)
                page.set_content(tpls[tpl_name].render(cv=cv, style=style))
                page.evaluate("document.fonts.ready")
                b_all, b_main = page.evaluate(BOTTOM_JS)
                return cv, b_all, b_main

            # Thử rich = 0, 1, 2...: dừng ở mức đầu tiên đủ đầy mà không tràn.
            # Mức nào tràn thì bỏ qua (nội dung sinh ngẫu nhiên nên mức sau có thể ngắn hơn).
            # Không mức nào đạt thì lấy mức đầy nhất mà không tràn.
            best = None  # (bottom, rich)
            for r in range(MAX_RICH + 1):
                _, b_all, b_main = render(r)
                if b_all > limit and r > 0:
                    continue
                if best is None or b_main > best[0]:
                    best = (b_main, r)
                if b_main >= target_fill * page_h_px:
                    break
            bottom, rich = best
            if rich != r:
                render(rich)  # dựng lại đúng mức đã chọn trước khi đo box và xuất PDF
            res = page.evaluate(MEASURE_JS, [page_h_px - BOTTOM_MARGIN_PX, PAD_PX, page_w_px, page_h_px])

            pdf_path = out / "pdf" / f"{sid}.pdf"
            page.pdf(path=str(pdf_path), prefer_css_page_size=True, print_background=True)

            doc = pymupdf.open(pdf_path)
            assert len(doc) == 1, f"{sid}: PDF có {len(doc)} trang, cần đúng 1"
            pg = doc[0]
            W, H = pg.rect.width, pg.rect.height
            pg.get_pixmap(dpi=DPI).save(out / "images" / f"{sid}.png")
            doc.close()

            boxes_pt = []
            lines = []
            for b in res["boxes"]:
                bp = [b["x0"] * PX_TO_PT, b["y0"] * PX_TO_PT, b["x1"] * PX_TO_PT, b["y1"] * PX_TO_PT]
                boxes_pt.append(bp)
                xc, yc, bw, bh = to_yolo(bp, W, H)
                lines.append(f"{CLS_ID[b['cls']]} {xc:.6f} {yc:.6f} {bw:.6f} {bh:.6f}")
            (out / "labels" / f"{sid}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

            cov = word_coverage(pdf_path, boxes_pt)
            ovl = overlap_pairs(boxes_pt)
            meta = {"id": sid, "seed": seed, "template": tpl_name, "style": style,
                    "page_pt": [W, H], "dropped": res["dropped"], "word_coverage": round(cov, 4),
                    "overlap_pairs": ovl, "rich": rich, "fill": round(bottom / page_h_px, 3),
                    "boxes_pt": [{"cls": b["cls"], "xyxy": [round(v, 2) for v in bp]}
                                 for b, bp in zip(res["boxes"], boxes_pt)]}
            (out / "meta" / f"{sid}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

            bad = cov < 0.999 or ovl > 0
            n_bad += bad
            print(f"{sid}: {len(lines)} box, bỏ {len(res['dropped'])} mục tràn trang, "
                  f"từ nằm trong box = {cov:.1%}, cặp box chồng nhau = {ovl}" + ("  <-- KIỂM TRA" if bad else ""))

        browser.close()
    print(f"Xong. Kết quả ở {out}/  |  {n_bad}/{args.n} trang cần kiểm tra (coverage < 100% hoặc box chồng nhau)")


if __name__ == "__main__":
    main()
