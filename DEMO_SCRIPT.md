# Trauma Copilot — 3-Minute Demo Run-of-Show

## Framing (the one idea judges must leave with)

**What's on screen is the BACKSTAGE view — the engine room.** The physician never
looks at this screen. The physician's entire interface is: **texts on their phone
and a finished note in the EHR.** The server runs locally on hospital hardware;
in production, inference runs through HIPAA-eligible endpoints or on-prem models —
audio and patient data never leave the institution's control.

## The numbers (memorize these three)

- **TXA**: survival benefit falls **~10% for every 15 minutes of delay**; zero
  benefit after 3 hours (CRASH-2 / Lancet pooled analysis)
- **MTP**: **every 1 minute** of delay from activation to blood-cooler arrival
  raises odds of death **5%** (PROPPR subanalysis, *J Trauma*, "Every minute counts")
- **Handoffs**: up to **80% of serious medical errors** involve communication
  failures, especially handoffs; handoff failure is a root cause in roughly
  **two-thirds of sentinel events** (Joint Commission)

## Setup (preflight — before judges arrive)

- [ ] Server: `LINE_INTERVAL=2.5 python3 -m uvicorn app:app --port 8000`
- [ ] Badge reads **"Claude live · Telegram @TraumaCopilot_bot"** (wifi dies → `MOCK_LLM=1`)
- [ ] Phone charged, Telegram open, all else silenced
- [ ] Tab 2: fall case pre-run to completion · Tab 3: a practice-run handoff PDF
- [ ] Browser zoomed for the room; never reload the page mid-run

## The 3 minutes

**0:00–0:30 — The pain (your clinical voice, no slides)**
> "Trauma is messy workflows and brutal handoffs. Sometimes we get two minutes'
> notice before a dying patient arrives, and the protocols that save them are
> viciously time-critical: TXA loses 10% of its survival benefit every 15
> minutes. Massive transfusion — every single minute of delay raises odds of
> death by 5%. And when the resus is over, handoff failures contribute to
> two-thirds of the most serious preventable events in hospitals. The tools we
> have make ME the messenger, the order-enterer, and the scribe — while my
> hands are supposed to be on the patient."

**0:30 — CLICK ▶ INCOMING PATIENT — then frame the screen**
> "What you're watching is the *backstage* view — I never look at this. My
> interface is my phone and, later, a finished note. This transcript starts
> where care actually starts: the EMS radio call, minutes before arrival.
> Claude extracts facts — nothing else. The facts are then run against
> society-guideline logic in plain code: the ABC score for massive
> transfusion, CRASH-2 criteria for TXA. The model reads. The rules decide.
> **I** authorize."

**~0:55 — phone buzzes (MTP) while EMS is still driving — hold the phone up**
> "Criteria met off the radio call alone. It texts me — I say 'yeah' —
> *(type: yeah)* — order placed, blood bank called with my bay number.
> **The patient hasn't arrived yet.** The cooler will be waiting for him.
> Remember: five percent per minute. We just bought those minutes back."

**~1:15 — TXA fires → confirm too (or DECLINE to show command: type "no")**
> "TXA — inside its three-hour window, drawn up before the doors open.
> And if I disagree, I text 'no' and nothing happens. Copilot, not autopilot."

**~1:25 — 'Pulling in now' line crosses — patient arrives. Bay phase begins.**
> "Now he's here — and it keeps listening as the story evolves."

**~1:40 — head trauma revealed → CT fires (**DELIBERATELY IGNORE IT**);
GCS crashes to 7 → NSGY fires → confirm NSGY**
> "New info: he was also beaten. CT head stages by rule — head trauma plus
> GCS under 15. I'm busy — I ignore that text. Remember it. Then his GCS
> crashes. Neurosurgery criteria met — I confirm, and the on-call
> neurosurgeon's page writes itself: mechanism, GCS, intubation, CT status,
> bay number. No garbled phone chain."

**~2:05 — THE GAP CHECK — encounter ends; wrap-up text arrives (hold phone up)**
> "The resus is over — and look: the agent runs a gap assessment. That CT I
> ignored? 'Still awaiting your decision.' Nothing falls through the cracks —
> it keeps following up until I say yes or no. In a specialty where dropped
> items kill people, the agent is the one who never forgets."
> *(type: yes ct — order places live)*

**~2:20 — THE NURSE HANDOFF — note drafted, staged orders. CLICK SIGN.**
> "My note is drafted — that's what lives in the EHR. PT, RT, labs staged —
> one click signs them, and that click launches the handoff: pages to the
> admitting charge nurse and bedside nurse with acuity — Level 1 trauma,
> intubated, GCS, lines, chest tube — plus a pre-populated nursing record —"
> *(show the PDF landing in Telegram)* "— handoff failures drive two-thirds
> of sentinel events. This attacks that with structure. Every field marked
> draft, verified by humans."

**~2:45 — flip to Tab 2 (fall case, completed, zero alerts)**
> "And the same agent watched a stable 82-year-old with a hip fracture — total
> silence. It knows when to do nothing. That's what makes its alarms mean
> something."

**~2:55 — close**
> "Deterministic guideline logic, physician-gated actions, local deployment,
> full audit trail. Open source, MIT, built today on Claude."

## Q&A crib sheet

- **Hallucination?** Model only extracts facts; eligibility is deterministic,
  criteria are displayed with source values; nothing critical fires without my
  yes. In testing the model once misread an EMS ETA as injury time — the
  transparent criteria card exposed it instantly; one-line fix. Architecture
  working as designed.
- **Validated rules?** ABC and CRASH-2 are published, widely used criteria; our
  implementations are demo simplifications, not validated devices. The point is
  the architecture — validated rule sets drop straight in.
- **Privacy/HIPAA?** Local server; synthetic data only today; production =
  BAA-covered or on-prem inference, hospital messaging instead of Telegram.
- **Why not in the EHR?** It belongs there — order staging maps to FHIR order
  hooks. The bedside problem is precisely that the EHR is across the room.
- **What does the LLM actually do?** Extract transcript facts; parse physician
  free-text orders; draft note + handoff. Zero eligibility decisions.
- **Scale?** Every trauma activation in every ED, every day — plus the handoff
  problem generalizes to all of inpatient medicine.

## Timing insurance

- Running long → drop the decline beat and the fall tab. NEVER drop: the
  pre-arrival MTP confirm, the gap check, or the handoff PDF — those three
  are the demo.
- The gap check requires NO extra time: it exists because you ignored the CT
  text at 1:40. Don't accidentally confirm CT early or the wrap-up will be
  empty — if that happens, say "and had I left anything undecided, it would
  chase me for it" and move on.
- Alert late → narrate criteria accumulating ("watch it build toward
  threshold — that IS the system thinking, out loud").
- Telegram hiccup → the on-screen phone panel is identical; use UI buttons:
  "normally this is on my phone."

## Sources

- CRASH-2 collaborators, *Lancet* 2010; pooled analysis *Lancet* 2018 —
  TXA benefit −10%/15 min delay (lshtm.ac.uk "Every minute counts")
- Meyer DE et al., *J Trauma Acute Care Surg* 2017 — "Every minute counts:
  time to delivery of initial massive transfusion cooler and its impact on
  mortality" (PROPPR subanalysis; +5% odds of mortality per minute)
- Joint Commission Sentinel Event Alert 58 — inadequate handoff communication;
  ~80% of serious errors involve communication lapses
