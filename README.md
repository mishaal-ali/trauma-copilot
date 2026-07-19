# 🩸 Trauma Copilot

A trauma care coordination agent that listens from the first EMS call until the
patient leaves the trauma bay. It executes time-critical protocols with
physician approval, closes gaps in care before they become misses, and
completes structured handoffs between the trauma team and the inpatient team.

## The problem

Trauma care is time-critical and coordination-heavy:

- TXA loses ~10% of its survival benefit for every 15 minutes of delay
  (CRASH-2 pooled analysis)
- Every minute of delay in massive transfusion delivery raises odds of death
  by ~5% (PROPPR subanalysis, *J Trauma* 2017)
- Communication failures — especially handoffs — contribute to up to 80% of
  serious medical errors (Joint Commission)

During a resuscitation, the physician's hands should be on the patient — but
the tools of coordination (orders, pages, phone calls, documentation) live in
a workstation across the room.

## How it works

```
EMS radio / trauma bay audio
        │  each utterance
        ▼
Claude — fact extraction        (facts only, never decisions)
        ▼
Patient state                   (vitals · mechanism · regions · times · activation level)
        ▼
Deterministic protocol engine   (ABC score → MTP · CRASH-2 → TXA ·
        │                        region+severity rules → CT · GCS<8 → NSGY)
        ├── criteria met → text physician → reply "Y"/"N" → orders placed,
        │                  blood bank called, consultants paged
        └── routine → orders staged for one-click signature
        ▼
Encounter end → gap assessment (undecided items chased until answered),
draft note, nurse handoff pages + pre-populated charting PDF
```

Design principles: the model extracts and drafts; deterministic, auditable
rules decide protocol eligibility; the physician authorizes every critical
action. The server runs locally.

The interface shown in the browser is the *backstage* view. The physician-facing
surface is a phone (texts, reply-to-confirm, free-text orders and updates) and
the generated note.

## Quickstart

1. Clone the repository and enter it:
   ```bash
   git clone https://github.com/mishaal-zimma/trauma-copilot.git
   cd trauma-copilot
   ```
2. Install dependencies:
   ```bash
   python3 -m pip install --user -r requirements.txt
   ```
3. Create the config file:
   ```bash
   cp .env.example .env
   ```
4. Add an Anthropic API key to `.env` (`ANTHROPIC_API_KEY=...`).
   Leave it blank to run in offline mock mode (regex extraction, no API calls).
5. Start the server:
   ```bash
   python3 -m uvicorn app:app --port 8000
   ```
6. Open http://localhost:8000, choose a demo case, and click **▶ Incoming Patient**.

`LINE_INTERVAL` in `.env` controls seconds between transcript lines.

## Real phone alerts via Telegram (optional)

1. In Telegram, message **@BotFather** → `/newbot` → copy the bot token
2. Add `TELEGRAM_BOT_TOKEN=<token>` to `.env`
3. Open the new bot in Telegram and press **Start** (or send any message)
4. Restart the server — the header badge shows the connected bot

Alerts now arrive in Telegram. Replying works in natural language:
`yes` / `yeah` / `y mtp` confirms, `no` / `n txa` declines, free text like
`place orthopedics consult` places orders and pages the team, and clinical
updates (e.g. `chest tube output 200`) are charted into the note. A Twilio SMS
path is also included (`.env.example`); note that Twilio trial accounts block
custom message bodies.

## Demo cases

| Case | Fires | Demonstrates |
|---|---|---|
| 28M stabbing + head trauma | MTP, TXA, CT head, NSGY | Full arc: pre-arrival activation → GCS crash → handoff |
| 45F high-speed MVC | MTP, TXA, CT chest/abd/pelvis | Blunt criteria; Level 2→1 upgrade; no false NSGY |
| 82M ground-level fall | none | Specificity — no alerts for a stable patient |

All patients are synthetic.

## Safety design

- Protocol eligibility is deterministic code, not model output; every criterion
  is displayed with its source value
- No critical action executes without explicit physician confirmation;
  physician-initiated orders execute immediately (the physician *is* the authorization)
- Unanswered alerts trigger follow-ups and an end-of-encounter gap assessment
- All generated documents are marked DRAFT and require clinician verification
- ABC and CRASH-2 are published criteria, but the implementations here are
  demonstration simplifications and are **not clinically validated**

## License

MIT — see [LICENSE](LICENSE).

⚠️ **This is a hackathon prototype, not a medical device.** It is not FDA
cleared or approved and must not be used to direct patient care.
