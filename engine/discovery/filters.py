"""Domain filter shared by every discovery source: title, level, location, ineligible employers, dedupe.

Rules come from profile/domains.json (regex strings) layered over DEFAULT_DOMAIN. Optional keys:
  exclude_companies   regex of employers you can't or won't apply to (e.g. ITAR-restricted employers if they don't fit your eligibility)
  require_us          true (default) keeps only jobs located in the US or US-remote
"""
import json, os, re

from engine.config import PROFILE

DEFAULT_DOMAIN = {
    "include_titles": r"software|full.?stack|backend|back-end|ai engineer|machine learning engineer|ml engineer|forward.?deployed|platform engineer|product engineer|applied ai|founding engineer|member of technical staff|developer|\bsde\b|\bswe\b|data engineer",
    "exclude_titles": r"senior|\bsr\b|\bsr\.|staff|principal|\blead\b|manager|director|head of|\bvp\b|vice president|chief|architect|intern\b|internship|co-?op\b|apprentice|firmware|embedded|hardware|silicon|asic|fpga|verification|clearance|polygraph|top secret|\bts/sci\b|\biii\b|\biv\b|\b[345]\b|\bios\b|android|mobile|technician|quality engineer|test engineer|sdet|2027|phd|research scientist|professor|instructor|recruiter|sales engineer|solutions? consultant",
    "exclude_companies": r"anduril|spacex|chaos industries|lockheed|raytheon|\brtx\b|northrop|general dynamics|bae systems|l3harris|leidos|\bsaic\b|booz allen|palantir|epirus|saronic|hadrian|castelion|militar|defense|\bfederal\b",  # federal contractors: clearance / military / citizenship forms
    "require_us": True,
}
US_STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split())
US_WORDS = re.compile(r"united states|\bUSA?\b|\bU\.S\.|(?<!latin )(?<!south )(?<!central )americas?\b|north america|san francisco|new york|nyc|seattle|austin|boston|los angeles|palo alto|mountain view|san jose|sunnyvale|bay area|chicago|denver|atlanta|miami|washington|san diego|menlo park|redwood city|santa clara|cupertino|oakland|brooklyn|philadelphia|pittsburgh|portland|salt lake|raleigh|durham|nashville|dallas|houston|phoenix|detroit|minneapolis|columbus|irvine|santa monica|boulder|cambridge, ma|california|texas|massachusetts|illinois|colorado|virginia|georgia|florida|oregon|arizona|north carolina|pennsylvania|ohio|michigan|minnesota|utah|maryland|new jersey|tennessee", re.I)
NON_US = re.compile(r"\bUK\b|united kingdom|england|london|canada|toronto|vancouver|montreal|ontario|india|bangalore|bengaluru|hyderabad|pune|gurgaon|gurugram|noida|chennai|mumbai|dublin|ireland|germany|berlin|munich|paris|france|singapore|tokyo|japan|sydney|australia|amsterdam|netherlands|poland|warsaw|krakow|mexico|brazil|são paulo|sao paulo|israel|tel aviv|portugal|lisbon|spain|madrid|barcelona|italy|milan|romania|ukraine|serbia|argentina|colombia|chile|philippines|vietnam|korea|seoul|china|beijing|shanghai|hong kong|taiwan|emea|apac|latam|europe|switzerland|zurich|sweden|stockholm|denmark|copenhagen|norway|finland|belgium|austria|vienna|czech|prague|estonia|lithuania|greece|turkey|istanbul|egypt|nigeria|kenya|south africa|dubai|uae|saudi|new zealand|costa rica|pakistan|bangladesh|indonesia|malaysia|thailand|"
                    # 10-28: a "(Remote Eligible in Bulgaria)" role was submitted
                    r"bulgaria|\bsofia\b|hungary|budapest|croatia|zagreb|slovakia|bratislava|slovenia|ljubljana|latvia|\briga\b|cyprus|\bmalta\b|"
                    r"iceland|luxembourg|scotland|edinburgh|glasgow|belgrade|bucharest|\bcluj\b|\bkyiv\b|\bkiev\b|\blviv\b|armenia|yerevan|"
                    r"kazakhstan|morocco|\bghana\b|\bperu\b|\blima\b|uruguay|montevideo|ecuador|guatemala|sri lanka|\bnepal\b|"
                    r"bogota|medellin|buenos aires|santiago, chile|"
                    # 12-11: musixmatch "Bologna Or Remote" (Italy) was queued and got "eligible to work in Italy? Yes"
                    r"bologna|\brome\b|\broma\b|turin|torino|naples|napoli|florence|firenze|genoa|genova|venice|verona|padova|"
                    r"hamburg|frankfurt|cologne|stuttgart|lyon|marseille|valencia|seville|porto|rotterdam|utrecht|eindhoven|"
                    r"antwerp|brussels|geneva|lausanne|basel|gothenburg|oslo|helsinki|tallinn|vilnius|wroclaw|gdansk|"
                    r"manchester|cambridge, uk|oxford|bristol|belfast|cork|galway|ottawa|calgary|waterloo|"
                    r"bangkok|jakarta|manila|ho chi minh|hanoi|karachi|lahore|dhaka|cairo|lagos|nairobi|cape town|johannesburg|"
                    # 12-29: a role for 80 North African towns, "... (Algeria) (Remote)", was queued: no name here matched
                    r"\bafrica\b|maghreb|\bmena\b|middle east|(latin|south|central) america|algeria|algiers|tunisia|\btunis\b|casablanca|marrakech|"
                    r"\blibya\b|ethiopia|addis ababa|uganda|kampala|tanzania|rwanda|kigali|senegal|dakar|cameroon|ivory coast|zambia|zimbabwe|angola|"
                    r"qatar|\bdoha\b|kuwait|bahrain|\boman\b|jordan|\bamman\b|beirut|\biraq\b|\biran\b|abu dhabi|riyadh|"
                    r"uzbekistan|tashkent|azerbaijan|\bbaku\b|tbilisi|belarus|\bminsk\b|moldova|chisinau|albania|tirana|kosovo|macedonia|skopje|"
                    r"montenegro|bosnia|sarajevo|russia|moscow, ru|cambodia|myanmar|mongolia|\blaos\b|"
                    r"bolivia|paraguay|venezuela|panama(?! city, fl)|honduras|el salvador|nicaragua|dominican republic|jamaica|trinidad|"
                    # Workday sites that start with a country code: "CAN-ON-Remote", "IND-Remote", "DE-NW-Remote" (a German state)
                    r"^(can|ind|gbr|deu|fra|esp|ita|irl|nld|bel|che|aut|pol|prt|rou|cze|hun|swe|dnk|nor|fin|mex|bra|arg|col|chl|cri|"
                    r"aus|nzl|sgp|phl|mys|idn|tha|vnm|jpn|kor|chn|twn|hkg|isr|are|sau|egy|zaf|tur)-|^de-(bw|by|be|he|hh|ni|nw|sn)-", re.I)


# Non-software engineering disciplines. Broad title words ("engineering lead", "programmer", "developer") only count
# as software when the title has no discipline word like these, unless it also says software/web/data/cloud etc.
# (2026-10-09: a civil "Transportation Engineering Leader" passed as software and was submitted.)
NON_SOFTWARE = re.compile(r"transportation|civil|structural|geotechnical|traffic|highway|bridge|roadway|water|wastewater|stormwater|hydraulic|environmental|hvac|plumbing|construction|chemical|manufacturing|process engineer|mechanical|electrical|power systems?|substation|utility|petroleum|mining|nuclear|biomedical|clinical|aerospace|propulsion|avionics|real estate|land development|surveying|architectural|interior|landscape|cnc|plc|controls engineer|design release|underhood|\btrim\b|body in white|powertrain|chassis|wire harness", re.I)  # 10-19: an automotive "Trim Design Release Engineer" passed via "release engineer"
SOFTWARE_WORDS = re.compile(r"software|full.?stack|backend|back-end|front.?end|web|cloud|data|devops|\bsre\b|site reliability|platform|ai\b|ml\b|machine learning|llm|genai|api|application|product engineer|\bsde\b|\bswe\b|developer tools|infrastructure", re.I)


def load_domain():
    d = dict(DEFAULT_DOMAIN)
    path = os.path.join(PROFILE, "domains.json")
    if os.path.exists(path):
        d.update(json.load(open(path, encoding="utf-8")))
    out = {k: (re.compile(v, re.I) if isinstance(v, str) else v) for k, v in d.items() if not k.startswith("_")}
    return out


def us_location(loc):
    """True when the location is in the US (or US-remote / unspecified remote). Empty location -> True (check later)."""
    loc = (loc or "").strip()
    if not loc:
        return True
    if US_WORDS.search(loc):
        return True
    if any(m in US_STATES for m in re.findall(r"(?:,|\s-)\s*([A-Z]{2})\b", loc)):
        return True
    if NON_US.search(loc):
        return False
    return bool(re.search(r"remote|anywhere|distributed", loc, re.I))


# 10-13 rejection review: admin / consulting / hardware-integration titles were submitted and rejected; a "(Software)"
# tag in the title doesn't make them engineering roles, so these are dropped even with a software word
# 11-01: a bilingual implementation-specialist role and an associate technical consultant role were submitted
NOT_ENGINEERING = re.compile(r"salesforce admin|\brevenue cycle\b|^consultant\b|\bconsultant,|sensors? integration|"
                             r"\bbilingual\b|implementation specialist|technical consultant\b|"
                             r"\b(pre-?)?sales engineer|(?<!deployed )solutions? (engineer|architect|consultant)|support engineer|"
                             r"customer (success|engineer)|technical account|\banalyst\b", re.I)
# 11-01: two sales-engineer roles went out in one pass. 11-05 (user): software, AI and CS-related hardware only


def keep(dom, title, location, company=""):
    """Return None if the job passes the domain filter, else a short reason it was dropped."""
    if not dom["include_titles"].search(title):
        return "title"
    if dom["exclude_titles"].search(title):
        return "level/title excluded"
    if NON_SOFTWARE.search(title) and not SOFTWARE_WORDS.search(title):
        return "non-software discipline"
    if NOT_ENGINEERING.search(title):
        return "non-engineering role"
    if company and dom.get("exclude_companies") and (dom["exclude_companies"].search(company)
                                                     or dom["exclude_companies"].search(re.sub(r"[\s_-]+", " ", company))
                                                     or re.search(dom["exclude_companies"].pattern.replace(" ?", "").replace(" ", ""),
                                                                  re.sub(r"[\s_-]+", "", company), re.I)):
        return "company excluded"  # ATS slugs drop spaces ("acmecorp"), so match both spellings
    if dom.get("include_locations") and location and not dom["include_locations"].search(location) and not us_location(location):
        return "location"
    if dom.get("require_us", True) and (not us_location(location) or (NON_US.search(title) and not US_WORDS.search(title))):
        return "non-US"  # "Team Lead - Lisbon, Portugal" listed as plain "Remote"
    return None


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def applied_keys():
    """Everything already applied to (or deliberately skipped): job ids from ids.txt and company|title keys from the
    event log, so the same role found through two sources is never applied to twice."""
    from engine.config import WORKSPACE
    ids, keys = set(), set()
    p = os.path.join(WORKSPACE, "ids.txt")
    if os.path.exists(p):
        ids = {x.strip() for x in open(p).read().replace("\n", ",").split(",") if x.strip()}
    p = os.path.join(WORKSPACE, "events.jsonl")
    if os.path.exists(p):
        latest = {}  # job -> its latest event, so a correction overrides an earlier status
        for line in open(p, encoding="utf-8"):
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("kind") == "application" and not e.get("dry"):
                latest[norm(e.get("job", ""))] = e
        for k, e in latest.items():
            if e.get("status") in ("SUBMITTED", "SKIPPED"):
                keys.add(k)
                m = re.search(r"(?:jobs/|token=|gh_jid=|ashbyhq\.com/[^/]+/|lever\.co/[^/]+/)([0-9a-f-]{6,})", e.get("url", ""))
                if m:
                    ids.add(m.group(1))
    return ids, keys
