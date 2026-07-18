# Trauma Copilot — 3-Minute Demo Run-of-Show

## Setup (do BEFORE judges arrive — the preflight checklist)

- [ ] Server running: `LINE_INTERVAL=2.5 python3 -m uvicorn app:app --port 8000`
      (2.5s pacing: live Claude extraction adds ~1.5s/line — rehearse and adjust)
- [ ] Badge reads **"Claude live · Telegram @TraumaCopilot_bot"** — if wifi dies,
      restart with `MOCK_LLM=1` (identical demo, no API)
- [ ] Phone: charged, Telegram open, notifications ON, everything else silenced
- [ ] **Tab 2**: fall case already run to completion (your specificity exhibit)
- [ ] **Tab 3**: handoff PDF from a practice run (backup if generation is slow)
- [ ] Browser zoomed for the room (Cmd/+), all other tabs and notifications closed
- [ ] DO NOT reload the page mid-demo (live events don't replay)

## The 3 minutes

**0:00–0:25 — The pain (you own this — speak as the trauma doc)**
> "When a crashing trauma patient rolls in, I am at the bedside — hands on the
> patient. The computer is across the room. Every critical protocol — massive
> transfusion, TXA — is time-critical: TXA loses effectiveness every 15 minutes
> it's delayed. Today, activating any of them means leaving my patient, or
> shouting orders and hoping. And at handoff, things fall through the cracks.
> Ambient AI scribes listen and write notes. Ours listens and **acts**."

**0:25 — CLICK ▶ INCOMING PATIENT (stab case) — keep talking over the stream**
> "This is a synthetic EMS handoff streaming in. Claude extracts facts —
> watch the patient file build. But here's the key design choice: the model
> never decides. Every protocol — the ABC score for massive transfusion,
> CRASH-2 for TXA — is deterministic, auditable code. The AI reads; the
> rules decide; **I** authorize."

**~0:50 — phone buzzes (MTP), hold it up**
> "Criteria met — it texts *me*. I reply 'yeah'—" *(type: yeah)* "—and watch:
> order placed, blood bank called with my bay number. I never left the bedside."

**~1:10 — TXA fires → DECLINE it from your phone (type: no)**
> "And I stay in command — I say no, and no order happens. It's a copilot,
> not an autopilot." *(point at the grayed-out card)*

**~1:30 — head trauma disclosed → CT card; GCS drops to 7 → NSGY fires**
> "New information — bystanders report head trauma. CT head stages. Now his
> GCS crashes — neurosurgery criteria met. I confirm—" *(yes nsgy)* "—and the
> on-call neurosurgeon is paged with everything: mechanism, GCS, intubation,
> CT status, my bay number. That page writes itself from the patient file."

**~2:05 — demo ends: note drafted, staged orders. CLICK SIGN.**
> "Encounter over. My note is pre-drafted. Non-urgent orders — PT, RT, labs —
> staged silently; one click signs them. And that click just sent handoff pages
> to the charge nurse and bedside nurse—" *(show Telegram: PDF arrives)*
> "—with a pre-populated nursing record. Chart-ready, marked draft, verified
> by humans."

**~2:40 — flip to Tab 2 (completed fall case)**
> "Last thing — the same agent watched an 82-year-old with a stable hip
> fracture. Zero alerts. It knows when to do *nothing*. That's what makes an
> alarm trustworthy."

**~2:55 — close**
> "Deterministic rules, physician-gated actions, full audit trail — open
> source, MIT licensed, built today on Claude."

## Q&A crib sheet

- **"What if the model hallucinates?"** — The model only extracts facts; eligibility
  is deterministic code, every criterion is displayed with its source value, and
  nothing critical executes without my explicit yes. We caught a real extraction
  error in testing (ETA misread as injury time) — the transparent criteria cards
  made it instantly visible and it was a one-line fix. That's the architecture working.
- **"Are these validated rules?"** — ABC score and CRASH-2 are real, published
  criteria; our implementations are demo simplifications, not clinically validated.
  The architecture is the point: any validated rule set drops into the same engine.
- **"HIPAA / privacy?"** — Runs locally; synthetic data only; production would use
  BAA-covered APIs and hospital-approved messaging instead of Telegram.
- **"Why not in the EHR?"** — It should be — order staging maps to FHIR order
  hooks. The bedside problem is exactly that the EHR is across the room.
- **"What's the LLM actually doing?"** — Three jobs: transcript→structured facts,
  free-text physician orders→intents, note/handoff drafting. Zero eligibility decisions.
- **"Scale of the pain?"** — Documentation and coordination overhead touches every
  ED visit; trauma protocol delays have measurable mortality costs (e.g. TXA's
  time-dependence in CRASH-2). Ambient scribes are already mainstream — action is
  the obvious, unclaimed next step.

## Timing insurance

- Running long → skip the decline beat (~15s) and the fall tab (~15s); never skip
  the phone confirm or the handoff PDF.
- Alert hasn't buzzed yet → keep narrating the criteria cards; they visibly
  accumulate toward threshold, which *is* the story.
- Telegram hiccup → the on-screen phone panel shows identical content; say
  "normally this is on my phone — here's the same thing" and use the UI buttons.
