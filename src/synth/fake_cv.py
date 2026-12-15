"""Sinh nội dung CV giả bằng Faker.
"""
import random

from faker import Faker

# Tiêu đề thường gặp cho từng class (lấy từ labeling_guide_v1, mục 2)
TITLES = {
    "summary": ["Summary", "Objective", "About Me", "Profile", "Career Objective"],
    "education": ["Education", "Academic Background", "Degrees", "Academic Details"],
    "experience": ["Experience", "Work Experience", "Employment History", "Professional Experience"],
    "skills": ["Skills", "Technical Skills", "Tools", "Core Competencies"],
    "projects": ["Projects", "Technical Projects", "Selected Projects"],
    "certs_awards": ["Certifications", "Awards", "Honors & Awards", "Certificates", "Achievements"],
    "publications": ["Publications", "Research Publications", "Selected Papers"],
    "other": ["Languages", "Interests", "Hobbies", "Activities", "References"],
}

SKILLS = ["Python", "C", "C++", "Java", "SQL", "Git", "Docker", "Linux", "PyTorch",
          "TensorFlow", "OpenCV", "Pandas", "NumPy", "Excel", "Figma", "React",
          "Node.js", "AWS", "Communication", "Teamwork", "Leadership", "Scrum"]
DEGREES = ["B.Sc. in Computer Science", "B.Eng. in Software Engineering",
           "M.Sc. in Data Science", "B.A. in Economics", "M.Sc. in Electrical Engineering",
           "B.Sc. in Mathematics", "Ph.D. in Computer Vision"]
CERTS = ["AWS Certified Cloud Practitioner", "IELTS 7.5", "TOEIC 850",
         "Google Data Analytics Certificate", "Dean's List", "First Prize, Hackathon",
         "Deep Learning Specialization", "Scholarship for Excellent Students"]
VENUES = ["Proc. CVPR", "Proc. ICCV", "IEEE Access", "Pattern Recognition Letters",
          "Proc. ICDAR", "Journal of Imaging", "Proc. NeurIPS Workshop"]
OTHER_ITEMS = {
    "Languages": ["English (fluent)", "Vietnamese (native)", "French (basic)",
                  "Japanese (N3)", "German (A2)"],
    "Interests": ["Chess", "Running", "Photography", "Reading", "Hiking", "Music"],
    "Hobbies": ["Cooking", "Football", "Drawing", "Travel", "Badminton"],
    "Activities": ["Volunteer, Green Campus Club", "Member, IT Student Union",
                   "Mentor, Coding for Kids", "Organizer, Tech Talk Series"],
    "References": ["Available upon request"],
}


def _years(rng):
    start = rng.randint(2012, 2023)
    end = start + rng.randint(1, 4)
    return f"{start} – {'Present' if end > 2026 else end}"


def _entries(fake, rng, n, kind, rich=0):
    out = []
    for _ in range(n):
        if kind == "education":
            head, sub = rng.choice(DEGREES), f"{fake.city()} University"
            bullets = [f"GPA: {rng.uniform(2.8, 4.0):.2f}/4.0"] if rng.random() < 0.6 else []
        elif kind == "experience":
            head, sub = fake.job(), fake.company()
            bullets = [fake.sentence(nb_words=rng.randint(8, 16)) for _ in range(rng.randint(1 + rich // 2, 3 + rich))]
        else:  # projects
            head = fake.catch_phrase().title()
            sub = ", ".join(rng.sample(SKILLS, 3))
            bullets = [fake.sentence(nb_words=rng.randint(8, 14)) for _ in range(rng.randint(1 + rich // 2, 2 + rich))]
        out.append({"head": head, "sub": sub, "date": _years(rng), "bullets": bullets})
    return out


def make_section(cls, fake, rng, rich=0):
    """rich = độ "dày" nội dung (0 = như N2). generate.py tăng rich khi trang còn trống nhiều."""
    title = rng.choice(TITLES[cls])
    if cls == "summary":
        return {"cls": cls, "title": title, "kind": "para",
                "items": [fake.paragraph(nb_sentences=rng.randint(2, 4 + rich))]}
    if cls in ("education", "experience", "projects"):
        n = {"education": (1, 2), "experience": (1, 3), "projects": (1, 2)}[cls]
        cap = {"education": 3, "experience": 5, "projects": 4}[cls]  # CV thật hiếm khi nhiều hơn
        k = min(cap, rng.randint(n[0] + rich // 2, n[1] + rich))
        return {"cls": cls, "title": title, "kind": "entries",
                "items": _entries(fake, rng, k, cls, rich)}
    if cls == "skills":
        return {"cls": cls, "title": title, "kind": "tags",
                "items": rng.sample(SKILLS, min(len(SKILLS), rng.randint(5 + rich, 10 + 2 * rich)))}
    if cls == "certs_awards":
        return {"cls": cls, "title": title, "kind": "list",
                "items": [f"{c} ({rng.randint(2015, 2026)})" for c in rng.sample(CERTS, min(len(CERTS), rng.randint(2 + rich // 2, 4 + rich)))]}
    if cls == "publications":
        items = []
        for _ in range(rng.randint(1 + rich // 2, 3 + rich)):
            authors = ", ".join(fake.name() for _ in range(rng.randint(1, 3)))
            items.append(f"{authors}. “{fake.sentence(nb_words=rng.randint(5, 9))[:-1]}.” "
                         f"{rng.choice(VENUES)}, {rng.randint(2016, 2026)}.")
        return {"cls": cls, "title": title, "kind": "list", "items": items}
    # other: tiêu đề quyết định nội dung
    pool = OTHER_ITEMS[title]
    return {"cls": cls, "title": title, "kind": "tags" if title != "References" else "para",
            "items": rng.sample(pool, min(len(pool), rng.randint(2, 4))) if title != "References" else pool}


def make_cv(seed, rich=0, rich_only=None):
    """Sinh 1 CV. Cùng seed (và rich) -> cùng nội dung (tái lập được).
    rich_only: nếu có, chỉ các class trong danh sách này được tăng độ dày (vd cột chính của t2)."""
    rng = random.Random(seed)
    fake = Faker("en_US")
    fake.seed_instance(seed)

    contact = {
        "name": fake.name(),
        "role": fake.job() if rng.random() < 0.7 else "",
        "email": fake.email(),
        "phone": fake.phone_number(),
        "address": f"{fake.city()}, {fake.country()}",
        "link": f"github.com/{fake.user_name()}" if rng.random() < 0.7 else "",
    }

    # Mục bắt buộc + mục tùy chọn (xác suất xuất hiện là đề xuất, chỉnh được)
    classes = ["education", "experience", "skills"]
    for cls, p in [("summary", 0.7), ("projects", 0.6), ("certs_awards", 0.5),
                   ("publications", 0.3), ("other", 0.6)]:
        if rng.random() < p:
            classes.append(cls)
    rng.shuffle(classes)
    # summary thường đứng đầu: 80% đưa lên đầu
    if "summary" in classes and rng.random() < 0.8:
        classes.remove("summary")
        classes.insert(0, "summary")

    sections = [make_section(c, fake, rng, rich if rich_only is None or c in rich_only else 0)
                for c in classes]
    return {"seed": seed, "contact": contact, "sections": sections}


if __name__ == "__main__":
    import json
    print(json.dumps(make_cv(1), indent=2, ensure_ascii=False)[:1500])
