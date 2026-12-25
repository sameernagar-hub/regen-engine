"""Voluntary self-identification (EEO) answers the user gave for themself. They live only in profile/presets.json
(self_race, self_hispanic, self_gender, self_orientation, self_disability, self_veteran, self_pronouns). No preset, a question that asks
about something else (transgender, a spouse, accommodations, several topics at once), or no option saying exactly
the same thing -> decline, as before 12-23."""
import re

KINDS = {"race": r"\brace\b|racial|ethnic", "hispanic": r"hispanic|\blatin[oaxe]", "gender": r"\bgender\b|\bsex\b",
         "orientation": r"sexual orientation", "disability": r"disabilit|disabled", "veteran": r"veteran|armed forces|military status",
         "pronouns": r"pronoun(?!c)"}
OTHER_TOPIC = re.compile(r"transgender|assigned|spouse|partner|family|communit|\blgb|accommodat|chronic|which of the (following|these)", re.I)
REFUSAL = re.compile(r"declin|prefer not|rather not|not (wish|want|care)|choose not|no answer|not to (answer|say|disclose|identify|specify)|undisclosed|not (specified|disclosed)", re.I)
TWIST = re.compile(r"\bbut\b|\bjust not\b|previously had|had one in the past,? but|^i am a |^i identify as (one|a )|^yes\b", re.I)


def kind(label):
    """The one self-ID topic a question asks about, else None."""
    l = " ".join((label or "").split())
    if OTHER_TOPIC.search(l):
        return None
    hits = [k for k, rx in KINDS.items() if re.search(rx, l, re.I)]
    if set(hits) == {"race", "hispanic"}:  # "Race/Ethnicity (Hispanic or Latino, White...)" vs "Are you Hispanic or Latino?"
        return "hispanic" if re.match(r"\W*(are you|do you|is your ethnicity) ", l, re.I) else "race"
    return hits[0] if len(hits) == 1 else None


def token(label, presets):
    """"__SELF:race:White__" when the user gave this answer, else None."""
    k = kind(label)
    v = str(presets.get("self_" + k) or "").strip() if k else ""
    return f"__SELF:{k}:{v}__" if v else None


def _tiers(k, v):
    if k == "race":
        w = re.escape(v.lower())
        return [rf"^{w}$", rf"^(i am |i identify as )?{w}\b(?! (american|indian)\b)"]
    if k == "gender":
        w = {"male": "male|man|m", "female": "female|woman|f"}.get(v.lower(), re.escape(v.lower()))
        return [rf"^({w})$", rf"^(i am |i identify as )?(a )?({w})\b(?!.*trans)"]
    if k == "pronouns":  # "he/him" is "He/Him/His" or "He", never "He/They"
        forms = {"he": ("him", "his"), "she": ("her", "hers"), "they": ("them", "theirs")}
        first = re.split(r"\W+", v.lower())[0]
        if first not in forms or not re.fullmatch(rf"{first}(\W+{forms[first][0]})?(\W+{forms[first][1]})?", v.lower()):
            return []
        return [rf"^{first}(\W+{forms[first][0]})?(\W+{forms[first][1]})?\W*$"]
    if k == "orientation":
        w = "straight|heterosexual" if re.match(r"straight|hetero", v, re.I) else re.escape(v.lower())
        return [rf"^({w})\b"]
    if v.lower() != "no":
        return []  # only a "No" is spelled out here; anything else declines
    return {"hispanic": [r"^no\b", r"^(i am )?not (a )?(hispanic|latin)"],
            "disability": [r"^no\b.*(past|history|record)", r"^no\b", r"^i (do not|don't) have a disability", r"^not disabled"],
            "veteran": [r"not a veteran|never served|^no military|^non-?veteran", r"^no\b", r"not a (protected )?veteran|not (one|a) .{0,30}protected veteran"]}.get(k, [])


def option(options, tok):
    """The handle whose text says exactly the token's answer, else None. A tier with two different texts is no answer
    for race, gender and orientation (nothing is guessed)."""
    m = re.fullmatch(r"__SELF:(\w+):(.*)__", tok or "")
    if not m:
        return None
    k, v = m.groups()
    texts = [(" ".join((t or "").replace("\u2019", "'").split()).lower().lstrip("*-. "), h) for t, h in options]
    texts = [(t, h) for t, h in texts if t and not REFUSAL.search(t) and not (k in ("disability", "veteran", "hispanic") and TWIST.search(t))]
    for rx in _tiers(k, v):
        hit = [(t, h) for t, h in texts if re.search(rx, t)]
        if len(hit) == 1 or hit and k in ("disability", "veteran", "hispanic"):
            return hit[0][1]
    return None
