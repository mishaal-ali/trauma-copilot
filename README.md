# 🩸 Trauma Copilot

Agentic workflow for trauma resuscitation: an ambient transcript streams in, Claude
extracts structured facts, **deterministic code** evaluates protocol criteria
(MTP via ABC score, TXA via CRASH-2), and critical actions gate on a physician
text confirmation before orders fire and calls go out. Non-critical orders are
staged silently; a note + plan is predrafted for one-click sign.

## Architecture (maps to Anthropic's "Building Effective Agents")

- **Prompt chaining with gates**: transcript line → LLM extraction → deterministic
  protocol check → human-in-the-loop gate (SMS confirm) → action.
- **Routing**: critical (text + call) vs non-critical (staged, sign at computer).
- **Safety story**: the LLM never decides eligibility — it only extracts facts.
  Criteria math is auditable Python. Physician confirms every critical action.

## Run

```bash
cd trauma-copilot
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
uvicorn app:app --port 8000
# open http://localhost:8000, click "Incoming Patient"
```

**Offline / wifi-died fallback:** `MOCK_LLM=1 uvicorn app:app --port 8000`
(regex extraction tuned to the demo case — pixel-identical demo, no API).

**Pacing:** `LINE_INTERVAL=3.5` seconds per transcript line.

## Configuration

Copy `.env.example` to `.env` and fill in what you have. `.env` is gitignored —
credentials never enter the repo. Everything degrades gracefully: no API key →
mock LLM; no Twilio creds (or a Twilio error mid-demo) → simulated SMS.

## Real SMS (optional, ~10 min)

1. Sign up at twilio.com (free trial) → get a trial phone number
2. Trial accounts can only text **verified** numbers — verify your cell under
   Phone Numbers → Verified Caller IDs
3. Put `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM` (the Twilio
   number), and `PHYSICIAN_PHONE` (your cell) in `.env`, restart the server

Outbound texts now hit your real phone (trial texts are prefixed with a Twilio
notice). To confirm by *replying* "Y MTP" from your phone: `ngrok http 8000`,
then set the Twilio number's SMS webhook to `https://<ngrok-url>/sms-reply`.
The UI Confirm button always works regardless — use it as the demo fallback.

## Contributing / License

MIT — see LICENSE. Prototype only; not a medical device (see LICENSE rider).

## Demo case

28M, single stab wound left chest, 35 min post-injury. Criteria accumulate live:
MTP fires at ABC 2/4 (penetrating + HR 128), climbs to 4/4 with hypotension and
positive FAST; TXA fires when the 3h window is established. All synthetic data.

⚠️ Hackathon prototype. Not a medical device; not for clinical use.
