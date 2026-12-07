"""Truthful resume tailoring.

Every bullet comes from the Fact Bank (profile/fact_bank.json). A job spec can only pick and
order fact ids, set the headline and summary, and order skills. validate() rejects any spec that
references a fact, role, project or skill that is not in the bank, so nothing can be invented.

Usage: python -m engine tailor workspace/specs/acme.json   -> workspace/out/<file>.pdf
"""
import json, re, sys, os
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable

from engine.config import WORKSPACE, profile_file

# 12-06 (user): Jake's Resume layout (overleaf.com/latex/templates/jakes-resume) and ATS-safe text. The built-in
# Helvetica wrote every bullet as byte 0x7F, which text extractors (pypdf, ATS parsers) read as a control character.
# Embedded TrueType fonts carry a ToUnicode map, so every glyph extracts as the character it shows. Body: Computer
# Modern (KaTeX_Main, MIT, fonts/README.md), the face of Jake's template. Bullets: ReportLab's bundled Vera (CM has no •).
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")


def _register_fonts():
    from reportlab.lib.fonts import addMapping
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    faces = {"CM": "cmr.ttf", "CM-Bold": "cmb.ttf", "CM-Italic": "cmi.ttf", "CM-BoldItalic": "cmbi.ttf"}
    for name, f in faces.items():
        pdfmetrics.registerFont(TTFont(name, os.path.join(FONT_DIR, f)))
    pdfmetrics.registerFont(TTFont("Vera", "Vera.ttf"))  # ships inside reportlab/fonts
    for (b, i), name in {(0, 0): "CM", (1, 0): "CM-Bold", (0, 1): "CM-Italic", (1, 1): "CM-BoldItalic"}.items():
        addMapping("CM", b, i, name)


_register_fonts()
NO_ITALIC = set("|$<>\\{}`")  # glyphs the CM italic face lacks: such text stays upright instead of printing a box

FACTS = ROLES = PROJECTS = SKILLS = EDU = CONTACT = None
VARIANTS = {}  # 11-05: fid -> one-line rewordings of that same fact, each leading with a different angle


OVERLAPS = []


def load_bank():
    global FACTS, ROLES, PROJECTS, SKILLS, EDU, CONTACT, OVERLAPS, VARIANTS, ROLE_PREFIX
    if FACTS is None:
        fb = json.load(open(os.environ.get("REGEN_FACTS", profile_file("fact_bank.json")), encoding="utf-8"))
        FACTS, ROLES, PROJECTS, SKILLS, EDU, CONTACT = fb["facts"], fb["roles"], fb["projects"], fb["skills"], fb["education"], fb["contact"]
        OVERLAPS = fb.get("_overlaps", [])
        VARIANTS = fb.get("variants", {})
        ROLE_PREFIX = fb.get("role_prefix", {})
        AWARDS[:] = fb.get("awards", [])
        PUBS[:] = fb.get("publications", [])


ROLE_PREFIX = {}
AWARDS, PUBS = [], []


def texts(fid):
    """Every wording the bank holds for one fact: index 0 is the fact itself, then its variants."""
    return [FACTS[fid]] + list(VARIANTS.get(fid, []))


def width(text, size):
    """Printed width in points of a bullet's text (bold runs measured in bold)."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    w, bold = 0.0, False
    for part in re.split(r"(</?b>)", text):
        if part in ("<b>", "</b>"):
            bold = part == "<b>"
            continue
        w += stringWidth(html_unescape(re.sub(r"<[^>]+>", "", part)), "CM-Bold" if bold else "CM", size)
    return w


def html_unescape(t):
    import html
    return html.unescape(t)


LINE_W = 8.5 * 72 - 2 * 0.45 * 72 - 11 - 2  # page width - margins - bullet indent - safety


def pick_text(spec, fid, size):
    """The first wording in the spec's JD-ranked order that fits on one printed line; else the narrowest one."""
    opts = texts(fid)
    order = [i for i in spec.get("fact_pick", {}).get(fid, []) if i < len(opts)] or list(range(len(opts)))
    for i in order:
        if width(opts[i], size) <= LINE_W:
            return opts[i]
    WRAPPED.append(fid)
    return min(opts, key=lambda t: width(t, size))


WRAPPED = []


# Same skill, other spellings a JD (and its ATS keyword scan) may use. A skills line may show "Canonical (Alias)" only
# for a canonical term already on that line, so the wording follows the JD without adding anything new.
ALIASES = {
    "PostgreSQL": ["Postgres"], "JavaScript": ["ECMAScript"], "Node.js": ["NodeJS"], "Kubernetes": ["K8s"],
    "Go": ["Golang"], "REST APIs": ["RESTful APIs", "RESTful"], "React": ["React.js", "ReactJS"],
    "Spring Boot 3": ["Spring Boot", "Spring"], "LLMs": ["large language models"], "CI/CD": ["continuous integration"],
    "RAG": ["retrieval-augmented generation", "retrieval augmented generation"], "Kafka": ["Apache Kafka"],
    "microservices": ["microservice architecture", "service-oriented architecture"],
    "AWS": ["Amazon Web Services"], "embeddings and vector search": ["vector databases", "semantic search"],
}


def _term(t):
    return r"(?<![A-Za-z0-9])" + re.escape(t) + r"(?![A-Za-z0-9])"


def jd_spelling(line, jd):
    """Skills line with the JD's spelling added next to each canonical term it names differently."""
    low = " ".join(re.sub(r"<[^>]+>", " ", jd or "").split()).lower()
    for canon, alts in ALIASES.items():
        if not re.search(_term(canon), line) or re.search(_term(canon.lower()), low):
            continue
        hit = next((a for a in alts if not re.search(_term(a.lower()), canon.lower()) and re.search(_term(a.lower()), low)), None)
        if hit:
            line = re.sub(_term(canon), f"{canon} ({hit})", line, count=1)
    return line


def strip_aliases(line):
    for canon, alts in ALIASES.items():
        for a in alts:
            line = line.replace(f"{canon} ({a})", canon)
    return line


def validate(spec):
    """Truthfulness gate: a spec may only reference entries that exist in the Fact Bank."""
    load_bank()
    from engine.tailoring.compose import same_items  # v0.9: a line may be reordered for the JD, never changed
    bad = [f"skill_text:{k}" for k, v in spec.get("skill_text", {}).items() if k not in SKILLS or not same_items(strip_aliases(v), SKILLS[k][1])]
    bad += [f"role:{r}" for r, _ in spec["roles"] if r not in ROLES]
    bad += [f"fact:{f}" for _, fids in spec["roles"] for f in fids if f not in FACTS]
    bad += [f"fact_pick:{f}" for f, ix in spec.get("fact_pick", {}).items() if f not in FACTS or any(i >= len(texts(f)) for i in ix)]
    bad += [f"project:{p}" for p in spec.get("projects", []) if p not in PROJECTS]
    bad += [f"skill:{k}" for k in spec["skills"] if k not in SKILLS]
    if bad:
        raise SystemExit("spec references entries not in the Fact Bank: " + ", ".join(bad))

S = lambda n, **k: ParagraphStyle(n, fontName=k.pop("f", "CM"), fontSize=k.pop("s", 9.0), leading=k.pop("l", 10.6), **k)
NAME = S("n", f="CM-Bold", s=21, l=24, alignment=TA_CENTER)
CON = S("c", s=9.2, l=11, alignment=TA_CENTER, spaceAfter=1)
SEC = S("sec", s=11.5, l=13, spaceBefore=4)
# 11-05 (user): every line used, text justified so both edges align. Size-dependent styles are set by _styles().
SIZES = [(12.0, 10.2), (11.7, 9.9), (11.4, 9.6), (11.0, 9.3), (10.7, 9.1), (10.4, 8.9), (10.2, 8.8), (10.0, 8.7),
         (9.8, 8.6), (9.6, 8.5), (9.4, 8.4), (9.2, 8.3), (9.0, 8.2), (8.8, 8.1)]


def _styles(lead, size):
    global BUL, SK, L, R, LI, RI
    BUL = S("bul", s=size, l=lead, leftIndent=11, bulletIndent=2, bulletFontName="Vera", bulletFontSize=size * 0.8,
            spaceAfter=0.3, alignment=TA_JUSTIFY)
    SK = S("sk", s=size, l=lead, leftIndent=2, spaceAfter=0.3)                # skills: plain lines, as in Jake's
    L = S("l", f="CM-Bold", s=size + 0.6, l=lead + 0.4)
    R = S("r", s=size + 0.2, l=lead + 0.4, alignment=2)
    LI = S("li", s=size, l=lead)
    RI = S("ri", s=size, l=lead, alignment=2)


_styles(*SIZES[5])


def ital(t):
    return f"<i>{t}</i>" if t and not (set(t) & NO_ITALIC) else (t or "")


def smallcaps(t, size):
    """Jake's \\scshape: capitals full size, the rest as smaller capitals. One run per word, so text extracts whole."""
    small = round(size * 0.8, 1)
    return " ".join(w[:1].upper() + (f'<font size="{small}">{w[1:].upper()}</font>' if w[1:] else "") for w in t.split())


def contact_line(line):
    """ATS reads text, not link targets: a link shown as a bare word ("LinkedIn") prints its URL instead."""
    def show(m):
        href, text = m.group(1), m.group(2)
        if "." not in text:
            text = re.sub(r"^https?://(www\.)?", "", href).rstrip("/")
        return f'<link href="{href}">{text}</link>'
    return re.sub(r'<link href="([^"]+)">(.*?)</link>', show, line)


def entry(tl, tr, bl="", br=""):
    """Jake's \\resumeSubheading: bold left / right on line 1, italic left / right on line 2."""
    rows = [[Paragraph(tl, L), Paragraph(tr or "", R)]]
    if bl or br:
        rows.append([Paragraph(ital(bl), LI), Paragraph(ital(br), RI)])
    t = Table(rows, colWidths=[5.55 * inch, 7.6 * inch - 12 - 5.55 * inch], hAlign="LEFT")  # frame = 7.6in - 2x6pt pad
    t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                           ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0.3),
                           ("TOPPADDING", (0, 0), (-1, 0), 2)]))
    return t


def row(left, right):
    return entry(left, right)


def section(story, title):
    story += [Paragraph(smallcaps(title.title(), SEC.fontSize), SEC),
              HRFlowable(width="100%", thickness=0.5, spaceBefore=0.5, spaceAfter=2)]


def _edu(e):
    """"M.S. CS -- School, City | GPA 3.70/4.00" -> (school, degree, GPA)."""
    deg, _, rest = e.partition(" -- ")
    if not rest:
        return e, "", ""
    school, _, gpa = rest.partition(" | ")
    return school, deg, gpa


def _project(n):
    """"Name -- what it is | link" -> "<b>Name</b> | <i>what it is | link</i>" as in Jake's \\resumeProjectHeading."""
    name, _, rest = n.partition(" -- ")
    return f"<b>{name}</b>" + (f" | {ital(rest)}" if rest else "")


SHOW_SUMMARY = False  # 12-06: Jake's template has no headline or summary; True puts them back under the contact line


def build(spec):
    load_bank()
    WRAPPED.clear()
    os.makedirs(os.path.join(WORKSPACE, "out"), exist_ok=True)
    out = os.path.join(WORKSPACE, "out", spec["file"])
    st = [Paragraph(smallcaps(CONTACT["name"].title(), NAME.fontSize), NAME), Paragraph(contact_line(CONTACT["line"]), CON)]
    if SHOW_SUMMARY:
        st.append(Paragraph(f"<b>{spec['headline']}</b>", CON))
        section(st, "Summary"); st.append(Paragraph(spec["summary"], SK))
    # Jake's order: Education, Experience, Projects, Technical Skills
    section(st, "Education")
    for e, d in EDU:
        school, deg, gpa = _edu(e)
        st.append(entry(f"<b>{school}</b>", d, deg, gpa))
    # 11-12: the bank always held awards + publications, but no resume printed them (the hand-written ones did)
    if AWARDS:
        st.append(Paragraph("<b>Awards:</b> " + "; ".join(AWARDS), SK))
    if PUBS:
        st.append(Paragraph(f"<b>Publications ({len(PUBS)}):</b> " + "; ".join(PUBS), SK))
    section(st, "Experience")
    for rk, fids in spec["roles"]:
        c, t, loc, d = ROLES[rk]
        st.append(entry(f"<b>{t}</b>", d, c, loc))
        st += [Paragraph(pick_text(spec, f, BUL.fontSize), BUL, bulletText="•") for f in fids]
    if spec.get("projects"):
        section(st, spec.get("projects_title", "PROJECTS"))
        for pk in spec["projects"]:
            n, d, bs = PROJECTS[pk]
            st.append(entry(_project(n), d or "")); st += [Paragraph(b, BUL, bulletText="•") for b in bs]
    section(st, "Technical Skills")
    st += [Paragraph(f"<b>{SKILLS[k][0]}:</b> {spec.get('skill_text', {}).get(k, SKILLS[k][1])}", SK)
           for k in spec["skills"]]
    # 11-05: the posting's remaining keywords (keywords.py; logged per job). 11-09: printed only while the flag is on,
    # so a spec saved with the line (a retry rebuilding its PDF) cannot put unvalidated text on the page when it is off.
    from engine.tailoring import keywords
    if spec.get("jd_keywords") and keywords.enabled(spec.get("url")):  # 11-10: the A/B arm, when it is on
        st.append(Paragraph("<b>Role Keywords:</b> " + ", ".join(spec["jd_keywords"]), SK))
    SimpleDocTemplate(out, pagesize=letter, leftMargin=0.45 * inch, rightMargin=0.45 * inch,
                      topMargin=0.35 * inch, bottomMargin=0.3 * inch,
                      title=CONTACT["name"].title() + " Resume", author=CONTACT["name"].title()).build(st)
    return out

def _pages(spec, lead, size):
    from pypdf import PdfReader
    _styles(lead, size)
    return len(PdfReader(build(spec)).pages)


def _grow(spec):
    """Next spec with one more Fact Bank entry from the ranked reserve (spec["_more"]): roles round-robin, then a
    project. None when the reserve is empty. Only bank ids are added, so validate() still holds."""
    more = spec.get("_more") or {}
    jd_score = spec.get("_score") or {}
    roles = [[rk, list(f)] for rk, f in spec["roles"]]
    used = {f for _, fids in roles for f in fids}
    projs = list(spec.get("projects") or [])

    def add_fact(relevant_only):
        best = None
        for i, (rk, fids) in enumerate(roles):
            nxt = next((f for f in more.get(rk, []) if f not in used and (not relevant_only or jd_score.get(f, 1) > 0)), None)
            if nxt and (best is None or len(fids) < len(roles[best[0]][1])):
                best = (i, nxt)
        if best:
            roles[best[0]][1].append(best[1])
            return dict(spec, roles=roles)
    # 11-12: bullets that answer the JD first, then projects, and only then bullets with no JD term (a firmware
    # bullet on a backend posting was filling the page ahead of the thesis)
    grown = add_fact(True)
    if grown:
        return grown
    nxt = next((p for p in more.get("_projects", []) if p not in projs), None)
    if nxt:
        return dict(spec, projects=projs + [nxt])
    return add_fact(False)


def fit(spec):
    """One page, as full as possible (11-05): grow the spec with ranked reserve bullets while it fits at the
    largest readable size, then shrink type a step at a time if it overflows."""
    validate(spec)
    lead, size = SIZES[0]
    cur = spec
    target = SIZES[-2]  # fill to this size; the very smallest step stays as overflow room
    if _pages(cur, *target) == 1:
        for _ in range(40):  # fill: keep adding while one page holds at the target size
            nxt = _grow(cur)
            if nxt is None or _pages(nxt, *target) > 1:
                break
            cur = nxt
    # then the largest type that fits, preferring one where no bullet wraps (12-06: CM's bigger sizes wrapped most)
    fits = []
    for lead, size in SIZES:
        if _pages(cur, lead, size) == 1:
            fits.append((not WRAPPED, (lead, size)))
            if not WRAPPED:
                break
    for lead, size in [ls for ok, ls in fits if ok] or [ls for _, ls in fits[:1]]:
        _styles(lead, size)
        spec.update(roles=cur["roles"], projects=cur.get("projects", []))
        out = build(cur)
        spec["_qa"] = qa(out, cur, size)
        return out
    if len(cur.get("projects") or []) > 1:
        return fit(dict(cur, projects=cur["projects"][:-1], _more={}))
    raise SystemExit("still 2 pages: drop a bullet from the spec")


def fill_ratio(pdf):
    """How far down the page the text reaches (1.0 = the bottom margin)."""
    from pypdf import PdfReader
    page = PdfReader(pdf).pages[0]
    ys = []
    page.extract_text(visitor_text=lambda t, cm, tm, fd, fs: ys.append(tm[5] * cm[3] + cm[5]) if t.strip() else None)
    h = float(page.mediabox.height)
    top, bottom = h - 0.35 * 72, 0.3 * 72
    return round((top - min(ys)) / (top - bottom), 3) if ys else 0.0


def qa(pdf, spec, size):
    """Self-test of one built resume (11-05): one page, bullets on one line, page filled, no repeated fact."""
    from pypdf import PdfReader
    fids = [f for _, fs in spec["roles"] for f in fs]
    return {"pages": len(PdfReader(pdf).pages), "size": size, "bullets": len(fids), "wrapped": list(WRAPPED),
            "fill": fill_ratio(pdf), "duplicates": len(fids) - len(set(fids)),
            "picks": {f: texts(f).index(pick_text(spec, f, size)) for f in fids}, "ats": ats_check(pdf)}


ATS_SECTIONS = ("EDUCATION", "EXPERIENCE", "TECHNICAL SKILLS")


def ats_check(pdf):
    """What a parser reads back (12-06): no control or replacement characters, every section heading whole, the
    contact details as text. [] means clean; else the problems found."""
    from pypdf import PdfReader
    text = "\n".join(p.extract_text() or "" for p in PdfReader(pdf).pages)
    bad = sorted({f"U+{ord(c):04X}" for c in text if (ord(c) < 32 and c not in "\n\t") or 0x7F <= ord(c) < 0xA0
                  or c == "�" or 0xE000 <= ord(c) <= 0xF8FF})
    probs = [f"bad chars {bad}"] if bad else []
    probs += [f"heading {h!r} not read whole" for h in ATS_SECTIONS if h not in text.upper()]
    plain = re.sub(r"<[^>]+>", "", contact_line(CONTACT["line"]))
    probs += [f"contact {p.strip()!r} missing" for p in plain.split("|") if p.strip() and p.strip() not in text]
    return probs


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    print(fit(json.load(open(argv[0]))))


if __name__ == "__main__":
    main()
