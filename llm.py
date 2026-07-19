"""LLM layer. Claude extracts structured facts from transcript; drafts note/plan.

MOCK_LLM=1 -> regex-based extraction, works offline (demo-day wifi insurance).
"""
import json
import os
import re

import envload  # noqa: F401  (loads .env into os.environ)

MOCK = os.environ.get("MOCK_LLM") == "1" or not os.environ.get("ANTHROPIC_API_KEY")

EXTRACT_MODEL = os.environ.get("EXTRACT_MODEL", "claude-haiku-4-5")
NOTE_MODEL = os.environ.get("NOTE_MODEL", "claude-sonnet-4-5")

_client = None


def client():
    global _client
    if _client is None:
        import anthropic
        _client = anthropic.Anthropic()
    return _client


EXTRACT_SYSTEM = """You extract structured facts from a live trauma-bay transcript.
Return ONLY a JSON object (no prose, no markdown) with any of these keys you can
confidently infer from the NEW line, given prior context. Omit unknown keys.

age (int), sex ("male"|"female"),
trauma_level (int 1-3 — ACS tiered trauma team activation level, e.g.
"Level 1 trauma activation" -> 1, "upgrade to Level 1" -> 1),
mechanism ("penetrating"|"blunt"),
mechanism_detail (str), sbp (int), dbp (int), hr (int), rr (int), spo2 (int),
gcs (int), fast_positive (bool), minutes_since_injury (int),
active_hemorrhage (bool), head_injury (bool),
injury_regions (list from: "head","chest","abdomen","pelvis","spine" — anatomic
regions with ANY reported injury),
blunt_injury_regions (subset of injury_regions where the mechanism is BLUNT —
beaten, struck, fall, MVC, pedestrian. A stab/GSW region goes in injury_regions
but NOT blunt_injury_regions),
injuries (list of str), interventions (list of str), allergies (list of str)

Rules:
- NEVER guess. Only include facts stated or directly computable (e.g. "BP 84/50" -> sbp 84, dbp 50).
- "FAST positive" / "free fluid" -> fast_positive true.
- minutes_since_injury: ONLY when the time the INJURY OCCURRED is stated
  ("stabbing happened about 30 minutes ago" -> 30). An ETA is NOT injury time:
  "two minutes out", "5 minutes away", "ETA 10" refer to ARRIVAL — never set
  minutes_since_injury from them.
- If the new line adds nothing, return {}."""


def extract(transcript_context: str, new_line: str) -> dict:
    if MOCK:
        return _mock_extract(new_line)
    msg = client().messages.create(
        model=EXTRACT_MODEL,
        max_tokens=500,
        system=EXTRACT_SYSTEM,
        messages=[{
            "role": "user",
            "content": f"PRIOR TRANSCRIPT:\n{transcript_context}\n\nNEW LINE:\n{new_line}",
        }],
    )
    text = msg.content[0].text.strip()
    text = re.sub(r"^```(json)?|```$", "", text, flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {}


NOTE_SYSTEM = """You are drafting a trauma resuscitation note for the physician to REVIEW AND SIGN.
Use only facts from the transcript/state. Format as markdown:
## Trauma Note (DRAFT — unsigned)
HPI / mechanism, Primary survey (ABCDE), Vitals, FAST, Interventions & protocols activated.
## Plan (DRAFT)
Numbered plan: critical items first (mark those already confirmed by physician),
then pending staged orders. Flag anything uncertain with [verify].
Be concise — this is an ED note, not an essay."""


def draft_note(state: dict, transcript: str, activated: list[str]) -> str:
    if MOCK:
        return _mock_note(state, activated)
    msg = client().messages.create(
        model=NOTE_MODEL,
        max_tokens=1200,
        system=NOTE_SYSTEM,
        messages=[{
            "role": "user",
            "content": f"STATE:\n{json.dumps(state, indent=1)}\n\nPROTOCOLS CONFIRMED BY PHYSICIAN: {activated}\n\nTRANSCRIPT:\n{transcript}",
        }],
    )
    return msg.content[0].text


ORDER_SYSTEM = """A trauma physician texts free-form orders from the bedside.
Parse the message into JSON (no prose): {"order": str, "team": str|null, "page": bool}
- "order": the clinical order, cleaned up (e.g. "Orthopedics consult")
- "team": the on-call team to page, if the order implies notifying one (else null)
- "page": true if that team should be paged/texted
If the message is NOT a clinical order (greeting, question, chatter), return null."""


def parse_order(text: str):
    """Parse physician free-text into an order intent, or None."""
    if MOCK:
        return _mock_parse_order(text)
    msg = client().messages.create(
        model=EXTRACT_MODEL, max_tokens=200, system=ORDER_SYSTEM,
        messages=[{"role": "user", "content": text}])
    raw = re.sub(r"^```(json)?|```$", "", msg.content[0].text.strip(), flags=re.M).strip()
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) and parsed.get("order") else None
    except json.JSONDecodeError:
        return None


def _mock_parse_order(text: str):
    t = text.strip().lower()
    if not t or t.startswith("/") or t in ("hi", "hello", "hey", "test", "thanks"):
        return None
    if "consult" in t:
        words = t.replace("place", "").replace("order", "").replace("a ", "").split()
        specialty = words[words.index("consult") - 1] if words.index("consult") > 0 else "specialty"
        return {"order": f"{specialty.capitalize()} consult", "team": specialty.capitalize(),
                "page": True}
    for verb in ("place", "order", "give", "add", "start", "get", "page"):
        if t.startswith(verb + " "):
            rest = t[len(verb):].strip()
            return {"order": rest.capitalize(), "team": None, "page": verb == "page"}
    return None


# ---------------- mock fallbacks ----------------

def _mock_extract(line: str) -> dict:
    out: dict = {}
    l = line.lower()
    m = re.search(r"(\d+)[- ]?year[- ]?old", l)
    if m:
        out["age"] = int(m.group(1))
    m = re.search(r"level\s*(1|2|3|one|two|three)\s*trauma|trauma\s*level\s*(1|2|3)"
                  r"|upgrade\s*to\s*level\s*(1|2|3)", l)
    if m:
        raw = next(g for g in m.groups() if g)
        out["trauma_level"] = {"one": 1, "two": 2, "three": 3}.get(raw, None) or int(raw)
    if "male" in l and "female" not in l:
        out["sex"] = "male"
    elif "female" in l:
        out["sex"] = "female"
    PEN = r"\b(stab|stabbed|stabbing|gsw|gunshot|penetrating)\b"
    if re.search(PEN, l):
        out["mechanism"] = "penetrating"
        if re.search(r"\b(stab|stabbed|stabbing|gsw|gunshot)\b", l):
            # store the injury CLAUSE, not the whole sentence
            clauses = re.split(r"[,.;]", line)
            hit = next((c.strip() for c in clauses
                        if re.search(r"\b(stab|stabbed|stabbing|gsw|gunshot)\b", c.lower())), None)
            if hit:
                out["mechanism_detail"] = hit
    elif re.search(r"\b(mvc|fall|fell|blunt|pedestrian|collision|crash|rollover)\b", l):
        out["mechanism"] = "blunt"
    m = re.search(r"(?:bp|blood pressure|pressure)[^\d]*(\d{2,3})\s*(?:/|over)\s*(\d{2,3})", l)
    if m:
        out["sbp"], out["dbp"] = int(m.group(1)), int(m.group(2))
    m = re.search(r"(?:hr|heart rate|pulse)[^\d]*(\d{2,3})", l)
    if m:
        out["hr"] = int(m.group(1))
    m = re.search(r"(?:sat|spo2)[^\d]*(\d{2,3})", l)
    if m:
        out["spo2"] = int(m.group(1))
    m = re.search(r"(?:respirations?|resp rate|rr)\D{0,10}(\d{1,2})", l)
    if m:
        out["rr"] = int(m.group(1))
    m = re.search(r"gcs[^\d]*(\d{1,2})", l)
    if m:
        out["gcs"] = int(m.group(1))
    if "fast" in l and any(w in l for w in ("positive", "free fluid")):
        out["fast_positive"] = True
    m = re.search(r"(\d+)\s*min", l)
    if m and any(w in l for w in ("ago", "injury", "happened", "scene")):
        out["minutes_since_injury"] = int(m.group(1))
    if any(w in l for w in ("actively bleeding", "active hemorrhage", "blood loss", "soaked")):
        out["active_hemorrhage"] = True
    regions, blunt_regions = [], []
    blunt_line = re.search(r"\b(beaten|blows?|bat|struck|punch|kick|fall|fell|mvc"
                           r"|pedestrian|collision|crash|seatbelt|rollover)\b", l)
    negated_head = re.search(r"head-on|denies|no head|didn'?t hit", l)
    if re.search(r"\b(head|scalp|temple|skull)\b", l) and not negated_head:
        out["head_injury"] = True
        regions.append("head")
        if blunt_line:
            blunt_regions.append("head")
    for region, words in (("chest", ("chest", "thora", "rib")),
                          ("abdomen", ("abdomen", "abdominal", "belly")),
                          ("pelvis", ("pelvi",)),
                          ("spine", ("spine", "spinal", "vertebr"))):
        if any(w in l for w in words) and any(
                w in l for w in ("wound", "stab", "injur", "trauma", "decreased",
                                 "gsw", "beaten", "struck", "bruis", "tender",
                                 "pain", "seatbelt", "sign")):
            regions.append(region)
            if blunt_line:
                blunt_regions.append(region)
    if regions:
        out["injury_regions"] = regions
    if blunt_regions:
        out["blunt_injury_regions"] = blunt_regions
    interventions = []
    if "intubat" in l:
        interventions.append("intubated")
    if "chest tube" in l:
        interventions.append("chest tube — left (verify)")
    if any(w in l for w in ("foley", "urinary catheter")):
        interventions.append("urinary catheter (Foley)")
    m = re.search(r"(\d{2})-gauge", l)
    if m:
        out.setdefault("interventions", [])
        interventions.append(f"{m.group(1)}-gauge PIV")
    if interventions:
        out["interventions"] = interventions
    return out


def _mock_note(state: dict, activated: list[str]) -> str:
    v = state
    lvl = f"Level {v['trauma_level']} trauma activation. " if v.get('trauma_level') else ""
    return f"""## Trauma Note (DRAFT — unsigned)
**HPI:** {lvl}{v.get('age','?')}yo {v.get('sex','?')}, {v.get('mechanism_detail') or v.get('mechanism','unknown mechanism')}. Injury ~{v.get('minutes_since_injury','?')} min prior to arrival.

**Primary survey:** Airway patent, breathing spontaneous [verify], circulation — hypotensive/tachycardic.
**Vitals:** BP {v.get('sbp','?')}/{v.get('dbp','?')}, HR {v.get('hr','?')}, SpO2 {v.get('spo2','?')}%, GCS {v.get('gcs','?')}
**FAST:** {'Positive — free fluid' if v.get('fast_positive') else 'Pending'}
**Protocols activated (physician-confirmed):** {', '.join(activated) or 'none'}

## Plan (DRAFT)
1. {'✔ MTP activated — balanced 1:1:1 resuscitation' if 'MTP' in activated else 'MTP pending confirmation'}
2. {'✔ TXA 1g IV over 10 min, then 1g/8h' if 'TXA' in activated else 'TXA pending confirmation'}
3. Emergent surgical consult — likely OR [verify]
4. Type & cross, CBC, coags, lactate, ABG — staged, sign to release
5. CXR post-intervention — staged, sign to release
"""
