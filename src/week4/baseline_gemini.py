"""Cách (A): gửi thẳng PDF cho Gemini, yêu cầu trả JSON 9 khoá class.
"""
import argparse
import json
import os
import random
import sys
import time
from datetime import datetime

import pymupdf

from common import (CLASSES, DIRTY_DIR, DIRTY_OUT, EXCLUDED_CVS, GEMINI_DIR, PDF_DIR, VARIANTS,
                    check_root, kept_pages, list_cvs, load_columns, save_json, skipped_pages)

PROMPT = """You are given a resume (CV) as a PDF.
Split its text into these 9 sections and return ONLY a JSON object with exactly these keys:
contact_info, summary, education, experience, skills, projects, certs_awards, publications, other.

Section definitions:
- contact_info: name, job title right under the name, phone, email, address, links, date/place of birth, personal-info block.
- summary: self introduction, career/research objective, about me, profile.
- education: education, degrees, academic background.
- experience: work experience, internships, teaching, industrial training.
- skills: technical skills, soft skills, tools, programming languages.
- projects: projects, portfolio.
- certs_awards: certifications, awards, honors, courses, training, scholarships.
- publications: papers, books, conference papers, talks, peer reviews.
- other: everything else (languages, interests, hobbies, extracurricular, memberships, references...).

Rules:
- Copy the text of each section VERBATIM, including its heading. Do not summarize, translate, reorder or fix anything.
- If a section appears several times, concatenate all parts in reading order.
- If a section does not exist, use an empty string "".
- Every piece of text belongs to at most one section.
"""


def make_schema(types):
    return types.Schema(
        type=types.Type.OBJECT,
        properties={c: types.Schema(type=types.Type.STRING) for c in CLASSES},
        required=CLASSES,
    )


def pdf_bytes_without_skipped(cv_id, skip):
    doc = pymupdf.open(PDF_DIR / f"{cv_id}.pdf")
    keep = kept_pages(doc, cv_id, skip)
    if len(keep) != len(doc):
        doc.select(keep)
    return doc.tobytes(), len(keep)


def image_parts(types, variant, cv_id):
    """Các ảnh trang của một CV trong bộ ảnh (clean/scan/noise/photo), theo thứ tự trang."""
    files = sorted((DIRTY_DIR / variant).glob(f"{cv_id}_p*.jpg"), key=lambda f: int(f.stem.split("_p")[1]))
    if not files:
        raise SystemExit(f"Không thấy ảnh {variant} của {cv_id}. Chạy make_dirty.py trước.")
    return [types.Part.from_bytes(data=f.read_bytes(), mime_type="image/jpeg") for f in files]


def pick_balanced(cvs, n, seed=0):
    cols = load_columns()
    one = [c for c in cvs if cols.get(c) == "1"]
    two = [c for c in cvs if cols.get(c) == "2+"]
    rng = random.Random(seed)
    rng.shuffle(one)
    rng.shuffle(two)
    k = n // 2
    chosen = one[:k] + two[:n - k]
    if len(chosen) < n:
        print(f"[cảnh báo] chỉ chọn được {len(chosen)} CV (1 cột: {len(one)}, 2 cột: {len(two)})")
    return sorted(chosen)


def call_with_retry(client, types, model, parts, prompt, max_tries=5):
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=make_schema(types),
    )
    wait = 30
    for attempt in range(1, max_tries + 1):
        try:
            t = time.time()
            resp = client.models.generate_content(
                model=model,
                contents=[*parts, prompt],
                config=config,
            )
            return resp, time.time() - t  # chỉ tính lần gọi thành công, không tính lúc chờ
        except Exception as e:  # 429 = vượt giới hạn, 5xx = máy chủ bận
            code = getattr(e, "code", None)
            if code is None and "timeout" in type(e).__name__.lower():
                code = "quá giờ"
            if code in (429, 500, 502, 503, 504, "quá giờ") and attempt < max_tries:
                print(f"    lỗi {code}, chờ {wait}s rồi thử lại ({attempt}/{max_tries})", flush=True)
                time.sleep(wait)
                wait *= 2
                continue
            raise


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", help="tên model, xem bằng --list-models")
    ap.add_argument("--runs", type=int, default=3, help="số lần chạy mỗi CV")
    ap.add_argument("--balanced", type=int, default=0,
                    help="chỉ chạy N CV (nửa 1 cột, nửa 2 cột); 0 = tất cả")
    ap.add_argument("--cvs", nargs="*", help="chỉ chạy các CV này, vd real_001 real_002")
    ap.add_argument("--sleep", type=float, default=15, help="giây nghỉ giữa 2 lần gọi")
    ap.add_argument("--timeout", type=float, default=180, help="giây chờ tối đa cho một lần gọi")
    ap.add_argument("--variant", choices=VARIANTS, help="gửi ảnh của bộ này thay cho PDF")
    ap.add_argument("--list-models", action="store_true")
    args = ap.parse_args()

    if not os.environ.get("GEMINI_API_KEY"):
        sys.exit("Chưa đặt biến môi trường GEMINI_API_KEY (xem hướng dẫn).")
    from google import genai
    from google.genai import types
    # tự đọc GEMINI_API_KEY; quá --timeout giây không trả lời thì bỏ lần gọi đó và thử lại
    client = genai.Client(http_options=types.HttpOptions(timeout=int(args.timeout * 1000)))

    if args.list_models:
        for m in client.models.list():
            actions = getattr(m, "supported_actions", None) or []
            if "generateContent" in actions:
                print(m.name.replace("models/", ""))
        return
    if not args.model:
        sys.exit("Thiếu --model. Chạy với --list-models để xem tên model.")

    check_root()
    skip = skipped_pages()
    cvs = list_cvs()
    if args.cvs:
        cvs = [c for c in args.cvs if c not in EXCLUDED_CVS]
    elif args.balanced:
        cvs = pick_balanced(cvs, args.balanced)
    assert not EXCLUDED_CVS & set(cvs)
    print(f"Model {args.model}, {len(cvs)} CV x {args.runs} lần: {cvs}")

    out_dir = DIRTY_OUT / args.variant / "gemini" if args.variant else GEMINI_DIR
    prompt = PROMPT.replace("as a PDF", "as page images") if args.variant else PROMPT
    n_call = n_fail = 0
    for k in range(1, args.runs + 1):
        for cv_id in cvs:
            out = out_dir / f"{cv_id}_run{k}.json"
            if out.exists():
                continue
            if args.variant:
                parts = image_parts(types, args.variant, cv_id)
                n_pages = len(parts)
            else:
                pdf, n_pages = pdf_bytes_without_skipped(cv_id, skip)
                parts = [types.Part.from_bytes(data=pdf, mime_type="application/pdf")]
            print(f"  run {k} {cv_id} ({n_pages} trang)...", flush=True)
            t0 = time.time()
            try:
                resp, last_try = call_with_retry(client, types, args.model, parts, prompt)
            except Exception as e:
                print(f"    THẤT BẠI: {type(e).__name__}: {str(e)[:200]}")
                n_fail += 1
                time.sleep(args.sleep)
                continue
            raw = resp.text or ""
            try:
                parsed = json.loads(raw)
                parsed = {c: str(parsed.get(c) or "") for c in CLASSES}
            except json.JSONDecodeError:
                parsed = None
                print("    [cảnh báo] câu trả lời không phải JSON hợp lệ (vẫn lưu, chấm = 0)")
            usage = getattr(resp, "usage_metadata", None)
            save_json(out, {
                "cv": cv_id, "run": k, "model": args.model,
                "time": datetime.now().isoformat(timespec="seconds"),
                "seconds": round(time.time() - t0, 1),
                "seconds_last_try": round(last_try, 2),
                "prompt_tokens": getattr(usage, "prompt_token_count", None),
                "output_tokens": getattr(usage, "candidates_token_count", None),
                "raw_text": raw, "parsed": parsed,
            })
            print(f"    xong sau {last_try:.0f}s", flush=True)
            n_call += 1
            time.sleep(args.sleep)
    print(f"Xong: {n_call} lần gọi mới, {n_fail} thất bại -> {out_dir}")
    if n_fail:
        print("Chạy lại đúng lệnh trên để thử lại các CV thất bại.")


if __name__ == "__main__":
    main()
