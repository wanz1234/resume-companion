
from __future__ import annotations

import importlib
import shutil
import subprocess
import sys
import tempfile
from importlib import metadata
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
MIN_PYTHON = (3, 11)

PACKAGES = [
    ("numpy", "numpy"),
    ("pandas", "pandas"),
    ("matplotlib", "matplotlib"),
    ("sklearn", "scikit-learn"),
    ("PIL", "pillow"),
    ("pymupdf", "pymupdf"),
    ("pdfplumber", "pdfplumber"),
    ("jupyterlab", "jupyterlab"),
    ("ipykernel", "ipykernel"),
]

EXPECTED_DIRS = [
    "data/raw",
    "data/real_cv_private",
    "data/synthetic",
    "src",
    "notebooks",
    "docs",
]

failures = 0


def ok(msg: str) -> None:
    print(f"[OK]       {msg}")


def fail(msg: str) -> None:
    global failures
    failures += 1
    print(f"[LỖI]      {msg}")


def warn(msg: str) -> None:
    print(f"[CẢNH BÁO] {msg}")


def check_python() -> None:
    v = sys.version_info
    label = f"Python {v.major}.{v.minor}.{v.micro}"
    if (v.major, v.minor) >= MIN_PYTHON:
        ok(label)
    else:
        fail(f"{label}: cần Python >= {MIN_PYTHON[0]}.{MIN_PYTHON[1]}")
    if sys.prefix != sys.base_prefix:
        ok(f"Đang dùng môi trường ảo: {sys.prefix}")
    else:
        warn("Chưa kích hoạt venv (python đang là bản hệ thống). "
             "Chạy: source .venv/bin/activate  (Windows: .venv\\Scripts\\Activate.ps1)")


def check_packages() -> None:
    for import_name, pip_name in PACKAGES:
        try:
            importlib.import_module(import_name)
            ok(f"{pip_name} {metadata.version(pip_name)}")
        except Exception as exc:
            fail(f"{pip_name}: không import được ({exc.__class__.__name__}: {exc}). "
                 f"Thử: pip install {pip_name}")


def check_git() -> None:
    if not shutil.which("git"):
        fail("Chưa cài git (https://git-scm.com/downloads)")
        return
    version = subprocess.run(["git", "--version"], capture_output=True, text=True).stdout.strip()
    ok(version)
    for key in ("user.name", "user.email"):
        value = subprocess.run(["git", "config", "--get", key],
                               capture_output=True, text=True).stdout.strip()
        if value:
            ok(f"git config {key} = {value}")
        else:
            warn(f'Chưa đặt git config {key}. Chạy: git config --global {key} "..."')


def check_dirs() -> None:
    for rel in EXPECTED_DIRS:
        path = ROOT / rel
        if path.is_dir():
            ok(f"Thư mục {rel}/")
        else:
            path.mkdir(parents=True, exist_ok=True)
            ok(f"Thư mục {rel}/ (đã tạo vì thiếu)")


def check_pdf_smoke_test() -> None:
    """Tạo 1 PDF nhỏ bằng PyMuPDF, đọc lại bằng cả PyMuPDF và pdfplumber, render ra PNG."""
    try:
        import pdfplumber
        import pymupdf

        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = Path(tmp) / "smoke.pdf"
            png_path = Path(tmp) / "smoke.png"

            doc = pymupdf.open()
            page = doc.new_page()
            page.insert_text((72, 100), "Hello CV skills", fontsize=14)
            doc.save(str(pdf_path))
            doc.close()

            with pymupdf.open(str(pdf_path)) as doc:
                page = doc[0]
                words_mu = [w[4] for w in page.get_text("words")]
                page.get_pixmap(dpi=100).save(str(png_path))

            with pdfplumber.open(str(pdf_path)) as pdf:
                words_pl = [w["text"] for w in pdf.pages[0].extract_words()]

            expected = ["Hello", "CV", "skills"]
            if words_mu != expected:
                fail(f"PyMuPDF đọc sai chữ: {words_mu}")
            elif words_pl != expected:
                fail(f"pdfplumber đọc sai chữ: {words_pl}")
            elif not png_path.exists() or png_path.stat().st_size == 0:
                fail("PyMuPDF không render được PNG")
            else:
                ok("PDF smoke test: tạo PDF, đọc chữ bằng PyMuPDF + pdfplumber, render PNG")
    except Exception as exc:
        fail(f"PDF smoke test thất bại ({exc.__class__.__name__}: {exc})")


def main() -> int:
    print(f"Repo: {ROOT}\n")
    check_python()
    check_packages()
    check_git()
    check_dirs()
    check_pdf_smoke_test()
    print()
    if failures:
        print(f"Có {failures} mục [LỖI]. Sửa xong chạy lại: python src/check_env.py")
        return 1
    print("Tất cả OK. Sẵn sàng cho Ngày 2.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
