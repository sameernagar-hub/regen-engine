"""Per-job tailoring and fit checks, still Fact-Bank-only.

tailor(lane_spec, jd) keeps the lane's shape (same number of bullets per role, same number of
projects) but picks and orders them by how many of the job's technologies they mention. Candidates
are every fact the bank holds for that role, so nothing new can appear: validate() still gates
the result.

fit(jd) reads the job description for hard blockers (citizenship, clearance, no sponsorship,
grad windows you're outside of, years of experience above your level).

Complexity (v0.8). T = vocabulary terms (~200), F = Fact Bank entries, n = JD length, k = facts in a pool.
  vocabulary()   built once per loaded Fact Bank and cached: O(1) after the first call (was rebuilt on every call)
  _hits(text)    one compiled boundary regex per term, cached; a C-speed `term in text` substring test runs first
                 and the regex only confirms the word boundary. Same O(T*n) bound, but most terms are rejected
                 by one memchr-style scan instead of a regex compile-cache lookup plus a full regex scan
  tailor()       each fact / project / skills text is matched once per JD (memo), then scoring is len(set);
                 ordering uses precomputed positions instead of list.index inside the sort key
                 (O(k^2 log k) -> O(k log k)); distinct() maps fact -> overlap groups in a dict: O(k)
  fit()          blocker and stack patterns compiled once; "does the Fact Bank have stack X" is computed once
                 per vocabulary instead of once per JD
"""
import html
import json
import os
import re

from engine.tailoring import compose, resume

STOP = {"and", "or", "the", "a", "of", "with", "for", "in", "to", "on", "development", "ui", "design", "systems",
        "data", "cloud", "testing", "linux", "git", "html/css", "monitoring", "alerting", "responsive", "cd", "hw",
        "sw integration", "automation"}


_VOCAB = {"key": None, "terms": frozenset()}
NOT_VOCAB = {"cert"}  # skills lines whose items are credential names, not technologies
# words that count alone even though keywords.TECH spells them inside a longer name
TECH_WORDS = {"spring", "msk", "eks", "s3", "lambda", "cognito", "aurora", "embeddings", "agents", "agentic", "firmware",
              "microcontroller", "kafka", "aws", "gemini", "openai", "rest", "pgvector", "pinecone", "apex", "lwc",
              "visualforce", "salesforce", "agentforce", "mcp", "rag", "llms", "nosql", "html", "css", "oscilloscopes"}


def _tech_word(w):
    """Is one word a technology on its own (keywords.TECH name or pattern covering the whole word, or TECH_WORDS)?"""
    if w in TECH_WORDS:
        return True
    from engine.tailoring import keywords
    for rx in keywords._RX.values():
        m = rx.search(w)
        if m and m.start() == 0 and m.end() == len(w):
            return True
    return False
_PAT = {}


def _pat(t):
    p = _PAT.get(t)
    if p is None:
        p = _PAT[t] = re.compile(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])")
    return p


def vocabulary():
    """Technology terms the candidate actually has, taken from the Fact Bank skills lines (cached per bank)."""
    resume.load_bank()
    if _VOCAB["key"] is resume.SKILLS:
        return _VOCAB["terms"]
    terms = set()
    for key, (_, line) in resume.SKILLS.items():
        if key in NOT_VOCAB:  # certification titles ("Advanced Administrator") are not technologies
            continue
        for t in re.split(r",|/|\(|\)|--|;", line):
            t = t.strip().lower()
            if 2 <= len(t) <= 40 and t not in STOP:
                terms.add(t)
    # single-word aliases from multi-word skills ("aws msk" -> "msk", "spring boot 3" -> "spring"), but only words that
    # are technologies themselves. 11-12: every word used to count, so "service" (from Field Service Lightning),
    # "code", "review", "power", "process", "field"... matched nearly every JD: coverage read 98% while the real
    # match was far lower, and generic-word hits picked Salesforce / lab-equipment bullets and headline items.
    for t in list(terms):
        for w in t.split():
            if len(w) >= 2 and w not in STOP and _tech_word(w):
                terms.add(w)
    for canon, alts in resume.ALIASES.items():
        if canon.lower() in terms:
            terms |= {a.lower() for a in alts}
    _VOCAB.update(key=resume.SKILLS, terms=frozenset(terms))
    return _VOCAB["terms"]


def _hits(text, terms):
    low = re.sub(r"<[^>]+>", " ", text).lower()
    return {t for t in terms if t in low and _pat(t).search(low)}  # substring prefilter, then the boundary check


def distinct(ranked, n):
    """Top n facts, never two from the same overlap group (Fact Bank "_overlaps": versions of one accomplishment)."""
    group_of = {}
    for i, g in enumerate(resume.OVERLAPS):
        for f in g:
            group_of.setdefault(f, set()).add(i)
    out, used = [], set()
    for f in ranked:
        if len(out) == n:
            break
        gs = group_of.get(f, ())
        if not used.intersection(gs):
            out.append(f)
            used.update(gs)
    return out


_COMMON = set("about above across after again also always among another any around because been before being below best better "
              "between both build building built career company could deliver does each every experience from great have help high "
              "into join just know large like looking make many more most must need other over people position product role should "
              "skills some strong such team teams than that their them then there these they this through using very want well were "
              "what when where which while will with within work working would year years your engineer engineering software".split())


def _content_words(text):
    """Distinct words of 5+ letters with common job-ad words removed, cut to 7 letters so inflections meet
    ("monitoring" / "monitor", "incidents" / "incident")."""
    low = html.unescape(html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).lower()
    return frozenset(w[:7] for w in re.findall(r"[a-z]{5,}", low) if w not in _COMMON)


def _approved_lines(out, lane, lanes, want, score, n=6):
    """The role type's approved two-line summary and the n skills lines that answer the posting best, JD terms first.
    Items are only reordered, so every line keeps its measured full width."""
    name = next((k for k, l in (lanes or {}).items() if l.get("headline") == lane.get("headline")), None)
    if name in resume.SUMMARY_LINES:
        out["summary_lines"] = list(resume.SUMMARY_LINES[name])
    pos = {k: i for i, k in enumerate(resume.SKILL_LINES)}
    rank = sorted(resume.SKILL_LINES, key=lambda k: (-score(resume.SKILL_LINES[k][1]), pos[k]))
    out["skill_lines"], out["_skill_lines_more"] = rank[:n], rank[n:]
    out["skill_line_text"] = {k: compose.order_skill_line(resume.SKILL_LINES[k][1], want) for k in rank}
    out["_want"] = sorted(t for t in want if t not in compose.GENERIC)


_LOOSE = compose.GENERIC | {"backend", "infrastructure", "developer experience", "full-stack", "agents", "evals", "etl"}


# 12-22 (user: "fix the weak matches"): specialist work prints only when the posting is about it. (what the line shows, what
# the posting must mention)
SPECIALIST = [(re.compile(a, re.I), re.compile(b, re.I)) for a, b in (
    (r"semiconductor|firmware|dev boards?|oscilloscope|multi-sensor board|low-level software", r"semiconductor|firmware|embedded|microcontroller|silicon|electronics (engineer|lab|design)|fpga|\bsoc\b|robotic|device drivers?|hardware (engineer|test|validation|bring)"),
    (r"\bPOS\b|point-of-sale", r"c\+\+|desktop app|point.of.sale|\bpos\b"),
    (r"salesforce|field service lightning", r"salesforce|\bcrm\b|\bapex\b|integrations?\b"),
    (r"visualforce|process builder", r"salesforce"),
    (r"bookkeeping|hledger", r"fintech|financial (services|technology|products?|data|systems)|accounting|\btax|bookkeep|payments?\b|banking"),
    (r"operating systems to|taught os\b", r"operating systems?|kernel|embedded|low.level|systems programming|concurren|multithread"),
    (r"emergency numbers", r"safety|emergency|health ?care|localization|internationali"),
    (r"swift\)|voice-native", r"\bswift\b|\bios\b|macos|voice|speech|audio"),
)]


def on_topic(text, jd, title=""):
    """The posting is about it: named in the title, or at least twice in the text (one mention is often boilerplate)."""
    text = re.sub(r"<[^>]+>", "", text)
    return all(need.search(title or "") or len(list(need.finditer(jd))) >= 2 for shows, need in SPECIALIST if shows.search(text))


def _backed_headline(out, title, jd, want, lane, ptext):
    """Headline items must be carried by a bullet. For each one no chosen bullet shows yet, the best-ranked fact that
    does moves in for its role's weakest bullet, and _must makes it print in that wording."""
    texts = {f: [re.sub(r"<[^>]+>", "", t) for t in resume.texts(f)
                 if resume.width(t, resume.SIZES[0][1]) <= resume.LINE_W] for f in out["fact_pick"]}
    texts = {f: v for f, v in texts.items() if v}
    shows = lambda f, rx: any(rx.search(t) for t in texts.get(f, ()))
    backed = lambda it: any(shows(f, resume.term_rx(it.lower())) for f in texts)
    head = compose.headline(title, jd, want, resume.SKILLS, lane["headline"], n=4, backed=backed)
    parts = [] if head == lane["headline"] else head.split(" | ")[1:]
    # room left: the role type's own headline terms, one by one, that a bullet carries
    for it in re.split(r" \| |, | & ", " | ".join(lane["headline"].split(" | ")[1:])):
        if len(parts) < 8 and it.lower() not in _LOOSE and backed(it) and not any(it.lower() in p.lower() or p.lower() in it.lower() for p in parts):
            parts.append(it)
    role = compose.role_name(title)
    if not re.search(r"engineer|developer|programmer|scientist|architect|sre\b", role, re.I):
        role = lane["headline"].split(" | ")[0]  # "Tech Lead, ATE Test Engineer" came out as "Tech"
    out["headline"] = " | ".join([role] + parts)
    must = {}
    for term in parts[:4]:
        rx = resume.term_rx(term.lower())
        have = [f for _, fids in out["roles"] for f in fids if f not in must and shows(f, rx)]
        if any(rx.search(resume.texts(f)[-1]) for f in must) or any(rx.search(ptext[p]) for p in out.get("projects") or []):
            continue
        if have:
            must[have[0]] = term.lower()
            continue
        for rk, fids in out["roles"]:
            pool = [f for f in out["_more"].get(rk, []) if shows(f, rx)]
            weak = [f for f in fids if f not in must]
            if pool and weak:
                fids[fids.index(weak[-1])] = pool[0]
                out["_more"][rk] = [f for f in out["_more"][rk] if f != pool[0]] + [weak[-1]]
                must[pool[0]] = term.lower()
                break
    out["_must"] = must


def tailor(spec, jd, title=None, lanes=None, url=None):
    resume.load_bank()
    terms = vocabulary()
    want = _hits(jd, terms)
    memo = {}

    def hits(text):  # each fact / project / skills text is matched once per JD
        h = memo.get(text)
        if h is None:
            h = memo[text] = _hits(text, want)
        return h
    score = lambda text: len(hits(text))
    by_role = {}
    offered = {}
    for fid, text in resume.FACTS.items():
        by_role.setdefault(fid.split("_")[0], []).append(fid)
        offered.setdefault(fid.split("_")[0], []).append(fid)
    if resume.SKILL_LINES:
        for pre, fids in offered.items():  # a role never loses its last line
            by_role[pre] = [f for f in fids if on_topic(" ".join(resume.texts(f)[-1:] + [resume.FACTS[f]]), jd, title)] or fids[:1]
    allowed = {f for fids in by_role.values() for f in fids}
    from engine.tailoring import learn
    won = learn.weights()  # outcome-learned weight per "fid#variant" (learn.py), small next to JD matching
    jd_hits = lambda f, i: score(resume.texts(f)[i])
    # 12-22 (user: "each and every point should be on the job description"): between bullets with the same technologies,
    # the one that shares more of the posting's own words ranks first. Worth less than one technology (< 1).
    jd_words = _content_words(jd) if resume.SKILL_LINES else frozenset()
    soft = lambda text: min(0.9, 0.1 * len(_content_words(text) & jd_words))
    # recruiter guides: measured results over duties, strongest first; a tie-break, below one shared technology
    result = lambda t: 0.4 if resume.SKILL_LINES and re.search(r"\d+(\.\d+)?%|\d\+|\b\d+ (merged|tests|of)\b|from \d|no longer|zero-downtime|first green", re.sub(r"<[^>]+>", "", t)) else 0.0
    best = lambda f: max(jd_hits(f, i) + soft(resume.texts(f)[i]) + result(resume.texts(f)[i]) + won.get(f"{f}#{i}", 0.0) for i in range(len(resume.texts(f))))
    best_fact = best  # 11-12: kept for resume._grow (the name "best" is reused below)
    fact_pick = {}
    # 11-05: every role in the bank gets a place (more real experience on the page); lane roles keep their order
    lane_roles = [[rk, list(f)] for rk, f in spec["roles"]]
    used_prefix = {f[0].split("_")[0] for _, f in lane_roles if f}
    spare = sorted(p for p in by_role if p not in used_prefix)
    for rk in resume.ROLES:
        if rk not in {r for r, _ in lane_roles}:
            pre = resume.ROLE_PREFIX.get(rk) or next((p for p in spare if p == rk[0]), None)
            if pre and by_role.get(pre):
                lane_roles.append([rk, by_role[pre][:1]])
    roles, more = [], {}
    for rk, fids in lane_roles:
        prefix = fids[0].split("_")[0] if fids else rk[0]
        want_n = len(fids)
        fids = [f for f in fids if f in allowed]
        pool = list(dict.fromkeys(fids + by_role.get(prefix, [])))  # lane order first, then the rest of the role
        pos = {f: i for i, f in enumerate(pool)}
        rank = sorted(pool, key=lambda f: (-best(f), pos[f]))
        roles.append([rk, distinct(rank, want_n)])
        more[rk] = [f for f in distinct(rank, len(rank)) if f not in roles[-1][1]]  # 11-05 reserve for resume.fit
        for f in pool:  # wordings of this fact, best JD fit (plus learned weight) first; resume.fit takes the first one-liner
            fact_pick[f] = sorted(range(len(resume.texts(f))), key=lambda i: (-(jd_hits(f, i) + won.get(f"{f}#{i}", 0.0)), i))
    projects = spec.get("projects", [])
    if projects:
        allp = [p for p in dict.fromkeys(projects + list(resume.PROJECTS))
                if not (p == "os_teach" and any(r == "csuf" for r, _ in roles))]  # the role already says it
        ptxt = lambda p: " ".join([resume.PROJECTS[p][0]] + resume.PROJECTS[p][2])
        if resume.SKILL_LINES:
            allp = [p for p in allp if on_topic(ptxt(p), jd, title)] or allp
        detail = lambda p: 0.6 * (min(len(resume.PROJECTS[p][2]), 3) - 1) if resume.SKILL_LINES else 0  # fuller entries first
        ppos = {p: i for i, p in enumerate(allp)}
        # 11-12: a project with a measured result or award (thesis 0.886 -> 0.023, 1st place) outranks one without
        proof = lambda p: 1 if re.search(r"\d|1st place|award", ptxt(p), re.I) else 0
        rankp = sorted(allp, key=lambda p: (-(score(ptxt(p)) + proof(p) + detail(p)), ppos[p]))
        n = min(len(projects), resume.MAX_PROJECTS) if resume.SKILL_LINES else len(projects)
        projects, more["_projects"] = rankp[:n], rankp[n:]
    spos = {k: i for i, k in enumerate(spec["skills"])}
    skills = sorted(spec["skills"], key=lambda k: (-score(resume.SKILLS[k][1]), spos[k]))
    # one extra skills line the lane doesn't carry, when the JD clearly asks for it (e.g. Salesforce, AI dev tools)
    extra = max((k for k in resume.SKILLS if k not in skills), key=lambda k: score(resume.SKILLS[k][1]), default=None)
    if extra and score(resume.SKILLS[extra][1]) >= 2:
        skills.append(extra)
    # v0.11 coverage fill: JD terms the candidate has but no chosen line shows yet pull in (at most 2) more of the
    # Fact Bank's own skills lines, best gap-closer first; never invented wording, so the page stays truthful.
    shown = set().union(*(hits(resume.texts(f)[fact_pick[f][0]]) for _, fids in roles for f in fids), *(hits(resume.SKILLS[k][1]) for k in skills))
    for _ in range(2):
        gap = want - shown
        best = max((k for k in resume.SKILLS if k not in skills), key=lambda k: len(hits(resume.SKILLS[k][1]) & gap), default=None)
        if not gap or best is None or not hits(resume.SKILLS[best][1]) & gap:
            break
        skills.append(best)
        shown |= hits(resume.SKILLS[best][1])
    # v0.9 JD-first composition: each skills line leads with the posting's terms, in the posting's spelling
    # 12-06 (user: "as much JD alignment as possible"): every bank skills line, not just the chosen ones, leads with the
    # posting's terms, and the groups resume.fit() adds to fill the page come best JD match first (_skills_more)
    skill_text = {k: t for k in resume.SKILLS
                  if (t := resume.jd_spelling(compose.order_skill_line(resume.SKILLS[k][1], want), jd)) != resume.SKILLS[k][1]}
    bpos = {k: i for i, k in enumerate(resume.SKILLS)}
    skills_more = sorted((k for k in resume.SKILLS if k not in skills), key=lambda k: (-score(resume.SKILLS[k][1]), bpos[k]))
    out = dict(spec, roles=roles, projects=projects, skills=skills, skill_text=skill_text, _more=more, fact_pick=fact_pick,
               _score={f: best_fact(f) for f in fact_pick}, _skills_more=skills_more)
    if resume.SKILL_LINES:
        _approved_lines(out, spec, lanes, want, score)
        out["_off_topic"] = [k for k, v in resume.SKILL_LINES.items() if not on_topic(": ".join(v), jd, title)]
        out["skill_lines"] = [k for k in out["skill_lines"] if k not in out["_off_topic"]]
    ptext = {p: " ".join(resume.PROJECTS[p][2]) for p in list(projects) + list(more.get("_projects", []))}
    if resume.SKILL_LINES:
        out["_pscore"] = {p: score(t) for p, t in ptext.items()}
    if title is not None:  # headline names the role + the posting's top terms; summary leads with what answers it
        if resume.SKILL_LINES:
            _backed_headline(out, title, jd, want, spec, ptext)
        else:
            out["headline"] = compose.headline(title, jd, want, resume.SKILLS, spec["headline"])
        out["summary"] = compose.summary(jd, spec, lanes or {}, hits, max_sentences=2, max_chars=290)  # 11-05: two lines
    if out.get("summary_lines"):
        out["summary"] = re.sub(r"</?b>", "", " ".join(out["summary_lines"]))
    out.pop("projects_title", None) if not projects else None
    resume.validate(out)
    covered = set()
    for _, fids in roles:
        for f in fids:
            covered |= hits(resume.texts(f)[fact_pick[f][0]])
    for k in skills:
        covered |= hits(skill_text.get(k, resume.SKILLS[k][1]))
    for p in projects:
        covered |= hits(" ".join([resume.PROJECTS[p][0]] + resume.PROJECTS[p][2]))
    for k in out.get("skill_lines", []):
        covered |= hits(resume.SKILL_LINES[k][1])
    for k in ("headline", "summary"):
        covered |= hits(out[k]) if isinstance(out.get(k), str) else set()
    from engine.tailoring import keywords
    if url:
        out["url"] = url  # the A/B arm (keywords.enabled(url)) is read from it again when the PDF is rebuilt
    if keywords.enabled(url):  # 11-05 (user): every JD keyword on the page; the ones from the JD are listed apart
        page = " ".join([out.get("headline", ""), out.get("summary", "")] + [resume.texts(f)[fact_pick[f][0]] for _, fids in roles for f in fids]
                        + [skill_text.get(k, resume.SKILLS[k][1]) for k in skills]
                        + [" ".join([resume.PROJECTS[p][0]] + resume.PROJECTS[p][2]) for p in projects]
                        + [resume.SKILL_LINES[k][1] for k in out.get("skill_lines", [])])
        out["jd_keywords"] = keywords.missing(jd, page)
    out["_coverage"] = {"jd_terms_you_have": sorted(want), "on_resume": sorted(covered), "missing_from_resume": sorted(want - covered)}
    return out


BLOCKERS = [
    ("citizenship", r"u\.?s\.? citizen(ship)? (is )?(required|only)|must be (a )?u\.?s\.? citizen|requires? u\.?s\.? citizenship|u\.?s\.? citizenship (is )?(essential|mandatory|necessary|a must)|us persons? only|\bitar\b|export control|green card holders? only"),
    ("clearance", r"(active|current|obtain|eligib\w+ for)( and maintain)?( an?)? (u\.?s\.? )?(national )?(secret|ts|top secret|security) clearance|polygraph"),
    ("defense", r"department of (defense|war)|\bdod\b|warfighters?|national security (mission|customers)|defense (tech|technology|industry|customers|sector)|military (customers|operations|end users)"),  # 10-09: defense employers got through on slug spelling
    ("no sponsorship", r"(unable|not able|will not|won.t|cannot|can.t|do(es)? not|no longer)( be able to)? (to )?(provide |offer )?(visa )?sponsor|sponsorship (is )?not (available|provided|offered)|without (the need for )?(current or future )?(visa )?sponsorship|not eligible for (visa )?sponsorship"
     # 10-18: "does not offer support or sponsorship ... You should not apply if you will require ... sponsorship"
     r"|(do(es)? not|will not|cannot|unable to) (offer|provide)( [a-z-]+){0,3} or (visa )?sponsorship"
     r"|should not apply .{0,80}sponsorship|(must|should) not (require|need) .{0,60}sponsorship"
     # 11-01: "<employer> does not engage in immigration sponsorship at this time" -> submitted, then rejected for it
     r"|(do(es)? not|will not|cannot|unable to) (engage in|support|pursue|participate in)( [a-z-]+){0,2} sponsorship"),
    ("grad window", r"(graduating|graduation date|expected to graduate|graduate) (in|between|from|during)[^.]{0,40}(2027|2028)|class of (2027|2028)|(2027|2028) (start|new grads?|graduates)|"
                    r"degree (by|in|before|no later than) [^.]{0,30}(2027|2028)|(currently|actively) (enrolled|pursuing)[^.]{0,60}(degree|program|university)|"
                    r"rising (junior|senior)|returning to school"),  # 10-07 rejection from a 2027-grad rotational program: "Bachelor's Degree by May/June 2027"
    # 10-13 rejection review: 3 of 3 solutions-engineer / pre-sales roles were rejected; their JDs asked for years in a
    # sales track the Fact Bank has none of
    ("sales track", r"\d+\+?\s*(?:-|to|\u2013)?\s*\d*\+?\s*years?[^.]{0,30}\b(pre-?sales|sales engineering|solutions? engineering|"
                    r"solution consulting|customer success|account management)\b"),  # not "OTE": pay-policy boilerplate in engineering JDs too
]


# Languages/stacks a JD can make the core of the job. If the JD *requires* one ("strong C++", "proficiency in Go",
# "C# required") and the Fact Bank has no such skill, the screen rejects (seen: "Strong modern C++" -> rejected in 2 days).
CORE_STACKS = {"c++": r"c\+\+", "c#": r"c#|\.net", "java": r"java(?!script)", "go": r"golang|go(?![a-z0-9]| to| above| beyond)",
               "rust": r"rust", "scala": r"scala", "kotlin": r"kotlin", "swift": r"swift|ios", "ruby": r"ruby|rails",
               "php": r"php", "embedded": r"embedded|firmware|rtos", "verilog": r"verilog|vhdl|fpga"}
REQUIRED_CUE = r"(strong|deep|expert|extensive|solid|proficien\w*|fluen\w*|mastery|advanced|professional|production)[^.;]{0,40}(?:{s})|(?:{s})[^.;]{0,25}(required|must|is a must|proficiency|expertise|experience required)"


# 11-19: a "Spanish speaking" customer-facing role was submitted: the gate had no idea a JD can require a spoken
# language. A JD that REQUIRES fluency in a language the user doesn't speak is a blocker; "a plus" / "preferred" /
# "nice to have" in the same sentence is not. The user's languages come from presets "spoken_languages" (default:
# English only, the one language the Fact Bank shows).
LANGS = ("spanish", "mandarin", "chinese", "cantonese", "japanese", "korean", "french", "german", "portuguese", "italian",
         "dutch", "arabic", "hebrew", "russian", "polish", "turkish", "vietnamese", "thai", "indonesian", "tagalog",
         "hindi", "bengali", "tamil", "telugu", "urdu", "punjabi", "gujarati", "marathi", "swedish", "norwegian", "danish",
         "finnish", "greek", "czech", "ukrainian", "romanian", "hungarian", "farsi", "persian")
_L = "(" + "|".join(LANGS) + ")"
_LANG_REQ = re.compile(r"(?:fluen\w*|native|bilingual|proficien\w*|business[- ]level|professional[- ]level|written and (?:spoken|verbal)|"
                       r"verbal and written|speak|read and write)[^.;:]{0,40}?\b" + _L + r"\b"
                       r"|\b" + _L + r"[- ](?:speaking|speaker|fluency|language (?:is )?required)"
                       r"|\b" + _L + r"\b[^.;:]{0,25}\b(?:required|is a must|mandatory)")
_LANG_SOFT = re.compile(r"\ba plus\b|\bpreferred\b|\bnice[- ]to[- ]have\b|\bbonus\b|\bdesired\b|\badvantage\b|\bnot required\b")


def user_languages():
    """Spoken languages from the presets (spoken_languages: "English, Hindi"); English only when unset."""
    try:
        from engine.apply.runner import P
        raw = P.get("spoken_languages") or "English"
    except Exception:
        raw = "English"
    return {w.strip().lower() for w in re.split(r"[,;/]| and ", str(raw)) if w.strip()}


def missing_language(low, have=None):
    """The first required spoken language the user doesn't have, or None. Sentence by sentence, so a soft cue only
    excuses its own sentence."""
    have = user_languages() if have is None else have
    for sent in re.split(r"(?<=[.;!?])\s+|\n", low):
        for m in _LANG_REQ.finditer(sent):
            lang = next(g for g in m.groups() if g)
            if lang == "chinese":
                lang = "mandarin" if "mandarin" not in have and "chinese" not in have else lang
            if lang not in have and not ({"chinese", "mandarin"} & have and lang in ("chinese", "mandarin")) and not _LANG_SOFT.search(sent):
                return lang
    return None


def user_years():
    """Years of experience from the presets (the number the forms are answered with)."""
    try:
        from engine.apply.runner import P
        return int(P.get("years_experience") or 99)
    except Exception:
        return 99


_BLOCKERS_RX = [(name, re.compile(pat)) for name, pat in BLOCKERS]
_STACK_RX = {name: (re.compile(r"(?<![a-z0-9])" + s + r"(?![a-z0-9])"),
                    re.compile(REQUIRED_CUE.replace("{s}", r"(?<![a-z0-9])(?:" + s + r")(?![a-z0-9])")),
                    re.compile(s)) for name, s in CORE_STACKS.items()}
_MISSING = {"key": None, "stacks": ()}
# "5+ years", "4-7 years", "5 to 15+ years": the lower bound is the requirement
# 10-13: "7+ years in firmware engineering" (no word "experience") let a 7-year lead role through
_YEARS = re.compile(r"(?<![\d.])(\d{1,2})\s*\+?\s*(?:(?:-|–|to)\s*\d{1,2}\s*\+?\s*)?years?(?: of)?(?:[^.]{0,60}experience|"
                    r"\s+in\s+[a-z][a-z /&+-]{1,40}?(?:engineering|development|programming|software|firmware|design|operations|industry|roles?))")


def missing_stacks():
    """Core stacks the Fact Bank doesn't list: O(stacks * T) once per vocabulary, then O(1)."""
    have = vocabulary()
    if _MISSING["key"] is not have:
        _MISSING.update(key=have, stacks=tuple(name for name, (word, _, full) in _STACK_RX.items()
                                               if not any(full.fullmatch(t) or word.search(t) for t in have)))
    return _MISSING["stacks"]


def fit(jd, max_years=None):
    """List of hard blockers found in the job description (empty = clear)."""
    max_years = user_years() if max_years is None else max_years
    # Greenhouse JDs arrive HTML-escaped (&lt;li&gt;Bachelor&#39;s...): unescape first, or tags and apostrophes hide
    # the requirement from every pattern below (found from the 10-07 rotational-program rejection)
    low = " ".join(re.sub(r"<[^>]+>", " ", html.unescape(html.unescape(jd))).split()).lower()
    out = [name for name, rx in _BLOCKERS_RX if rx.search(low)]
    for name in missing_stacks():
        if _STACK_RX[name][1].search(low):
            out.append(f"core stack: {name}")
    lang = missing_language(low)
    if lang:
        out.append(f"language: {lang}")
    yrs = [int(m.group(1)) for m in _YEARS.finditer(low)]
    yrs = [y for y in yrs if y < 20]
    if yrs and min(yrs) > max_years:
        out.append(f"{min(yrs)}+ yrs")
    # 10-17: "Product Engineer" titles at manufacturers passed the software title filter (two mechanical / CAD roles
    # submitted). Several mechanical-design markers and no software stack -> not a software role.
    mech = len({m.group(0) for m in MECH.finditer(low)})
    if mech >= 2 and not SOFTWARE_STACK.search(low):
        out.append("mechanical / manufacturing role")
    out += [f"learned: {p}" for p in learned_phrases() if p in low]
    return out


_LEARNED = {"mtime": None, "phrases": ()}


def learned_phrases():
    """Active phrases from workspace/learned_gate.json (engine/feedback/rejections.py), re-read when the file changes."""
    from engine.config import WORKSPACE
    from engine.gearbox import clutch_engaged
    if not clutch_engaged():  # clutch out: the feedback loop is decoupled, only the base gate decides
        return ()
    path = os.path.join(WORKSPACE, "learned_gate.json")
    try:
        m = os.path.getmtime(path)
    except OSError:
        return ()
    if m != _LEARNED["mtime"]:
        try:
            rules = json.load(open(path, encoding="utf-8")).get("rules", [])
        except (OSError, ValueError):
            rules = []
        _LEARNED.update(mtime=m, phrases=tuple(r["phrase"] for r in rules if r.get("status") == "active" and r.get("phrase")))
    return _LEARNED["phrases"]


MECH = re.compile(r"\b(3d cad|solidworks|creo|catia|autocad|inventor|gd&t|tolerance stack|injection mold\w*|sheet metal|"
                  r"mechanical (design|components|engineering)|dfm\b|design for manufactur\w*|prototyp\w+ (parts|hardware)|"
                  r"fea\b|finite element|bom|extrusion|fabricat\w+)", re.I)
SOFTWARE_STACK = re.compile(r"\b(python|java(script)?|typescript|c\+\+|golang|rust|react|node\.?js|sql|kubernetes|docker|"
                            r"aws|gcp|azure|rest api|microservices?|backend|frontend|full.?stack|software development)\b", re.I)
