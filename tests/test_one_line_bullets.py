"""Strict resume rules (12-06, user): every bullet on one line, the page packed, the text ATS-clean.

resume.build() measures each bullet's real line count after layout; fit() must never return a resume that breaks the
rule, and the bank-backed fallbacks (variants, skills trims) must keep it without inventing text.
"""
import json
import os

from engine.tailoring import resume
from engine.tailoring.tailor import tailor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JD = "We use Python, Kafka, Kubernetes, React, PostgreSQL and AWS to build distributed backend services."


def _spec():
    lanes = json.load(open(os.path.join(ROOT, "profile.example", "lanes.json"), encoding="utf-8"))
    out = tailor(dict(lanes["lanes"][lanes["default"]], file="one_line_test.pdf"), JD)
    out.pop("_coverage", None)
    return out


def test_fit_returns_only_one_line_bullets():
    spec = _spec()
    resume.fit(spec)
    q = spec["_qa"]
    assert q["pages"] == 1
    assert q["wrapped"] == [], f"bullets laid out on two lines: {q['wrapped']}"
    assert not [x for x in q["skipped"] if ":" not in x], "a selected fact was left off the page"
    assert q["ats"] == [], q["ats"]


def test_pick_text_never_returns_a_wording_that_wraps():
    resume.load_bank()
    spec = _spec()
    for size in (resume.SIZES[0][1], resume.SIZES[-1][1]):
        for fid in resume.FACTS:
            t = resume.pick_text(spec, fid, size)
            assert t is None or resume.width(t, size) <= resume.LINE_W


def test_a_long_bullet_is_detected_after_layout():
    """The post-layout check is real: a bullet forced past one line shows up in WRAPPED."""
    resume.load_bank()
    spec = _spec()
    fid = spec["roles"][0][1][0]
    long = "word " * 80
    resume.FACTS[fid], saved = long, resume.FACTS[fid]
    vsaved = resume.VARIANTS.pop(fid, None)
    try:
        resume._styles(*resume.SIZES[0])
        assert resume.pick_text(spec, fid, resume.BUL.fontSize) is None   # never chosen for printing
        resume.BULLETS.clear()
        from reportlab.platypus import SimpleDocTemplate
        p = resume.bullet(long, fid)
        SimpleDocTemplate(os.path.join(resume.WORKSPACE, "out", "one_line_probe.pdf")).build([p])
        assert len(p.blPara.lines) > 1
    finally:
        resume.FACTS[fid] = saved
        if vsaved is not None:
            resume.VARIANTS[fid] = vsaved


def test_skills_line_is_cut_to_one_line_never_reworded():
    resume.load_bank()
    resume._styles(*resume.SIZES[0])
    items = ", ".join(f"Skill{i}" for i in range(200))
    line = resume.fit_items("Tools", items)
    assert resume.fits(line)
    kept = line.split("</b> ", 1)[1].split(", ")
    assert kept == [f"Skill{i}" for i in range(len(kept))]   # a prefix of the JD-ranked order, nothing new


def test_no_skill_printed_twice_and_jd_alias_wins():
    resume.load_bank()
    spec = _spec()
    resume.fit(spec)
    assert spec["_qa"]["skill_repeats"] == []
    # the build-level dedupe: same item in two groups prints once, and the JD-spelled copy is the one kept
    saved = dict(resume.SKILLS)
    try:
        resume.SKILLS.clear()
        resume.SKILLS.update({"a": ["Cloud", "Docker, Kubernetes"], "b": ["Ops", "Kubernetes (K8s), Linux, docker"]})
        s = dict(spec, skills=["a", "b"], skill_text={}, file="one_line_dedupe.pdf")
        resume._styles(*resume.SIZES[0])
        pdf = resume.build(s)
        assert resume.skill_repeats(pdf) == []
        from pypdf import PdfReader
        text = PdfReader(pdf).pages[0].extract_text()
        assert "Kubernetes (K8s)" in text and text.count("Docker") + text.count("docker") == 1
    finally:
        resume.SKILLS.clear()
        resume.SKILLS.update(saved)
