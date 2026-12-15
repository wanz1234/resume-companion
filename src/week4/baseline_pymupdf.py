"""Cách (B): PyMuPDF đọc chữ cả trang + tách mục bằng LUẬT TIÊU ĐỀ.
"""
import re
import unicodedata

import pymupdf

from common import (CLASSES, PDF_DIR, PYMUPDF_DIR, check_root, kept_pages, list_cvs,
                    save_json, skipped_pages)

HEADINGS = [
    ("contact_info", ["contact", "contacts", "contact info", "contact information",
                      "personal info", "personal information", "personal profile",
                      "personal details", "thông tin cá nhân", "liên hệ"]),
    ("summary", ["summary", "professional summary", "objective", "career objective",
                 "carrer objective", "about me", "about", "profile", "professional profile",
                 "giới thiệu", "mục tiêu", "mục tiêu nghề nghiệp"]),
    ("education", ["education", "degrees", "academic details", "academic background",
                   "academics", "qualifications", "học vấn", "trình độ học vấn"]),
    ("experience", ["experience", "work experience", "professional experience",
                    "employment history", "employment", "work history", "industrial training",
                    "internship", "internships", "teaching experience",
                    "kinh nghiệm", "kinh nghiệm làm việc"]),
    ("skills", ["skills", "technical skills", "programming", "tools", "soft skills",
                "strengths & skills", "strengths and skills", "key skills", "core skills",
                "competencies", "expertise", "kỹ năng"]),
    ("projects", ["projects", "technical projects", "academic projects", "personal projects",
                  "portfolio", "dự án"]),
    ("certs_awards", ["certifications", "certification", "certificates", "awards", "honors",
                      "honours", "honors & awards", "honors and awards", "awards & honors",
                      "courses", "training", "certificates & prizes", "most proud of",
                      "achievements", "scholarships", "chứng chỉ", "giải thưởng"]),
    ("publications", ["publications", "research publications", "talks",
                      "academic peer reviews", "papers", "conference papers",
                      "selected publications"]),
    ("other", ["languages", "language", "interests", "hobbies", "extracurricular",
               "extra curricular activities", "extracurricular activities", "activities",
               "memberships", "references", "strengths", "life philosophy", "volunteer",
               "volunteering", "leadership", "sở thích", "ngoại ngữ", "hoạt động"]),
]


def norm(line):
    s = unicodedata.normalize("NFC", line).lower().strip()
    s = re.sub(r"[^\w&\s]", " ", s)          # bỏ dấu câu, giữ '&'
    return re.sub(r"\s+", " ", s).strip()


def heading_class(line):
    s = norm(line)
    if not s or len(s.split()) > 5 or len(s) > 45:
        return None
    for cls, keys in HEADINGS:
        for k in keys:
            if s == k:
                return cls
    for cls, keys in HEADINGS:
        for k in keys:
            if len(k) >= 5 and s.startswith(k + " ") and len(s.split()) <= 4:
                return cls
    return None


def split_sections(text):
    out = {c: [] for c in CLASSES}
    current = "contact_info"
    for line in text.splitlines():
        if not line.strip():
            continue
        cls = heading_class(line)
        if cls:
            current = cls
        out[current].append(line.strip())
    return {c: " ".join(v) for c, v in out.items()}


def main():
    check_root()
    skip = skipped_pages()
    n = 0
    for cv_id in list_cvs():
        doc = pymupdf.open(PDF_DIR / f"{cv_id}.pdf")
        text = "\n".join(doc[i].get_text("text") for i in kept_pages(doc, cv_id, skip))
        save_json(PYMUPDF_DIR / f"{cv_id}.json", split_sections(text))
        n += 1
    print(f"Xong: {n} CV -> {PYMUPDF_DIR}")


if __name__ == "__main__":
    main()
