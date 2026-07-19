"""Trauma Copilot — hackathon demo server.

Run:  uvicorn app:app --reload --port 8000   then open http://localhost:8000
Env:  ANTHROPIC_API_KEY=...  (or MOCK_LLM=1 for offline demo)
      LINE_INTERVAL=3.5      (seconds between transcript lines)
"""
import asyncio
import json
import os
import time

import envload  # noqa: F401  (loads .env into os.environ)

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse

import demo_case
import handoff
import llm
import sms
from protocols import PatientState, run_assessments

app = FastAPI(title="Trauma Copilot")

LINE_INTERVAL = float(os.environ.get("LINE_INTERVAL", "3.5"))
TRAUMA_BAY = "Trauma Bay 2"


class Session:
    def __init__(self):
        self.state = PatientState()
        self.transcript: list[str] = []
        self.fired: set[str] = set()       # protocols that have texted the physician
        self.confirmed: set[str] = set()   # physician said yes
        self.declined: set[str] = set()    # physician said no — never order
        self.fire_times: dict = {}
        self.reminders: dict = {}
        self.subscribers: list[asyncio.Queue] = []
        self.running = False
        self.note_drafted = False
        self.case = demo_case.DEFAULT_CASE

    def pending(self) -> list[str]:
        """Unanswered protocols, oldest fire first (bare 'yes' answers the oldest)."""
        return sorted((p for p in self.fired
                       if p not in self.confirmed and p not in self.declined),
                      key=lambda p: self.fire_times.get(p, 0))

    def reset(self):
        """Fresh run, but keep connected SSE subscribers."""
        self.state = PatientState()
        self.transcript = []
        self.fired = set()
        self.confirmed = set()
        self.declined = set()
        self.fire_times = {}
        self.reminders = {}
        self.running = False
        self.note_drafted = False

    async def emit(self, type_: str, data: dict):
        evt = {"type": type_, "ts": time.strftime("%H:%M:%S"), **data}
        for q in list(self.subscribers):
            await q.put(evt)


S = Session()


@app.get("/", response_class=HTMLResponse)
async def index():
    with open(os.path.join(os.path.dirname(__file__), "static", "index.html")) as f:
        return f.read()


@app.get("/events")
async def events(request: Request):
    q: asyncio.Queue = asyncio.Queue()
    S.subscribers.append(q)

    async def gen():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    evt = await asyncio.wait_for(q.get(), timeout=15)
                    yield f"data: {json.dumps(evt)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            if q in S.subscribers:
                S.subscribers.remove(q)

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.get("/cases")
async def cases():
    return [{"id": k, "label": v["label"]} for k, v in demo_case.CASES.items()]


@app.post("/start")
async def start(case: str = demo_case.DEFAULT_CASE):
    S.reset()
    S.case = case if case in demo_case.CASES else demo_case.DEFAULT_CASE
    S.running = True
    asyncio.create_task(run_demo())
    asyncio.create_task(follow_up_loop())
    tg = await asyncio.to_thread(sms.bot_status) if sms.TELEGRAM_READY else {"ok": False}
    return {"ok": True, "mock_llm": llm.MOCK, "twilio": sms.TWILIO_READY,
            "telegram": sms.TELEGRAM_READY, "telegram_bot": tg}


async def refresh_note():
    """Re-draft the note after a physician update arrives by text."""
    note = await asyncio.to_thread(
        llm.draft_note, S.state.to_dict(), "\n".join(S.transcript), sorted(S.confirmed))
    await S.emit("note", {"markdown": note, "refreshed": True})


async def poll_telegram_replies():
    """Lifetime listener: physician texts (confirmations AND free-text orders)
    are handled whenever the server is up — not just mid-demo."""
    while True:
        for text in await asyncio.to_thread(sms.poll_replies):
            await handle_inbound_text(text)
        await asyncio.sleep(2)


@app.on_event("startup")
async def start_telegram_listener():
    if sms.TELEGRAM_READY:
        asyncio.create_task(poll_telegram_replies())


@app.post("/confirm/{protocol}")
async def confirm(protocol: str):
    """Physician confirmed — from UI phone panel button."""
    return {"ok": await do_confirm(protocol.upper())}


@app.post("/decline/{protocol}")
async def decline(protocol: str):
    """Physician declined — no order placed."""
    return {"ok": await do_decline(protocol.upper())}


def handoff_summary() -> str:
    s = S.state
    lvl = f"Level {s.trauma_level} trauma" if s.trauma_level else "trauma"
    bits = [f"Incoming {lvl} admission from {TRAUMA_BAY}: {s.age or '?'}yo {s.sex or ''}",
            f"{s.mechanism_detail or s.mechanism or 'unknown mechanism'}"
            + (" + blunt head trauma" if "head" in s.blunt_injury_regions else "")]
    if s.head_injury or "head" in s.injury_regions:
        bits.append(f"GCS {s.gcs}" if s.gcs is not None else "GCS pending")
    if any("intubat" in i.lower() for i in s.interventions):
        bits.append("intubated/ventilated")
    if any("chest tube" in i.lower() for i in s.interventions):
        bits.append("chest tube in place (left, verify settings)")
    access = [i for i in s.interventions if any(w in i.lower() for w in ("iv", "gauge", "io"))]
    if access:
        bits.append("access: " + "; ".join(access))
    if S.confirmed:
        bits.append("given/active: " + ", ".join(sorted(S.confirmed)))
    bits.append("full handoff record attached (PDF)")
    return ". ".join(bits) + "."


@app.post("/sign")
async def sign_orders():
    """Physician one-click signs staged orders -> handoff fires."""
    await S.emit("order", {"name": "All staged orders signed",
                           "detail": "Released by Dr. Ali at workstation"})
    summary = handoff_summary()
    for recip in ("Admitting unit charge RN", "Bedside RN"):
        page = await asyncio.to_thread(sms.send_sms, f"[To {recip}] {summary}")
        await S.emit("outbound_text", {"recipient": recip, **page})
    path = os.path.join(os.path.dirname(__file__), "handoff.pdf")
    await asyncio.to_thread(handoff.build_handoff_pdf, path, S.state,
                            sorted(S.confirmed), TRAUMA_BAY)
    doc = await asyncio.to_thread(sms.send_document, path,
                                  "Trauma handoff record — DRAFT, verify all fields")
    await S.emit("handoff", {"url": "/handoff.pdf", "delivery": doc})
    return {"ok": True}


@app.get("/handoff.pdf")
async def get_handoff():
    return FileResponse(os.path.join(os.path.dirname(__file__), "handoff.pdf"),
                        media_type="application/pdf", filename="trauma_handoff.pdf")


@app.get("/debug-telegram")
async def debug_telegram():
    """Raw Telegram API state — for troubleshooting only."""
    if not sms.TELEGRAM_READY:
        return {"error": "no token configured"}
    def probe():
        return {
            "getMe": sms._tg("getMe"),
            "getWebhookInfo": sms._tg("getWebhookInfo"),
            "getUpdates": sms._tg("getUpdates"),
            "cached_chat_id": sms._chat_id,
            "update_offset": sms._update_offset,
        }
    return await asyncio.to_thread(probe)


@app.post("/sms-reply")
async def sms_reply(request: Request):
    """Twilio inbound webhook: body 'Y MTP' / 'Y TXA' / bare 'Y' confirms oldest pending."""
    form = await request.form()
    body = (form.get("Body") or "").strip()
    if body:
        await handle_inbound_text(body)
    return HTMLResponse("<Response></Response>", media_type="text/xml")


PROTOCOLS = ("MTP", "TXA", "CT", "NSGY")


def patient_summary() -> str:
    s = S.state
    vit = f"SBP {s.sbp or '?'}, HR {s.hr or '?'}, GCS {s.gcs or '?'}"
    tube = "intubated, " if any("intubat" in i.lower() for i in s.interventions) else ""
    return (f"{s.age or '?'}yo {s.sex or ''}, "
            f"{s.mechanism_detail or s.mechanism or 'unknown mechanism'}. "
            f"{tube}{vit}. {TRAUMA_BAY}, patient here now.")


AFFIRM = {"y", "yes", "yeah", "yep", "ya", "yea", "sure", "ok", "okay",
          "confirm", "confirmed", "go", "affirmative", "approve", "approved"}
NEGATE = {"n", "no", "nope", "negative", "cancel", "decline", "hold"}


async def do_confirm(protocol: str) -> bool:
    if protocol not in S.fired or protocol in S.confirmed or protocol in S.declined:
        return False
    S.confirmed.add(protocol)
    await S.emit("confirmed", {"protocol": protocol})
    await execute_protocol(protocol)
    if sms.TELEGRAM_READY:
        await asyncio.to_thread(sms.send_sms, f"✅ {protocol} confirmed — orders executed. [{TRAUMA_BAY}]")
    return True


async def do_decline(protocol: str) -> bool:
    if protocol not in S.fired or protocol in S.confirmed or protocol in S.declined:
        return False
    S.declined.add(protocol)
    await S.emit("declined", {"protocol": protocol})
    if sms.TELEGRAM_READY:
        await asyncio.to_thread(sms.send_sms, f"❌ {protocol} declined — no order placed. [{TRAUMA_BAY}]")
    return True


async def handle_inbound_text(text: str):
    """Inbound physician text (Telegram or SMS webhook).
    yes/yeah/y/ok -> confirm · n/no/nope -> decline · else -> free-text order."""
    t = text.strip()
    tu = t.upper()
    import re as _re
    first = _re.split(r"[\s,.!]+", t.lower())[0] if t else ""
    if first in AFFIRM:
        target = next((p for p in PROTOCOLS if p in tu), None) or (S.pending() or [None])[0]
        if target:
            await do_confirm(target)
        return
    if first in NEGATE:
        target = next((p for p in PROTOCOLS if p in tu), None) or (S.pending() or [None])[0]
        if target:
            await do_decline(target)
        return
    intent = await asyncio.to_thread(llm.parse_order, t)
    if not intent:
        # Not an order — try it as a clinical update for the chart/note
        patch = await asyncio.to_thread(
            llm.extract, "\n".join(S.transcript[-6:]), f"MD (secure text): {t}")
        if patch:
            before = S.state.to_dict()
            S.state.merge(patch)
            after = S.state.to_dict()
            changed = {k: after[k] for k in patch if k in after and before.get(k) != after.get(k)}
            S.transcript.append(f"MD (secure text): {t}")
            if changed:
                await S.emit("state", {"patch": changed, "state": after})
            await S.emit("phys_update", {"text": t, "fields": sorted(changed)})
            if sms.TELEGRAM_READY:
                await asyncio.to_thread(
                    sms.send_sms,
                    f"📝 Noted — chart updated ({', '.join(sorted(changed)) or 'context only'}). "
                    f"Refreshing draft note. [{TRAUMA_BAY}]")
            asyncio.create_task(refresh_note())
        elif sms.TELEGRAM_READY:
            await asyncio.to_thread(
                sms.send_sms,
                "🤖 Didn't catch that — reply Y/N to an alert, text an order "
                "(e.g. 'place orthopedics consult'), or send a clinical update for the note.")
        return
    await S.emit("phys_order", {"text": t, "order": intent["order"]})
    await S.emit("order", {"name": f"{intent['order']} — order placed",
                           "detail": f"Free-text order by Dr. Ali via secure text · {TRAUMA_BAY}"})
    if intent.get("page") and intent.get("team"):
        body = (f"[To {intent['team']} on-call] Consult request from Dr. Ali, Trauma: "
                f"{patient_summary()}")
        page = await asyncio.to_thread(sms.send_sms, body)
        await S.emit("outbound_text", {"recipient": f"{intent['team']} on-call", **page})
    if sms.TELEGRAM_READY:
        ack = (f"✅ {intent['order']} placed."
               + (f" {intent['team']} on-call paged." if intent.get("page") and intent.get("team") else "")
               + f" [{TRAUMA_BAY}]")
        await asyncio.to_thread(sms.send_sms, ack)


async def execute_protocol(protocol: str):
    """Post-confirmation actions, per protocol profile:
    MTP/TXA: order + call · CT: orders only · NSGY: order + page consultant."""
    if protocol == "CT":
        from protocols import assess_ct
        regions = assess_ct(S.state)["regions"]  # only regions meeting criteria NOW
        for r in regions:
            await S.emit("order", {"name": f"CT {r} — order placed",
                                   "detail": "Priority imaging, travel when hemodynamically able"})
        return
    if protocol == "NSGY":
        await S.emit("order", {"name": "Emergent neurosurgery consult — order placed",
                               "detail": f"Severe TBI, GCS {S.state.gcs}, {TRAUMA_BAY}"})
        ct_head = ("CT head ordered" if ("CT" in S.confirmed and "head" in S.state.injury_regions)
                   else "CT head pending confirmation")
        page = (f"[To NSGY on-call attending] Emergent consult, {TRAUMA_BAY}, patient here now. "
                f"{S.state.age or '?'}yo {S.state.sex or ''}, "
                f"mechanism: {S.state.mechanism_detail or S.state.mechanism or 'unknown'} "
                f"+ blunt head trauma. Current findings: GCS {S.state.gcs}, "
                f"{'intubated, ' if any('intubat' in i.lower() for i in S.state.interventions) else ''}"
                f"{ct_head}. Requested by Dr. Ali, Trauma.")
        result = sms.send_sms(page)
        await S.emit("outbound_text", {"recipient": "NSGY on-call attending", **result})
        return
    if protocol == "MTP":
        await S.emit("order", {"name": "Massive Transfusion Protocol — activate",
                               "detail": "Balanced resuscitation 1:1:1 (PRBC:FFP:PLT)"})
        call = sms.place_call(
            "Blood Bank",
            f"This is Trauma Copilot calling on behalf of Dr. Ali. MTP has been activated "
            f"for {TRAUMA_BAY}. Patient is a 28-year-old male, penetrating chest trauma. "
            f"Please send the massive transfusion cooler to {TRAUMA_BAY} immediately.")
        await S.emit("call", call)
    elif protocol == "TXA":
        await S.emit("order", {"name": "Tranexamic acid 1g IV",
                               "detail": "Over 10 min, then 1g infusion over 8h (CRASH-2)"})
        call = sms.place_call(
            "Pharmacy",
            f"Trauma Copilot for {TRAUMA_BAY}: TXA 1 gram IV confirmed by Dr. Ali. "
            f"Please tube TXA to {TRAUMA_BAY} stat.")
        await S.emit("call", call)


async def run_demo():
    context = ""
    case = demo_case.CASES[S.case]
    for i, (speaker, line) in enumerate(case["transcript"]):
        if not S.running:
            return
        await S.emit("transcript", {"speaker": speaker, "line": line})
        S.transcript.append(f"{speaker}: {line}")

        # 1. LLM extracts facts (never decides eligibility)
        patch = await asyncio.to_thread(llm.extract, context, line)
        context += f"{speaker}: {line}\n"
        if patch:
            before = S.state.to_dict()
            S.state.merge(patch)
            after = S.state.to_dict()
            # Only surface fields that actually changed the patient file —
            # the log must stay concordant with the state, not the raw patch
            changed = {k: after[k] for k in patch if k in after and before.get(k) != after.get(k)}
            if changed:
                await S.emit("state", {"patch": changed, "state": after})

        # 2. Deterministic protocol logic decides
        for a in run_assessments(S.state):
            await S.emit("assessment", a)
            if a["met"] and a["protocol"] not in S.fired:
                S.fired.add(a["protocol"])
                await fire_protocol(a)

        await asyncio.sleep(LINE_INTERVAL)

    # 3. Predraft note + stage non-critical orders
    for o in case["staged"]:
        await S.emit("staged_order", o)
    note = await asyncio.to_thread(
        llm.draft_note, S.state.to_dict(), "\n".join(S.transcript), sorted(S.confirmed))
    await S.emit("note", {"markdown": note})
    S.running = False
    # Encounter wrap-up: surface every undecided critical action to the physician
    if S.pending():
        body = ("📋 Encounter wrap-up — still awaiting your decision: "
                + ", ".join(f"{p} (Y {p} / N {p})" for p in S.pending())
                + f". I'll keep following up. [{TRAUMA_BAY}]")
        result = await asyncio.to_thread(sms.send_sms, body)
        await S.emit("outbound_text", {"recipient": "Physician — outstanding items", **result})
    await S.emit("done", {})


REMIND_AFTER = float(os.environ.get("REMIND_AFTER", "45"))  # seconds
MAX_REMINDERS = 2


async def fire_protocol(a: dict):
    crit = ", ".join(f"{c['name']}: {c['value']}" for c in a["criteria"] if c["met"])
    icon = "🚨" if a.get("priority") == "critical" else "📋"
    body = (f"{icon} {a['label']} criteria met ({a['score_name']} {a['score']}/{a['max_score']}) "
            f"— {crit}. {a['action']}. Reply Y {a['protocol']} to confirm "
            f"or N {a['protocol']} to decline. [{TRAUMA_BAY}]")
    S.fire_times[a["protocol"]] = time.time()
    result = sms.send_sms(body)
    await S.emit("sms", {"protocol": a["protocol"], **result})


async def follow_up_loop():
    """Nothing falls through the cracks: unanswered alerts get reminded."""
    for _ in range(360):  # ~30 min cap
        if not S.running and not S.pending():
            return
        now = time.time()
        for p in S.pending():
            n = S.reminders.get(p, 0)
            if n < MAX_REMINDERS and now >= S.fire_times.get(p, now) + REMIND_AFTER * (n + 1):
                S.reminders[p] = n + 1
                body = (f"⏰ Follow-up {n + 1}: {p} still awaiting your decision — "
                        f"reply Y {p} to confirm or N {p} to decline. [{TRAUMA_BAY}]")
                result = await asyncio.to_thread(sms.send_sms, body)
                await S.emit("sms", {"protocol": p, "reminder": True, **result})
        await asyncio.sleep(5)
