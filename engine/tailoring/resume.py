"""Truthful resume tailoring. Strict rules: docs/RESUME_RULES.md (fit() refuses a resume that breaks one).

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
from engine.tailoring import ats_gate
from reportlab.pdfgen.canvas import Canvas

# 12-06 (user): the layout of the user's own resumes (the user's own docx-made resumes:
# python-docx, Carlito 9 pt, 0.25"/0.39" margins, ruled caps headings, "Company — Title" rows with italic dates right,
# bullets with bold keywords, skills as bullets, education last) with ATS-safe text. The built-in Helvetica wrote every
# bullet as byte 0x7F, read by text extractors (pypdf, ATS parsers) as a control character; embedded TrueType fonts carry
# a ToUnicode map, so every glyph extracts as the character it shows. The examples' 1-2 pt letter-spaced name and
# headings extracted as "S U M M A R Y", so spacing here stays under what still reads whole (CHAR_SPACE, ats_check).
# Body face: Carlito (SIL OFL) when fonts/Carlito-*.ttf is present, else Vera, which ships inside reportlab/fonts.
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
# 12-22 (user: the Carlito page "looks ai generated"): Liberation Serif (Times New Roman metrics, SIL OFL) leads.
FACES = {"Serif": tuple(f"LiberationSerif-{x}.ttf" for x in ("Regular", "Bold", "Italic", "BoldItalic")),
         "Carlito": ("Carlito-Regular.ttf", "Carlito-Bold.ttf", "Carlito-Italic.ttf", "Carlito-BoldItalic.ttf"),
         "Vera": ("Vera.ttf", "VeraBd.ttf", "VeraIt.ttf", "VeraBI.ttf")}


def _register_fonts():
    from reportlab.lib.fonts import addMapping
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    fam = next((k for k in ("Serif", "Carlito") if all(os.path.exists(os.path.join(FONT_DIR, f)) for f in FACES[k])), "Vera")
    files = FACES[fam] if fam == "Vera" else [os.path.join(FONT_DIR, f) for f in FACES[fam]]
    names = ("Body", "Body-Bold", "Body-Italic", "Body-BoldItalic")
    for name, f in zip(names, files):
        pdfmetrics.registerFont(TTFont(name, f))
    for (b, i), name in zip(((0, 0), (1, 0), (0, 1), (1, 1)), names):
        addMapping("Body", b, i, name)
    return fam


FAMILY = _register_fonts()


def typo(t):
    """The examples' typography: " -- " prints as an em dash, a date range's " - " as an en dash. Text is unchanged."""
    return (t or "").replace(" -- ", " — ")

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
        # 12-22: the ats-resume-builder skill's approved full-width lines, when the bank has them (all optional)
        SKILL_LINES.clear(); SKILL_LINES.update(fb.get("skill_lines", {}))
        SUMMARY_LINES.clear(); SUMMARY_LINES.update(fb.get("summary_lines", {}))
        EDU_LINES[:] = fb.get("edu_lines", [])
        for pk, lines in fb.get("project_lines", {}).items():
            if pk in PROJECTS:
                PROJECTS[pk] = [PROJECTS[pk][0], PROJECTS[pk][1], list(lines)]
        AWARDS[:] = fb.get("awards", [])
        PUBS[:] = fb.get("publications", [])


ROLE_PREFIX = {}
AWARDS, PUBS = [], []
SKILL_LINES, SUMMARY_LINES, EDU_LINES = {}, {}, []


# 12-22: bold follows the posting (the skill's rule: "bold the JD keywords and the metrics"), not a fixed phrase per bullet
EMPH = []       # the current posting's terms, longest first; empty = print the bank's own bold
MAX_BOLD = 3
_METRIC = re.compile(r"(?<![\w.])(?:\d[\d,.]*(?:%|\+|x\b)|0\.\d+)")


def term_rx(t):
    """A JD term as printed. Short all-letter terms ("go", "rest", "c") must carry a capital, so "the rest" or "go
    live" is never read as the technology. A plural s on either side still matches ("LLMs" / "LLM")."""
    base = t[:-1] if len(t) > 3 and t.endswith("s") and not t.endswith("ss") else t
    if len(t) <= 4 and t.isalpha():
        pat = "(?:" + "|".join(dict.fromkeys(map(re.escape, (base.upper(), base.capitalize(), base.upper()[:-1] + base[-1:])))) + ")"
    else:
        pat = "(?i:" + re.escape(base) + ")"
    return re.compile(r"(?<![A-Za-z0-9])" + pat + r"s?(?![A-Za-z0-9+#])")


def emph(text, size=None):
    """The same words with the posting's terms and the metrics in bold: at most MAX_BOLD runs, fewer if bold would push
    the line past its end. The bank's own bold stays when no JD term is in the text."""
    raw = re.sub(r"</?b>", "", text)
    spans = []
    for rx in EMPH + [_METRIC]:
        for m in rx.finditer(raw):
            if len(spans) < MAX_BOLD and not any(m.start() < e and s < m.end() for s, e in spans):
                spans.append(m.span())
                if rx is not _METRIC:
                    break
    if not EMPH or not any(rx.search(raw) for rx in EMPH):
        return text
    while True:
        out, at = "", 0
        for s, e in sorted(spans):
            out += raw[at:s] + "<b>" + raw[s:e] + "</b>"
            at = e
        out += raw[at:]
        if not size or not spans or width(out, size) <= LINE_W:
            return out
        spans.pop()


def set_emph(spec):
    EMPH[:] = [term_rx(t) for t in sorted(spec.get("_want") or [], key=lambda t: (-len(t), t))]


def texts(fid):
    """Every wording the bank holds for one fact: index 0 is the fact itself, then its variants."""
    return [FACTS[fid]] + list(VARIANTS.get(fid, []))


def width(text, size):
    """Printed width in points of a bullet's text (bold runs measured in bold)."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    w, bold = 0.0, False
    for part in re.split(r"(</?b>)", typo(text)):
        if part in ("<b>", "</b>"):
            bold = part == "<b>"
            continue
        w += stringWidth(html_unescape(re.sub(r"<[^>]+>", "", part)), "Body-Bold" if bold else "Body", size)
    return w


def html_unescape(t):
    import html
    return html.unescape(t)


MARGIN_X, MARGIN_Y = 0.39 * inch, 0.25 * inch  # the examples' 562 / 360 twips
FRAME_W = 8.5 * inch - 2 * MARGIN_X - 12        # SimpleDocTemplate's frame pads 6 pt a side
BULLET_INDENT = 11  # bullet glyph + gap, so wrapped lines align under the text
LINE_W = FRAME_W - BULLET_INDENT - 2            # one printed bullet line, with a little safety


# STRICT RULE (12-06, user): every bullet prints on exactly one line. One-line bullets leave room, and fit() spends
# that room on more Fact Bank bullets. A fact with no one-line wording at the page's type size is not printed (fit()
# drops it before laying out and fills from the reserve); build() then checks each bullet's real line count after
# layout (WRAPPED), and fit() never returns a resume with a wrapped bullet. Give a long fact a shorter one-line
# variant in profile/fact_bank.json "variants" instead of letting it wrap.
FULL_LINE = 0.92  # 12-06 (user): bullets "long enough to cover the entire line"


def pick_index(spec, fid, size):
    """Which wording prints: one that fits on one line (None when none does), the first in the spec's JD-ranked order
    that also fills at least FULL_LINE of it, else the fullest one that fits. A term the headline names (_must) limits
    the choice to wordings that carry it."""
    opts = [emph(t, size) for t in texts(fid)]
    order = [i for i in spec.get("fact_pick", {}).get(fid, []) if i < len(opts)] or list(range(len(opts)))
    order += [i for i in range(len(opts)) if i not in order]
    ok = [(i, width(opts[i], size)) for i in order if width(opts[i], size) <= LINE_W]
    must = spec.get("_must", {}).get(fid)
    # only a full-width wording may be forced; without one, back_headline() drops the term from the headline instead
    ok = [x for x in ok if must and x[1] >= FULL_LINE * LINE_W and term_rx(must).search(opts[x[0]])] or ok
    if not ok:
        return None
    full = [i for i, w in ok if w >= FULL_LINE * LINE_W]
    return full[0] if full else max(ok, key=lambda x: x[1])[0]


def pick_text(spec, fid, size):
    i = pick_index(spec, fid, size)
    return None if i is None else emph(texts(fid)[i], size)


def one_line(fid, size):
    return any(width(t, size) <= LINE_W for t in texts(fid))


WRAPPED = []   # bullets that laid out on more than one line in the last build (must stay empty)
SKIPPED = []   # entries the last build left off because no wording fits one line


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
    """Skills line with the JD's spelling added next to each canonical term it also uses (12-06: even when the JD uses
    ours too, "Kubernetes ... k8s": an ATS keyword list can hold either, so the page carries both)."""
    low = " ".join(re.sub(r"<[^>]+>", " ", jd or "").split()).lower()
    for canon, alts in ALIASES.items():
        if not re.search(_term(canon), line) or re.search(_term(canon) + r" \(", line):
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
    bad += [f"skill_line:{k}" for k in spec.get("skill_lines", []) if k not in SKILL_LINES]
    bad += [f"skill_line_text:{k}" for k, v in spec.get("skill_line_text", {}).items()
            if k not in SKILL_LINES or not same_items(v, SKILL_LINES[k][1])]
    bad += [f"summary_line:{x[:30]}" for x in spec.get("summary_lines", []) if not any(x in v for v in SUMMARY_LINES.values())]
    if bad:
        raise SystemExit("spec references entries not in the Fact Bank: " + ", ".join(bad))

S = lambda n, **k: ParagraphStyle(n, fontName=k.pop("f", "Body"), fontSize=k.pop("s", 9.0), leading=k.pop("l", 10.6), **k)
# 12-06 (user): "small text, all packed, no white space, the more content the better", and bullet-proof on every ATS:
# one column, plain text (no letter spacing, no images, no header/footer), standard headings, embedded Unicode fonts.
NAME = S("n", f="Body-Bold", s=15.5, l=21.5, alignment=TA_CENTER)  # under ~20.5 a parser joins the name to the contact line (12-22)
CON = S("c", s=8.4, l=10, alignment=TA_CENTER)
HEAD = S("h", f="Body-Bold", s=8.4, l=10, alignment=TA_CENTER)
SEC = S("sec", f="Body-Bold", s=9.4, l=10.8, spaceBefore=4)
# 11-05 (user): every line used. Size-dependent styles are set by _styles(); fit() fills the page at a small size.
# 12-22: the skill's one type size, 9 pt, so an approved line always fills the same share of the page width; only the
# leading moves, in small steps, until the text reaches the bottom margin.
SIZES = [(round(12.4 - 0.1 * i, 1), 9.0) for i in range(23)] + [(10.0, 8.8)]


def _styles(lead, size):
    global BUL, BODY, L, R, SKB
    BUL = S("bul", s=size, l=lead, leftIndent=BULLET_INDENT, bulletIndent=0, spaceAfter=0.2, bulletFontName="Body")
    BODY = S("b", s=size, l=lead)
    SKB = S("skb", s=size, l=lead, alignment=TA_JUSTIFY)
    L = S("l", s=size, l=lead)
    R = S("r", f="Body-Italic", s=size, l=lead, alignment=2)


_styles(*SIZES[4])


def contact_line(line):
    """ATS reads text, not link targets: a link shown as a bare word ("LinkedIn") prints its URL instead."""
    def show(m):
        href, text = m.group(1), m.group(2)
        if "." not in text:
            text = re.sub(r"^https?://(www\.)?", "", href).rstrip("/")
        return f'<link href="{href}">{text}</link>'
    return re.sub(r'<link href="([^"]+)">(.*?)</link>', show, line)


def row(left, right):
    """One heading line: entry text left, italic date right (two cells drawn left to right on one baseline, so a
    parser reads "Company - Title, City  Date" in order)."""
    while " | " in left and width(typo(left), L.fontSize) > FRAME_W - 1.7 * inch:
        left = left.rsplit(" | ", 1)[0]  # a long link would push the heading onto a second line: leave the link off
    t = Table([[Paragraph(typo(left), L), Paragraph(norm_date(right), R)]], colWidths=[FRAME_W - 1.7 * inch, 1.7 * inch],
              hAlign="LEFT")
    t.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), "Body"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                           ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    return t


class _Canvas(Canvas):
    """ReportLab's page preamble names its default Helvetica, which then sits un-embedded in every file and fails ATS
    font checks. The preamble is written in the body face instead."""
    def __init__(self, *a, **k):
        super().__init__(*a, **dict(k, initialFontName="Body"))

    def _make_preamble(self):
        self._fontname = "Body"
        super()._make_preamble()


def norm_date(x):
    """One date format everywhere, "Mon YYYY – Mon YYYY" (Workday/Taleo years-of-experience math needs it)."""
    x = re.sub(r"\b(January|February|March|April|June|July|August|September|October|November|December)\b",
               lambda m: m.group(0)[:3], x or "")
    return re.sub(r"\s*[-\u2013\u2014]+\s*", " \u2013 ", x)


def bullet(text, key=None):
    p = Paragraph(typo(text), BUL, bulletText="•")
    p._one_line_key = key or re.sub(r"<[^>]+>", "", text)[:40]
    BULLETS.append(p)
    return p


def fits(text):
    return width(text, BUL.fontSize) <= LINE_W


SPLIT = r",(?![^()]*\))"  # commas outside parentheses: "AWS (EKS, Lambda)" stays one item


def fit_items(label, items):
    """A skills line on one line: its JD-ranked items, cut from the end until the line fits (never reworded)."""
    parts = [x.strip() for x in re.split(SPLIT, items) if x.strip()]
    n = len(parts)
    while parts and not fits(f"<b>{label}:</b> " + ", ".join(parts)):
        parts.pop()
    if len(parts) < n:
        SKIPPED.append(f"skills:{label}:trimmed")
    return f"<b>{label}:</b> " + ", ".join(parts) if parts else None


BULLETS = []


def items_of(line):
    """A skills line's items: split on commas and semicolons outside parentheses."""
    return [x.strip() for x in re.split(r"[,;](?![^()]*\))", re.sub(r"<[^>]+>", "", line)) if x.strip()]


def skill_key(item):
    return re.sub(r"\s+", " ", item.split(" (")[0]).strip().lower()


def section(story, title):
    story += [Paragraph(title.upper(), SEC), HRFlowable(width="100%", thickness=0.75, color="#000000",
                                                        spaceBefore=0.3, spaceAfter=1.5)]


def _edu(e):
    """"M.S. CS -- School, City | GPA 3.9/4.0" -> "<b>M.S. CS</b> -- School, City | GPA 3.9/4.0"."""
    deg, sep, rest = e.partition(" -- ")
    return f"<b>{deg}</b>{sep}{rest}" if sep else f"<b>{e}</b>"


def _project(n):
    name, sep, rest = n.partition(" -- ")
    return f"<b>{name}</b>{sep}{rest}"


def build(spec):
    load_bank()
    set_emph(spec)
    WRAPPED.clear(); SKIPPED.clear(); BULLETS.clear()
    os.makedirs(os.path.join(WORKSPACE, "out"), exist_ok=True)
    out = os.path.join(WORKSPACE, "out", spec["file"])
    st = [Paragraph(CONTACT["name"].upper(), NAME), Paragraph(contact_line(CONTACT["line"]), CON)]
    if spec.get("headline"):
        st.append(Paragraph(spec["headline"].replace(" | ", "  |  "), HEAD))
    section(st, "Summary")
    for line in spec.get("summary_lines") or [spec["summary"]]:  # the skill: exactly two full lines
        st.append(Paragraph(typo(line), BODY))
    section(st, "Experience")
    for rk, fids in spec["roles"]:
        c, t, loc, d = ROLES[rk]
        st.append(row(f"<b>{c}</b> -- {t}, {loc}", d))
        for f in fids:
            t = pick_text(spec, f, BUL.fontSize)
            st.append(bullet(t, f)) if t else SKIPPED.append(f)
    if spec.get("projects"):
        section(st, "PROJECTS")  # 12-22: parsers file sections by standard heading text
        for pk in spec["projects"]:
            n, d, bs = PROJECTS[pk]
            st.append(row(_project(n), d or ""))
            for b in bs:
                b = emph(b, BUL.fontSize)
                st.append(bullet(b)) if fits(b) else SKIPPED.append(f"project:{pk}")
    section(st, "Technical Skills")
    # 12-06 (user: "a lot of white space in technical skills"): the groups (47-94% of a line each, so two rarely
    # share one) flow as one justified block, "**Group:** items; **Group:** items", so every line runs edge to edge.
    # It is not a bullet list, so the one-line bullet rule does not apply; each label still sits next to its items.
    # 12-06 (user): no skill twice. An item already shown in an earlier (more JD-relevant) group is dropped from a
    # later one, matched on its name before any "(...)" ("AWS (EKS, S3)" covers a later "AWS"); an emptied group goes.
    # A later copy that carries more (the JD's spelling, "Kubernetes (K8s)") replaces the first one's text in place.
    where, groups = {}, []
    for k in spec["skills"]:
        keep = []
        for it in items_of(spec.get("skill_text", {}).get(k, SKILLS[k][1])):
            key = skill_key(it)
            if key not in where:
                where[key] = (len(groups), len(keep)); keep.append(it)
            else:
                gi, ii = where[key]
                cur = keep[ii] if gi == len(groups) else groups[gi][1][ii]
                if "(" in it and "(" not in cur:
                    (keep if gi == len(groups) else groups[gi][1])[ii] = it
        groups.append((SKILLS[k][0], keep))
    if spec.get("skill_lines"):  # 12-22: approved lines, one full-width line per category, JD terms first
        groups = []
        for k in spec["skill_lines"]:
            label, items = SKILL_LINES[k]
            # the posting's order and spelling when it fits, else the approved line as written, else its longest fitting part
            t = next((x for x in (f"<b>{label}:</b> " + v for v in (spec.get("skill_line_text", {}).get(k, items), items)) if fits(x)),
                     None) or fit_items(label, items)
            st.append(bullet(t))
            where.update({skill_key(x): 0 for x in items_of(items)})
    seen = set(where)
    segs = [f"<b>{label}:</b> " + ", ".join(keep) for label, keep in groups if keep]
    if segs:
        st.append(Paragraph(typo("; ".join(segs)), SKB))
    # 11-05: the posting's remaining keywords (keywords.py; logged per job). 11-09: printed only while the flag is on,
    # so a spec saved with the line (a retry rebuilding its PDF) cannot put unvalidated text on the page when it is off.
    # 12-06: every one of them, never cut (user: "add all the keywords"), minus any the skills block already shows.
    from engine.tailoring import keywords
    if spec.get("jd_keywords") and keywords.enabled(spec.get("url")):  # 11-10: the A/B arm, when it is on
        kw = [k for k in spec["jd_keywords"] if skill_key(k) not in seen]
        if kw:
            # 12-22 (user): set as one more line of the skills list, not loose text under it. The label stays: it is
            # what tells a reader these are the posting's terms, not skills from the Fact Bank.
            t = "<b>Role Keywords:</b> " + typo(", ".join(kw))
            st.append(bullet(t) if SKILL_LINES and fits(t) else Paragraph(t, SKB))
    section(st, "Education")
    if EDU_LINES:
        st += [row(_edu(e), d) for e, d in EDU]
        for t in EDU_LINES:
            st.append(bullet(t)) if fits(t) else SKIPPED.append(f"award:{t[:30]}")
    # 11-12: the bank always held awards + publications, but no resume printed them (the hand-written ones did)
    # one bullet per award / paper, so each stays on one line
    for label, items in () if EDU_LINES else (("Award", AWARDS), ("Publication", PUBS)):
        for it in items:
            t = f"<b>{label}:</b> {it}"
            st.append(bullet(t)) if fits(t) else SKIPPED.append(f"{label.lower()}:{it[:30]}")
    if not EDU_LINES:
        st += [row(_edu(e), d) for e, d in EDU]
    doc = SimpleDocTemplate(out, pagesize=letter, leftMargin=MARGIN_X, rightMargin=MARGIN_X, topMargin=MARGIN_Y,
                            bottomMargin=MARGIN_Y, title=CONTACT["name"].title() + " Resume",
                            author=CONTACT["name"].title())

    def after(_f):  # where layout stopped on the last page (1.0 = the bottom margin)
        fr = doc.frame
        FILL[0] = round((fr._y2 - fr._y) / (fr._y2 - fr._y1), 3)
    doc.afterFlowable = after
    doc.build(st, canvasmaker=_Canvas)
    # ground truth for the one-line rule: how many lines each bullet really took after layout
    WRAPPED.extend(p._one_line_key for p in BULLETS if len(getattr(getattr(p, "blPara", None), "lines", [None])) > 1)
    return out


FILL = [0.0]

def _pages(spec, lead, size):
    from pypdf import PdfReader
    _styles(lead, size)
    return len(PdfReader(build(spec)).pages)


MAX_BULLETS = 9  # per job; past that the page repeats itself, so the leading opens up instead
MAX_PROJECTS = 4  # 12-22 (user, recruiter guides): a few projects told fully beat a long list; approved-lines banks only


def _grow(spec):
    """Next spec with one more Fact Bank entry from the ranked reserve (spec["_more"]): roles round-robin, then a
    project. None when the reserve is empty. Only bank ids are added, so validate() still holds."""
    more = spec.get("_more") or {}
    jd_score = spec.get("_score") or {}
    roles = [[rk, list(f)] for rk, f in spec["roles"]]
    used = {f for _, fids in roles for f in fids}
    projs = list(spec.get("projects") or [])
    if spec.get("skill_lines") and len(projs) >= MAX_PROJECTS:
        more = dict(more, _projects=[])

    def add_fact(relevant_only, floor=1):
        best = None
        for i, (rk, fids) in enumerate(roles):
            if spec.get("skill_lines") and len(fids) >= MAX_BULLETS:
                continue
            nxt = next((f for f in more.get(rk, []) if f not in used and (not relevant_only or jd_score.get(f, 1) >= floor)), None)
            if nxt and (best is None or len(fids) < len(roles[best[0]][1])):
                best = (i, nxt)
        if best:
            roles[best[0]][1].append(best[1])
            return dict(spec, roles=roles)
    # 11-12: bullets that answer the JD first, then projects, and only then bullets with no JD term (a firmware
    # bullet on a backend posting was filling the page ahead of the thesis). 12-06 (user: "increase the skills"):
    # more Fact Bank skill groups come before JD-less bullets; a group whose label is already shown is skipped.
    grown = add_fact(True)
    if grown:
        return grown
    unseen = [k for k in spec.get("_skill_lines_more") or [] if k not in spec["skill_lines"] and k not in (spec.get("_off_topic") or ())]
    pscore = spec.get("_pscore")
    nxt = next((p for p in more.get("_projects", []) if p not in projs and (pscore is None or pscore.get(p, 0) >= 1)), None)
    if nxt:
        return dict(spec, projects=projs + [nxt])
    if spec.get("skill_lines"):  # then what shares the posting's wording, another skills line, and the rest
        grown = add_fact(True, 0.3)
        if grown:
            return grown
        on_jd = [k for k in unseen if any(rx.search(SKILL_LINES[k][1]) for rx in EMPH)]
        if on_jd:
            return dict(spec, skill_lines=list(spec["skill_lines"]) + on_jd[:1])
        if nxt_any := next((p for p in more.get("_projects", []) if p not in projs), None):
            return dict(spec, projects=projs + [nxt_any])
        grown = add_fact(False)
        if grown:
            return grown
        return dict(spec, skill_lines=list(spec["skill_lines"]) + unseen[:1]) if unseen else None
    shown = {SKILLS[k][0] for k in spec["skills"]}
    order = [k for k in spec.get("_skills_more") or [] if k in SKILLS] + list(SKILLS)  # JD-ranked first (tailor.py)
    sk = next((k for k in order if k not in spec["skills"] and SKILLS[k][0] not in shown), None)
    if sk:
        return dict(spec, skills=list(spec["skills"]) + [sk])
    return add_fact(False)


def project_one_line(pk, size):
    return all(width(b, size) <= LINE_W for b in PROJECTS[pk][2])


def _printable(spec, size):
    """The spec without facts or projects that have no one-line wording at this size (the strict one-line rule)."""
    return dict(spec, roles=[[rk, [f for f in fids if one_line(f, size)]] for rk, fids in spec["roles"]],
                projects=[pk for pk in spec.get("projects") or [] if project_one_line(pk, size)])


def fit(spec):
    """One page, as full as possible (11-05), every bullet on one line (12-06, strict): drop facts with no one-line
    wording, grow the spec with ranked reserve bullets that have one, then take the largest type at which the page
    still fits, no fact or project bullet is left off and no bullet wraps."""
    validate(spec)
    set_emph(spec)
    target = SIZES[-2]  # fill to this size; the very smallest step stays as overflow room
    cur = _printable(spec, target[1])
    more = cur.get("_more") or {}
    cur["_more"] = {k: [x for x in v if (project_one_line(x, target[1]) if k == "_projects" else one_line(x, target[1]))]
                    for k, v in more.items()}
    if _pages(cur, *target) == 1:
        for _ in range(60):  # fill: keep adding while one page holds at the target size
            nxt = _grow(cur)
            if nxt is None or _pages(nxt, *target) > 1:
                break
            cur = nxt
    # the largest type at which nothing is left off (a trimmed skills line counts: it drops keywords); failing that,
    # the target size, where every fact and project already has a one-line wording and only a skills tail may go
    blocking = lambda: [x for x in SKIPPED if not x.startswith(("award:", "publication:"))]
    for lead, size in [ls for ls in SIZES if ls[1] >= target[1]] + [target]:
        if _pages(cur, lead, size) == 1 and not WRAPPED and (not blocking() or (lead, size) == target):
            if (lead, size) == target and [x for x in blocking() if not x.startswith("skills:")]:
                break
            spec.update(roles=cur["roles"], projects=cur.get("projects", []), skills=cur["skills"])
            if cur.get("skill_lines"):
                spec["skill_lines"] = cur["skill_lines"]
            back_headline(cur, size)
            spec["headline"] = cur.get("headline")
            out = build(cur)
            spec["_qa"] = q = qa(out, cur, size)
            # docs/RESUME_RULES.md hard rules: never hand back a resume that breaks one
            broken = ([f"{q['pages']} pages"] if q["pages"] != 1 else []) +                      ([f"wrapped bullets {q['wrapped']}"] if q["wrapped"] else []) + [f"ATS: {a}" for a in q["ats"] + q["ats_gate"]] +                      ([f"repeated skills {q['skill_repeats']}"] if q["skill_repeats"] else [])
            if broken:
                raise SystemExit("resume rules broken (docs/RESUME_RULES.md): " + "; ".join(broken))
            return out
    if len(cur.get("projects") or []) > 1:
        return fit(dict(cur, projects=cur["projects"][:-1], _more={}))
    raise SystemExit("no one-page layout with every bullet on one line: drop a bullet from the spec")


def printed(spec, size):
    """Every experience and project line as it will print (tags removed)."""
    out = [pick_text(spec, f, size) or "" for _, fids in spec["roles"] for f in fids]
    out += [b for pk in spec.get("projects") or [] for b in PROJECTS[pk][2]]
    return [re.sub(r"<[^>]+>", "", t).strip() for t in out]


def back_headline(spec, size):
    """12-22 (user): a keyword in the headline must also be in the experience or projects printed under it."""
    parts = (spec.get("headline") or "").split(" | ")
    if not spec.get("_want") or len(parts) < 2:
        return
    body = " \n ".join(printed(spec, size))
    spec["headline"] = " | ".join(parts[:1] + [p for p in parts[1:] if term_rx(p.lower()).search(body)][:4])


def fill_ratio(pdf=None):
    """How far down the page the last build's text reaches (1.0 = the bottom margin). 12-06: read from ReportLab's
    layout cursor; pypdf's text positions came out wrong for wrapped lines in embedded-font PDFs (readings over 1.0)."""
    return FILL[0]


def qa(pdf, spec, size):
    """Self-test of one built resume (11-05): one page, bullets on one line, page filled, no repeated fact."""
    from pypdf import PdfReader
    fids = [f for _, fs in spec["roles"] for f in fs]
    return {"pages": len(PdfReader(pdf).pages), "size": size, "bullets": len(fids), "wrapped": list(WRAPPED),
            "skipped": list(SKIPPED),
            "fill": fill_ratio(pdf), "duplicates": len(fids) - len(set(fids)),
            "picks": {f: pick_index(spec, f, size) for f in fids if pick_index(spec, f, size) is not None},
            "ats": ats_check(pdf), "ats_gate": ats_gate.check(pdf, CONTACT["name"], CONTACT["line"], 10 if SKILL_LINES else 1),
            "jd_bullets": sum(1 for t in printed(spec, size) if any(rx.search(t) for rx in EMPH)), "lines": len(printed(spec, size)),
            "skill_repeats": skill_repeats(pdf)}


ATS_SECTIONS = ("SUMMARY", "EXPERIENCE", "TECHNICAL SKILLS", "EDUCATION")


def skill_repeats(pdf):
    """Skills printed twice in TECHNICAL SKILLS, read back from the PDF text (12-06 hard rule: must be [])."""
    from pypdf import PdfReader
    text = " ".join((p.extract_text() or "") for p in PdfReader(pdf).pages)
    m = re.search(r"TECHNICAL SKILLS(.*?)(EDUCATION|$)", text, re.S)
    if not m:
        return []
    block = re.sub(r"Role Keywords:.*", "", " ".join(m.group(1).split()))
    items = [skill_key(re.sub(r"^[^:;,]{1,40}:\s*", "", x)) for x in re.split(r"[,;](?![^()]*\))", block)]
    counts = {}
    for it in filter(None, items):
        counts[it] = counts.get(it, 0) + 1
    return sorted(k for k, n in counts.items() if n > 1)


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
