"""Scripted synthetic demo cases — all fictional patients.

Three cases chosen to demonstrate sensitivity AND specificity:
  stab: penetrating chest + blunt TBI  -> MTP, TXA, CT head, NSGY (the full arc)
  mvc:  blunt polytrauma, GCS 15       -> MTP (no penetrating!), TXA, CT chest/abd/pelvis, NO NSGY
  fall: stable ground-level fall       -> NO critical alerts at all (negative control)
"""

STAB_TRANSCRIPT = [
    ("EMS", "Medic 14, two minutes out, requesting a Level 1 trauma activation."),
    ("EMS", "28-year-old male, single stab wound to the left chest, found on scene diaphoretic and pale."),
    ("EMS", "Penetrating injury, left anterior chest around the fifth intercostal space, dressing applied, wound was actively bleeding on scene."),
    ("EMS", "He's awake but drowsy, GCS 13 en route."),
    ("EMS", "Heart rate has been running 128, respirations 24, sats 91 on a non-rebreather."),
    ("EMS", "Last blood pressure 84 over 50, we've got one 18-gauge in the right AC, 500 of saline running."),
    ("MD", "Copy. On arrival let's get him on the monitor, second large-bore IV, and hang blood instead of more crystalloid."),
    ("EMS", "Bystanders say the stabbing happened about 35 minutes ago, single assailant, one wound identified."),
    ("EMS", "Pulling in now — patient's coming through the doors to Trauma Bay 2."),
    ("MD", "Team, this is a penetrating chest trauma, hypotensive and tachycardic. Starting the primary survey now."),
    ("MD", "FAST exam... I've got free fluid in the LUQ and a positive pericardial view. FAST is positive."),
    ("MD", "Airway's intact for now, breath sounds decreased on the left. Let's set up for a left chest tube."),
    ("EMS", "One more thing — bystanders say he was also beaten before the stabbing, several blows to the head. He's got a boggy scalp hematoma over the left temple."),
    ("MD", "Copy. He'll need imaging when he can travel — flag that for me."),
    ("MD", "GCS just dropped to 7, he's posturing on the left side. We're intubating now."),
    ("MD", "Tube's passed, end-tidal confirmed, sats coming up on the vent."),
    ("MD", "Page surgery, he likely needs the OR. Keep the pressure on that wound."),
]

MVC_TRANSCRIPT = [
    ("EMS", "Rescue 7, five minutes out, requesting a Level 2 trauma activation for a high-speed MVC."),
    ("EMS", "45-year-old female, restrained driver, head-on collision with intrusion, prolonged extrication."),
    ("EMS", "The crash was about 40 minutes ago — extrication took a while."),
    ("EMS", "She's alert and oriented, GCS 15 throughout, denies hitting her head."),
    ("EMS", "Complaining of belly and pelvic pain, seatbelt sign across the abdomen."),
    ("EMS", "There's bruising over the left chest wall from the seatbelt as well, sore with breathing."),
    ("EMS", "BP 88 over 60, heart rate 118, sats 97 on room air, respirations 22."),
    ("MD", "Copy — with that pressure she meets physiologic criteria. Upgrade to Level 1 trauma. Two large-bore IVs on arrival and keep her warm."),
    ("MD", "Primary survey: airway patent, breathing shallow but clear, belly is tender with guarding."),
    ("MD", "FAST exam... free fluid in the RUQ. FAST is positive."),
    ("MD", "She stays awake and talking. Let's keep pressure up and move quickly."),
    ("MD", "Type and cross, and call ahead to CT — she needs scans as soon as she's stable enough."),
]

FALL_TRANSCRIPT = [
    ("EMS", "Unit 3, Level 3 trauma, ETA four minutes."),
    ("EMS", "82-year-old male, mechanical fall from standing at home, onto his right side."),
    ("EMS", "He denies hitting his head, no loss of consciousness, family witnessed the whole thing."),
    ("EMS", "Complaining of right hip pain, otherwise no complaints."),
    ("EMS", "Vitals are stable: BP 142 over 80, heart rate 84, sats 96, respirations 16."),
    ("EMS", "He's alert and oriented, GCS 15, moving all extremities except limited right hip."),
    ("MD", "Copy. Sounds like a hip — gentle transfer, keep him comfortable."),
    ("MD", "Exam: right leg shortened and externally rotated, neurovascularly intact distally."),
    ("MD", "No head strike, no anticoagulants per the family. We'll get a hip and pelvis film."),
    ("MD", "Let's get him something for pain and consult ortho once imaging is back."),
]

_COMMON_STAGED = [
    {"name": "PT consult — early mobility evaluation", "category": "consult"},
    {"name": "RT consult — airway clearance / vent management", "category": "consult"},
]

CASES = {
    "stab": {
        "label": "28M — stabbing + head trauma (full arc)",
        "transcript": STAB_TRANSCRIPT,
        "staged": _COMMON_STAGED + [
            {"name": "Type & crossmatch 4 units", "category": "lab"},
            {"name": "CBC, coags, fibrinogen, lactate, ABG", "category": "lab"},
            {"name": "Portable CXR (post chest tube)", "category": "imaging"},
            {"name": "Emergent trauma surgery consult", "category": "consult"},
            {"name": "Tetanus prophylaxis", "category": "med"},
            {"name": "Fentanyl 50mcg IV PRN pain", "category": "med"},
        ],
    },
    "mvc": {
        "label": "45F — high-speed MVC, blunt polytrauma",
        "transcript": MVC_TRANSCRIPT,
        "staged": _COMMON_STAGED + [
            {"name": "Type & crossmatch 2 units", "category": "lab"},
            {"name": "CBC, coags, lactate, urinalysis, pregnancy test", "category": "lab"},
            {"name": "Trauma surgery consult", "category": "consult"},
            {"name": "Tetanus prophylaxis", "category": "med"},
        ],
    },
    "fall": {
        "label": "82M — ground-level fall, stable (watch: no alerts)",
        "transcript": FALL_TRANSCRIPT,
        "staged": _COMMON_STAGED + [
            {"name": "X-ray right hip + pelvis", "category": "imaging"},
            {"name": "CBC, BMP, type & screen (pre-op)", "category": "lab"},
            {"name": "Orthopedics consult (routine)", "category": "consult"},
            {"name": "Acetaminophen 1g IV", "category": "med"},
            {"name": "Fall-risk precautions + case management", "category": "nursing"},
        ],
    },
}

DEFAULT_CASE = "stab"

# Backward-compatible aliases (used by tests / older code paths)
TRANSCRIPT = STAB_TRANSCRIPT
STAGED_ORDERS = CASES["stab"]["staged"]
