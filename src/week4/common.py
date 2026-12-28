"""Phần dùng chung cho tuần 4: đường dẫn, danh sách CV, tách từ, token F1.

"""
import csv
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

CLASSES = ["contact_info", "summary", "education", "experience", "skills",
           "projects", "certs_awards", "publications", "other"]

EXCLUDED_CVS = {"real_009"}

PRIVATE = Path("data/real_cv_private")
PDF_DIR = PRIVATE / "pdf"
LABEL_DIR = PRIVATE / "labels"
OUT_DIR = PRIVATE / "week4"
GT_DIR = OUT_DIR / "gt"
PYMUPDF_DIR = OUT_DIR / "pymupdf"
GEMINI_DIR = OUT_DIR / "gemini"
YOLO_DIR = OUT_DIR / "yolo"
DIRTY_DIR = OUT_DIR / "dirty"        # ảnh scan / ảnh chụp mô phỏng
DIRTY_OUT = OUT_DIR / "dirty_out"    # kết quả các cách trên ảnh đó
VARIANTS = ["clean", "scan", "noise", "photo"]
YOLO_CONFS = {"yolo": 0.701, "yolo_conf025": 0.25}  # chính (chọn trên val), phụ (mặc định)
METADATA = Path("docs/real_cv_metadata.csv")
SKIP_PAGES_FILE = Path("docs/real_cv_loai_trang.txt")


def check_root():
    if not PDF_DIR.is_dir():
        raise SystemExit(f"Không thấy {PDF_DIR}. Hãy chạy lệnh từ gốc repo lab-cv "
                         "(thư mục có src/, docs/, data/).")


def skipped_pages():
    """Tập các trang bị loại, dạng {'real_018_p3', ...} (trang đánh số từ 1)."""
    if not SKIP_PAGES_FILE.exists():
        print(f"[cảnh báo] không thấy {SKIP_PAGES_FILE}, không loại trang nào")
        return set()
    text = SKIP_PAGES_FILE.read_text(encoding="utf-8")
    return set(re.findall(r"real_\d{3}_p\d+", text))


def list_cvs():
    """Danh sách mã CV dùng cho tuần 4 (bỏ real_009)."""
    ids = sorted(p.stem for p in PDF_DIR.glob("real_*.pdf"))
    return [c for c in ids if c not in EXCLUDED_CVS]


def kept_pages(doc, cv_id, skip):
    """Chỉ số trang (0-based) được giữ của một CV."""
    return [i for i in range(len(doc)) if f"{cv_id}_p{i + 1}" not in skip]


def load_columns():
    """Đọc cột so_cot trong metadata -> {cv_id: '1' hoặc '2'}. Tự tìm cột chứa mã CV."""
    if not METADATA.exists():
        print(f"[cảnh báo] không thấy {METADATA}")
        return {}
    with open(METADATA, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or "so_cot" not in rows[0]:
        print(f"[cảnh báo] {METADATA} không có cột so_cot")
        return {}
    id_col = None
    for col in rows[0]:
        if re.fullmatch(r"real_\d{3}", str(rows[0][col]).strip()):
            id_col = col
            break
    if id_col is None:
        print(f"[cảnh báo] không tìm thấy cột mã CV (real_###) trong {METADATA}")
        return {}
    out = {}
    for r in rows:
        val = str(r["so_cot"]).strip()
        m = re.search(r"\d", val)
        out[r[id_col].strip()] = "2+" if (m and int(m.group()) >= 2) else "1"
    return out


def tokens(text):
    """Chữ thường, chuẩn hoá Unicode, bỏ dấu câu, tách theo từ."""
    text = unicodedata.normalize("NFC", text or "").lower()
    return re.findall(r"\w+", text)


def token_f1(pred, gold):
    p, g = Counter(tokens(pred)), Counter(tokens(gold))
    if not p or not g:
        return 0.0
    common = sum((p & g).values())
    if common == 0:
        return 0.0
    prec = common / sum(p.values())
    rec = common / sum(g.values())
    return 2 * prec * rec / (prec + rec)


def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))
