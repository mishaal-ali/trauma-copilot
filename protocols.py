"""Deterministic protocol logic. The LLM extracts facts; THIS code decides eligibility.

Safety design: criteria are transparent, auditable, and never hallucinated.
"""
from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class PatientState:
    age: Optional[int] = None
    sex: Optional[str] = None
    trauma_level: Optional[int] = None       # ACS tiered activation: 1 (full) | 2 (limited) | 3 (evaluation)
    mechanism: Optional[str] = None          # "penetrating" | "blunt"
    mechanism_detail: Optional[str] = None   # e.g. "stab wound left chest"
    sbp: Optional[int] = None
    dbp: Optional[int] = None
    hr: Optional[int] = None
    rr: Optional[int] = None
    spo2: Optional[int] = None
    gcs: Optional[int] = None
    fast_positive: Optional[bool] = None
    minutes_since_injury: Optional[int] = None
    active_hemorrhage: Optional[bool] = None
    head_injury: Optional[bool] = None
    injury_regions: list = field(default_factory=list)        # head|chest|abdomen|pelvis|spine
    blunt_injury_regions: list = field(default_factory=list)  # subset with blunt mechanism
    injuries: list = field(default_factory=list)
    interventions: list = field(default_factory=list)
    allergies: list = field(default_factory=list)

    def merge(self, patch: dict):
        for k, v in patch.items():
            if v is None or not hasattr(self, k):
                continue
            if k == "mechanism_detail" and self.mechanism_detail:
                continue  # first description wins
            if k == "trauma_level" and self.trauma_level is not None:
                setattr(self, k, min(self.trauma_level, int(v)))  # upgrades only (1 = highest)
                continue
            if k in ("injuries", "interventions", "allergies", "injury_regions",
                     "blunt_injury_regions"):
                for item in v:
                    if item not in getattr(self, k):
                        getattr(self, k).append(item)
            else:
                setattr(self, k, v)

    def to_dict(self):
        return asdict(self)


def shock_index(s: PatientState) -> Optional[float]:
    if s.hr and s.sbp:
        return round(s.hr / s.sbp, 2)
    return None


def assess_mtp(s: PatientState) -> dict:
    """ABC score (Assessment of Blood Consumption). Score >= 2 -> activate MTP."""
    criteria = [
        {"name": "Penetrating mechanism", "met": s.mechanism == "penetrating",
         "known": s.mechanism is not None,
         "value": s.mechanism or "unknown"},
        {"name": "SBP ≤ 90 mmHg", "met": s.sbp is not None and s.sbp <= 90,
         "known": s.sbp is not None,
         "value": f"{s.sbp} mmHg" if s.sbp else "unknown"},
        {"name": "HR ≥ 120 bpm", "met": s.hr is not None and s.hr >= 120,
         "known": s.hr is not None,
         "value": f"{s.hr} bpm" if s.hr else "unknown"},
        {"name": "FAST positive", "met": s.fast_positive is True,
         "known": s.fast_positive is not None,
         "value": "positive" if s.fast_positive else ("negative" if s.fast_positive is False else "pending")},
    ]
    score = sum(c["met"] for c in criteria)
    si = shock_index(s)
    return {
        "protocol": "MTP",
        "label": "Massive Transfusion Protocol",
        "score_name": "ABC score",
        "score": score,
        "max_score": 4,
        "threshold": 2,
        "met": score >= 2,
        "criteria": criteria,
        "supporting": f"Shock index {si} (>0.9 concerning)" if si else None,
        "priority": "critical",
        "action": "Activate MTP — notify blood bank, initiate balanced resuscitation 1:1:1",
    }


def assess_txa(s: PatientState) -> dict:
    """CRASH-2 criteria: within 3h of injury AND (SBP<90 or HR>110) or significant hemorrhage risk."""
    within_3h = s.minutes_since_injury is not None and s.minutes_since_injury <= 180
    hemodynamic = (s.sbp is not None and s.sbp < 90) or (s.hr is not None and s.hr > 110)
    hemorrhage = s.active_hemorrhage is True or hemodynamic
    criteria = [
        {"name": "Within 3h of injury", "met": within_3h,
         "known": s.minutes_since_injury is not None,
         "value": f"{s.minutes_since_injury} min ago" if s.minutes_since_injury is not None else "unknown"},
        {"name": "SBP < 90 or HR > 110", "met": hemodynamic,
         "known": s.sbp is not None or s.hr is not None,
         "value": f"SBP {s.sbp}, HR {s.hr}"},
        {"name": "Significant hemorrhage / risk", "met": hemorrhage,
         "known": s.active_hemorrhage is not None or hemodynamic,
         "value": "yes" if hemorrhage else "not established"},
    ]
    met = within_3h and hemorrhage
    return {
        "protocol": "TXA",
        "label": "Tranexamic Acid (CRASH-2)",
        "score_name": "CRASH-2 criteria",
        "score": sum(c["met"] for c in criteria),
        "max_score": 3,
        "threshold": 3,
        "met": met,
        "criteria": criteria,
        "supporting": "1g IV over 10 min, then 1g over 8h" if met else None,
        "priority": "critical",
        "action": "Give TXA 1g IV bolus over 10 min, then 1g infusion over 8h",
    }


CT_REGIONS = ["head", "chest", "abdomen", "pelvis", "spine"]


def assess_ct(s: PatientState) -> dict:
    """Region + severity gated CT triage. Confirm-gated order; no call needed.

    head:               any head trauma + GCS < 15 (fires immediately)
    chest/abd/pelvis/spine: BLUNT trauma to that region + (SBP < 90 or HR > 110)
    Penetrating torso trauma is deliberately excluded — that's an OR decision,
    not a scanner decision.
    """
    unstable = (s.sbp is not None and s.sbp < 90) or (s.hr is not None and s.hr > 110)
    vit = f"SBP {s.sbp}, HR {s.hr}"
    head_trauma = s.head_injury is True or "head" in s.injury_regions
    gcs_lt15 = s.gcs is not None and s.gcs < 15

    eligible = []
    criteria = []

    head_met = head_trauma and gcs_lt15
    criteria.append({"name": "CT head — head trauma + GCS < 15", "met": head_met,
                     "known": head_trauma or s.gcs is not None,
                     "value": (f"head trauma, GCS {s.gcs}" if head_trauma and s.gcs is not None
                               else ("no head trauma reported" if not head_trauma
                                     else "GCS unknown"))})
    if head_met:
        eligible.append("head")

    for r in ("chest", "abdomen", "pelvis", "spine"):
        # a region is blunt if tagged so, OR the overall mechanism is blunt
        blunt = r in s.blunt_injury_regions or (r in s.injury_regions and s.mechanism == "blunt")
        met = blunt and unstable
        criteria.append({"name": f"CT {r} — blunt {r} trauma + SBP<90 or HR>110",
                         "met": met,
                         "known": blunt or unstable,
                         "value": (vit if blunt else f"no blunt {r} trauma reported")})
        if met:
            eligible.append(r)

    return {
        "protocol": "CT",
        "label": "CT Imaging Triage",
        "score_name": "indicated",
        "score": len(eligible),
        "max_score": len(CT_REGIONS),
        "threshold": 1,
        "met": len(eligible) > 0,
        "criteria": criteria,
        "supporting": None,
        "priority": "important",
        "action": ("Order " + ", ".join(f"CT {r}" for r in eligible)) if eligible else "",
        "regions": eligible,
    }


def assess_nsgy(s: PatientState) -> dict:
    """Head injury + GCS < 8 -> emergent neurosurgery consult."""
    head = s.head_injury is True or "head" in s.injury_regions
    gcs_low = s.gcs is not None and s.gcs < 8
    criteria = [
        {"name": "Head injury", "met": head,
         "known": s.head_injury is not None or bool(s.injury_regions),
         "value": "yes" if head else "not reported"},
        {"name": "GCS < 8", "met": gcs_low,
         "known": s.gcs is not None,
         "value": f"GCS {s.gcs}" if s.gcs is not None else "unknown"},
    ]
    return {
        "protocol": "NSGY",
        "label": "Neurosurgery Consult",
        "score_name": "criteria",
        "score": sum(c["met"] for c in criteria),
        "max_score": 2,
        "threshold": 2,
        "met": head and gcs_low,
        "criteria": criteria,
        "supporting": "Severe TBI — airway protection, avoid hypotension/hypoxia",
        "priority": "critical",
        "action": "Emergent NSGY consult — page on-call attending with patient details",
    }


ASSESSMENTS = [assess_mtp, assess_txa, assess_ct, assess_nsgy]


def run_assessments(s: PatientState) -> list[dict]:
    return [fn(s) for fn in ASSESSMENTS]
