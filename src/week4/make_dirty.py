"""từ PDF sạch tạo 4 bộ ảnh trang.

  clean : ảnh sạch (đối chứng: tách lỗi do OCR khỏi lỗi do ảnh xấu)
  scan  : scan nghiêng 2-5 độ, xám, nhiễu nhẹ, JPEG
  noise : thẳng nhưng mờ, nhiễu mạnh, bạc màu, JPEG nén mạnh
  photo : giả ảnh chụp điện thoại: méo phối cảnh, xoay nhẹ, sáng không đều, mờ, JPEG
"""
import csv
import zlib

import cv2
import numpy as np
import pymupdf

from common import DIRTY_DIR, PDF_DIR, VARIANTS, check_root, kept_pages, list_cvs, skipped_pages

DPI = 200


def add_noise(img, sigma, rng):
    """Nhiễu độ sáng (như nhau ở 3 kênh màu)."""
    n = np.zeros(img.shape[:2], np.int16)
    cv2.setRNGSeed(int(rng.integers(1 << 30)))
    cv2.randn(n, 0, sigma)
    return cv2.add(img, cv2.merge([n] * 3), dtype=cv2.CV_8U)


def warp(img, H, size, border):
    return cv2.warpPerspective(img, H, size, flags=cv2.INTER_LINEAR,
                               borderMode=cv2.BORDER_CONSTANT, borderValue=border)


def rotation(w, h, deg):
    """Ma trận xoay quanh tâm, nới khung để không mất góc trang."""
    M = cv2.getRotationMatrix2D((w / 2, h / 2), deg, 1.0)
    c, s = abs(M[0, 0]), abs(M[0, 1])
    W, H = int(h * s + w * c), int(h * c + w * s)
    M[0, 2] += (W - w) / 2
    M[1, 2] += (H - h) / 2
    return np.vstack([M, [0, 0, 1]]), (W, H)


def make_clean(img, rng):
    return img, 95, {}


def make_scan(img, rng):
    deg = float(rng.uniform(2, 5) * rng.choice([-1, 1]))
    sigma = float(rng.uniform(6, 12))
    h, w = img.shape[:2]
    M, size = rotation(w, h, deg)
    img = warp(img, M, size, (235, 235, 235))
    img = cv2.cvtColor(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
    img = add_noise(cv2.GaussianBlur(img, (0, 0), 0.7), sigma, rng)
    return img, 60, {"deg": deg, "sigma": sigma, "blur": 0.7, "H": M}


def make_noise(img, rng):
    sigma, blur = float(rng.uniform(18, 30)), float(rng.uniform(1.0, 1.6))
    img = cv2.convertScaleAbs(img, alpha=0.65, beta=70)  # bạc màu
    img = add_noise(cv2.GaussianBlur(img, (0, 0), blur), sigma, rng)
    return img, 35, {"sigma": sigma, "blur": blur}


def make_photo(img, rng):
    h, w = img.shape[:2]
    deg, sigma, blur = float(rng.uniform(-4, 4)), float(rng.uniform(5, 10)), float(rng.uniform(0.8, 1.3))
    m = int(0.08 * w)                                    # lề mặt bàn quanh tờ giấy
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = src + m + np.float32(rng.uniform(-0.05, 0.05, (4, 2)) * w)
    P = cv2.getPerspectiveTransform(src, dst)
    R, size = rotation(w + 2 * m, h + 2 * m, deg)
    desk = tuple(int(v) for v in rng.integers(50, 120, 3))
    img = warp(img, R @ P, size, desk)
    # ánh sáng: tối dần theo một hướng ngẫu nhiên
    W, H = size
    a = rng.uniform(0, 2 * np.pi)
    yy, xx = np.mgrid[0:64, 0:64].astype(np.float32) / 63 - 0.5
    light = 0.80 + 0.35 * (xx * np.cos(a) + yy * np.sin(a))
    light = cv2.resize(np.clip(light * 255, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_CUBIC)
    img = cv2.multiply(img, cv2.merge([light] * 3), scale=1 / 255)
    img = add_noise(cv2.GaussianBlur(img, (0, 0), blur), sigma, rng)
    return img, 60, {"deg": deg, "sigma": sigma, "blur": blur, "H": R @ P}


MAKERS = {"clean": make_clean, "scan": make_scan, "noise": make_noise, "photo": make_photo}


def main():
    check_root()
    skip = skipped_pages()
    rows = []
    for v in VARIANTS:
        (DIRTY_DIR / v).mkdir(parents=True, exist_ok=True)
    for cv_id in list_cvs():
        doc = pymupdf.open(PDF_DIR / f"{cv_id}.pdf")
        for i in kept_pages(doc, cv_id, skip):
            pix = doc[i].get_pixmap(dpi=DPI, colorspace=pymupdf.csRGB, alpha=False)
            img = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3)
            img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
            for v in VARIANTS:
                name = f"{cv_id}_p{i + 1}"
                rng = np.random.default_rng(zlib.crc32(f"{v}/{name}".encode()))
                out, q, par = MAKERS[v](img, rng)
                par.pop("H", None)  # phép biến đổi hình học, chỉ oracle_dirty.py cần
                if not cv2.imwrite(str(DIRTY_DIR / v / f"{name}.jpg"), out, [cv2.IMWRITE_JPEG_QUALITY, q]):
                    raise SystemExit("Không ghi được ảnh")
                rows.append({"variant": v, "page": name, "jpeg": q, **{k: round(x, 2) for k, x in par.items()}})
    with open(DIRTY_DIR / "params.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["variant", "page", "jpeg", "deg", "sigma", "blur"])
        w.writeheader()
        w.writerows(rows)
    print(f"Xong: {len(rows)} ảnh ({len(rows) // len(VARIANTS)} trang x {len(VARIANTS)} bộ) -> {DIRTY_DIR}")


if __name__ == "__main__":
    main()
