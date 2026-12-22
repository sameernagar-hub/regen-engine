"""The ats-resume-builder skill's ATS check (12-22, user), run on every resume the engine builds.

Same rules as the skill's scripts/ats_check.py, read with pypdf so the image needs no poppler or LibreOffice:
one page, under 1 MB, author set, no images, fonts embedded with Unicode maps, no odd symbols or ligatures, name on
line 1, contact fields at the top, standard headings, one date format, roles as "Company — Title", plain bullets.

  check(pdf, name) -> [problem, ...]   ([] = ATS-safe)
"""
import os
import re

STANDARD = {"SUMMARY", "EXPERIENCE", "PROJECTS", "TECHNICAL SKILLS", "EDUCATION", "CERTIFICATIONS", "PUBLICATIONS", "LEADERSHIP", "AWARDS"}
ALLOWED = set("•–—’‘“”…é")
_MON = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \d{4}"
CONTACT = {"email": r"[\w.+-]+@[\w-]+\.\w+", "phone": r"\+?1?\s?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}",
           "LinkedIn URL": r"linkedin\.com/in/[\w-]+", "city, ST": r"\b[A-Z][a-z]+(?: [A-Z][a-z]+)*, [A-Z]{2}\b"}


def _fonts_ok(page):
    bad = []
    for f in (page.get("/Resources", {}).get("/Font", {}) or {}).values():
        f = f.get_object()
        desc = (f["/DescendantFonts"][0].get_object() if "/DescendantFonts" in f else f).get("/FontDescriptor")
        desc = desc.get_object() if desc is not None else {}
        if "/ToUnicode" not in f or not any(k in desc for k in ("/FontFile", "/FontFile2", "/FontFile3")):
            bad.append(str(f.get("/BaseFont")))
    return bad


def check(pdf, name, contact="", min_bullets=10):
    """`contact`: the bank's contact line; a LinkedIn URL is demanded only when that line has one to show."""
    from pypdf import PdfReader
    r = PdfReader(pdf)
    text = "\n".join(p.extract_text() or "" for p in r.pages)
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    out = []
    if len(r.pages) != 1:
        out.append(f"{len(r.pages)} pages")
    if os.path.getsize(pdf) >= 1_000_000:
        out.append("file over 1 MB")
    if name.lower() not in str((r.metadata or {}).get("/Author", "")).lower():
        out.append("PDF author is not the candidate")
    for p in r.pages:
        bad = _fonts_ok(p)
        if bad:
            out.append(f"fonts not embedded with a Unicode map: {bad}")
        xo = p.get("/Resources", {}).get("/XObject")
        if xo and any(x.get_object().get("/Subtype") == "/Image" for x in xo.get_object().values()):
            out.append("image on the page")
    odd = sorted({c for c in text if ord(c) > 126 and c not in ALLOWED})
    if odd:
        out.append(f"unusual symbols {odd}")
    if not lines or lines[0].upper() != name.upper():
        out.append("name is not the first line")
    top = " ".join(lines[:4])
    out += [f"contact {k} missing at the top" for k, rx in CONTACT.items()
            if not re.search(rx, top) and (k == "email" or not contact or re.search(rx, contact))]
    heads = [x for x in lines[1:] if re.fullmatch(r"[A-Z&/ ]{7,}", x)]  # no comma: a keyword list is not a heading
    out += [f"non-standard heading {h!r}" for h in heads if h not in STANDARD]
    out += [f"no {h} section" for h in ("SUMMARY", "EXPERIENCE", "TECHNICAL SKILLS", "EDUCATION") if h not in heads]
    ranges = re.findall(r"\b([A-Z][a-z]{2,8}\.? \d{4}) ?[–-] ?([A-Z][a-z]{2,8}\.? \d{4}|Present)\b", text)
    bad = [f"{a} – {b}" for a, b in ranges if not re.fullmatch(_MON, a) or not (b == "Present" or re.fullmatch(_MON, b))]
    if not ranges or bad:
        out.append(f"dates not 'Mon YYYY – Mon YYYY': {bad}")
    exp = text.split("EXPERIENCE", 1)[-1].split("PROJECTS")[0].split("TECHNICAL SKILLS")[0]
    if not [x for x in exp.splitlines() if "—" in x and not x.strip().startswith("•")]:
        out.append("no 'Company — Title' role line")
    if text.count("•") < min_bullets:
        out.append(f"fewer than {min_bullets} plain bullets")
    return out
