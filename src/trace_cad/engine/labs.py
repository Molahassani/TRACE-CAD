"""Optional laboratory route: one question + CBC/diff, iron, LFT, RFT.

The strategy gate recommends against this route for this vignette, but the
competition allows it, so the system supports it explicitly and records the
override. Thresholds are common adult reference limits and must be replaced
by the local laboratory's ranges.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .kb import KnowledgeBase

LAB_EVIDENCE = ("AAFP-2023-SYNCOPE.s2", "AAFP-2017-SYNCOPE.s1")
UNITS = {
    "hb": "g/dL",
    "mcv": "fL",
    "wbc": "10^9/L",
    "platelets": "10^9/L",
    "neutrophils": "10^9/L",
    "lymphocytes": "10^9/L",
    "monocytes": "10^9/L",
    "eosinophils": "10^9/L",
    "basophils": "10^9/L",
    "ferritin": "ng/mL",
    "tsat": "%",
    "alt": "U/L",
    "ast": "U/L",
    "alp": "U/L",
    "albumin": "g/dL",
    "bilirubin": "mg/dL",
    "creatinine": "mg/dL",
    "egfr": "mL/min/1.73m2",
    "sodium": "mmol/L",
    "potassium": "mmol/L",
    "serum_iron": "µg/dL",
    "tibc": "µg/dL",
    "urea": "mg/dL",
}
UNIT_CONVERSIONS = {("hb", "g/L"): 0.1, ("creatinine", "µmol/L"): 1 / 88.4, ("ferritin", "µg/L"): 1.0}


class LabObservation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    test_id: str
    value: float | str
    unit: str | None = None
    reference_low: float | None = Field(default=None, allow_inf_nan=False)
    reference_high: float | None = Field(default=None, allow_inf_nan=False)
    collection_time: datetime | None = None
    laboratory_flag: Literal["low", "high", "critical", "normal", "unknown"] = "unknown"
    sample_quality: Literal["acceptable", "unknown", "unsuitable"] = "unknown"

    @field_validator("value", mode="before")
    @classmethod
    def reject_boolean_reading(cls, value):
        if isinstance(value, bool):
            raise ValueError("A boolean is not a laboratory result")
        return value

    @model_validator(mode="after")
    def valid_limits(self) -> LabObservation:
        if self.test_id not in UNITS:
            raise ValueError(f"Unknown panel analyte: {self.test_id}")
        if isinstance(self.value, float) and (not isfinite(self.value) or self.value < 0):
            raise ValueError("Invalid laboratory result")
        if self.test_id == "tsat" and isinstance(self.value, float) and self.value > 100:
            raise ValueError("TSAT must be between 0 and 100%")
        if (
            self.reference_low is not None
            and self.reference_high is not None
            and self.reference_low > self.reference_high
        ):
            raise ValueError("Invalid laboratory reference interval")
        return self

    def canonical_value(self) -> float | None:
        if self.sample_quality == "unsuitable" or not isinstance(self.value, float) or not self.unit:
            return None
        if self.unit == UNITS[self.test_id]:
            return self.value
        factor = UNIT_CONVERSIONS.get((self.test_id, self.unit))
        return self.value * factor if factor is not None else None

    def interval_position(self) -> str:
        if not isinstance(self.value, float) or self.canonical_value() is None:
            return "requires_review"
        if self.reference_low is not None and self.value < self.reference_low:
            return "below_reported_interval"
        if self.reference_high is not None and self.value > self.reference_high:
            return "above_reported_interval"
        if self.reference_low is None and self.reference_high is None:
            return "requires_review"
        return "within_reported_interval"


@dataclass(frozen=True)
class LabFinding:
    id: str
    label_fa: str
    basis: str
    category: str = "clinical_screen"
    analytes: tuple[str, ...] = ()
    severity: str | None = None


@dataclass(frozen=True)
class LabResults:
    sex: str = "unknown"  # male | female | unknown
    hb: float | None = None  # g/dL
    mcv: float | None = None  # fL
    wbc: float | None = None  # 10^9/L
    platelets: float | None = None  # 10^9/L
    ferritin: float | None = None  # ng/mL
    tsat: float | None = None  # %
    alt: float | None = None  # U/L
    ast: float | None = None  # U/L
    bilirubin: float | None = None  # mg/dL
    creatinine: float | None = None  # mg/dL
    egfr: float | None = None  # mL/min/1.73m2
    sodium: float | None = None  # mmol/L
    potassium: float | None = None  # mmol/L

    neutrophils: float | None = None  # absolute 10^9/L
    lymphocytes: float | None = None
    monocytes: float | None = None
    eosinophils: float | None = None
    basophils: float | None = None
    serum_iron: float | None = None  # µg/dL
    tibc: float | None = None  # µg/dL
    alp: float | None = None  # U/L
    albumin: float | None = None  # g/dL
    urea: float | None = None  # mg/dL
    observations: tuple[LabObservation, ...] = ()

    def __post_init__(self) -> None:
        if self.sex not in ("male", "female", "unknown"):
            raise ValueError("Invalid sex")
        rows = tuple(
            row if isinstance(row, LabObservation) else LabObservation.model_validate(row, strict=False)
            for row in self.observations
        )
        ids = [row.test_id for row in rows]
        if len(set(ids)) != len(ids) or any(getattr(self, name) is not None for name in ids):
            raise ValueError("Enter each analyte once; choose one sample per panel")
        object.__setattr__(self, "observations", rows)
        for name in UNITS:
            value = getattr(self, name)
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value < 0:
                raise ValueError(f"Invalid laboratory value: {name}")
        if self.tsat is not None and self.tsat > 100:
            raise ValueError("TSAT must be between 0 and 100%")

    def values(self) -> dict:
        return {"sex": self.sex, **{k: getattr(self, k) for k in UNITS if getattr(self, k) is not None}}

    def measurements(self) -> list[dict]:
        rows = [
            LabObservation(test_id=k, value=float(v), unit=UNITS[k]) for k, v in self.values().items() if k in UNITS
        ]
        rows.extend(self.observations)
        return [
            row.model_dump(mode="json")
            | {
                "canonical_value": row.canonical_value(),
                "canonical_unit": UNITS[row.test_id],
                "interpretation_status": row.interval_position(),
            }
            for row in rows
        ]

    def findings(self) -> list[LabFinding]:
        rows = {row.test_id: row for row in self.observations}
        readings = self.values() | {key: row.canonical_value() for key, row in rows.items()}
        out: list[LabFinding] = []

        def add(key, label, analytes, *, category="clinical_screen", severity=None, basis=None):
            out.append(
                LabFinding(
                    key,
                    label,
                    basis or ", ".join(f"{name}={readings[name]:g} {UNITS[name]}" for name in analytes),
                    category,
                    tuple(analytes),
                    severity,
                )
            )

        def outside(name, direction, fallback):
            value = readings.get(name)
            if value is None:
                return False
            row = rows.get(name)
            limit = getattr(row, f"reference_{'low' if direction == 'below' else 'high'}", None)
            raw_value = row.value if row else value
            if limit is None:
                limit, raw_value = fallback, value
            return raw_value < limit if direction == "below" else raw_value > limit

        for name, row in rows.items():
            position = row.interval_position()
            if position in {"below_reported_interval", "above_reported_interval"}:
                direction = "کمتر از حد مرجع" if position == "below_reported_interval" else "بیشتر از حد مرجع"
                add(
                    f"reference_{name}",
                    f"{name} · {direction}",
                    (name,),
                    category="reference_range",
                    basis=f"{row.value:g} {row.unit} · حد پایین {row.reference_low}، حد بالا {row.reference_high}",
                )
            if row.canonical_value() is None:
                add(
                    f"review_{name}",
                    f"{name} · نیازمند تطبیق",
                    (name,),
                    category="data_quality",
                    basis=f"unit={row.unit}, sample quality={row.sample_quality}, quantitative={isinstance(row.value, float)}",
                )
            if row.laboratory_flag in {"low", "high"} and position not in {
                "below_reported_interval",
                "above_reported_interval",
            }:
                add(
                    f"reported_flag_{name}",
                    f"{name} · {row.laboratory_flag}",
                    (name,),
                    category="reported_flag",
                    basis=f"{name}: laboratory flag={row.laboratory_flag}",
                )
            if row.laboratory_flag == "critical":
                add(
                    f"critical_flag_{name}",
                    "هشدار بحرانی آزمایشگاه؛ نیازمند تطبیق فوری",
                    (name,),
                    category="reported_critical_flag",
                    basis=f"{name}: laboratory flag=critical",
                )

        hb = readings.get("hb")
        hb_limit = {"male": 13.0, "female": 12.0}.get(self.sex, 12.0)
        hb_row = rows.get("hb")
        if (
            hb is not None
            and self.sex == "unknown"
            and 12 <= hb < 13
            and (hb_row is None or hb_row.reference_low is None)
        ):
            add(
                "hb_reference_uncertain",
                "هموگلوبین نیازمند تطبیق با محدوده مرجع متناسب با سن، جنس و شرایط بیمار است",
                ("hb",),
                category="data_quality",
            )
        if hb is not None and (outside("hb", "below", hb_limit) or hb < 11):
            severity = "severe" if hb < 8 else "moderate" if hb < 11 else "mild" if hb < hb_limit else None
            add("anemia", "هموگلوبین پایین؛ نیازمند بررسی علت و علائم", ("hb",), severity=severity)
            if severity == "severe":
                add("anemia_severe", "هموگلوبین در محدوده کم‌خونی شدید بزرگسال غیرباردار", ("hb",), severity=severity)
            if hb < 7:
                add("hb_very_low", "هموگلوبین بسیار پایین؛ آستانهٔ بررسی فوری در این پرونده", ("hb",), severity="severe")
        if outside("mcv", "below", 80):
            add("microcytosis", "میکروسیتوز", ("mcv",))
        iron = tuple(
            name
            for name, limit in (("ferritin", 30), ("tsat", 20))
            if readings.get(name) is not None and readings[name] < limit
        )
        if iron:
            add("iron_deficiency", "شاخص کاهش ذخایر یا دسترسی آهن؛ نیازمند تفسیر", iron)
        for name, low, high, key, label in (
            ("wbc", 4, 11, "wbc_abnormal", "شمارش گلبول سفید غیرطبیعی"),
            ("platelets", 150, 450, "platelets_abnormal", "پلاکت غیرطبیعی"),
            ("sodium", 135, 145, "sodium_abnormal", "سدیم خارج از محدوده"),
            ("potassium", 3.5, 5.2, "potassium_abnormal", "پتاسیم خارج از محدوده"),
        ):
            if outside(name, "below", low) or outside(name, "above", high):
                add(key, label, (name,))
        enzymes = tuple(name for name in ("alt", "ast") if outside(name, "above", 80))
        if enzymes:
            add("transaminases_raised", "افزایش آنزیم‌های کبدی", enzymes)
        if outside("bilirubin", "above", 1.2):
            add("bilirubin_raised", "افزایش بیلی‌روبین", ("bilirubin",))
        egfr = readings.get("egfr")
        renal = tuple(
            name
            for name, abnormal in (
                ("egfr", egfr is not None and egfr < 60),
                ("creatinine", outside("creatinine", "above", 1.3)),
            )
            if abnormal
        )
        if renal:
            add("renal_impairment", "شاخص اختلال عملکرد کلیه؛ نیازمند تفسیر", renal)
        potassium = readings.get("potassium")
        if potassium is not None and (potassium <= 2.5 or potassium >= 6.5):
            add("potassium_critical", "اختلال شدید پتاسیم", ("potassium",))
        sodium = readings.get("sodium")
        if sodium is not None and (sodium < 125 or sodium > 155):
            add("sodium_critical", "اختلال شدید سدیم؛ ارزیابی فوری", ("sodium",))
        return out

    def factors(self, kb: KnowledgeBase, dist: dict[str, float]) -> dict[str, float] | None:
        # No calibrated likelihood exists for a heterogeneous or partial panel.
        # Individual results are evaluated by rules, not a binary pseudo-test.
        return None

    def facts(self) -> set[str]:
        findings = self.findings()
        facts = {"lab_route_selected", *(f"lab.{f.id}" for f in findings if f.category == "clinical_screen")}
        if any(f.category == "reported_critical_flag" for f in findings):
            facts.add("lab.critical_flag_pending")
        return facts
