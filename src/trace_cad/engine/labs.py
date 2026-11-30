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

from pydantic import BaseModel, ConfigDict, Field, model_validator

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

    @model_validator(mode="after")
    def valid_limits(self) -> LabObservation:
        if self.test_id not in UNITS:
            raise ValueError(f"Unknown panel analyte: {self.test_id}")
        if isinstance(self.value, float) and (not isfinite(self.value) or self.value < 0):
            raise ValueError("Invalid laboratory result")
        if (
            self.reference_low is not None
            and self.reference_high is not None
            and self.reference_low > self.reference_high
        ):
            raise ValueError("Invalid laboratory reference interval")
        return self

    def canonical_value(self) -> float | None:
        if self.sample_quality == "unsuitable" or not isinstance(self.value, float):
            return None
        if self.unit == UNITS[self.test_id]:
            return self.value
        factor = UNIT_CONVERSIONS.get((self.test_id, self.unit))
        return self.value * factor if factor is not None else None

    def interval_position(self) -> str:
        if self.canonical_value() is None or self.reference_low is None or self.reference_high is None:
            return "requires_review"
        if self.value < self.reference_low:
            return "below_reported_interval"
        if self.value > self.reference_high:
            return "above_reported_interval"
        return "within_reported_interval"


@dataclass(frozen=True)
class LabFinding:
    id: str
    label_fa: str
    basis: str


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
        if self.observations:
            values = self.values() | {row.test_id: row.canonical_value() for row in self.observations}
            out = LabResults(**values).findings()
            for row in self.observations:
                if row.laboratory_flag == "critical":
                    out.append(
                        LabFinding(
                            "critical_flag_pending", "هشدار بحرانی ثبت‌شدهٔ آزمایشگاه، نیازمند تطبیق فوری", row.test_id
                        )
                    )
            return out
        out: list[LabFinding] = []
        hb_limit = {"male": 13.0, "female": 12.0}.get(self.sex, 12.0)
        if self.hb is not None and self.hb < hb_limit:
            out.append(
                LabFinding(
                    "anemia",
                    "هموگلوبین پایین بر اساس آستانه عمومی بزرگسال غیر باردار",
                    f"Hb {self.hb} < {hb_limit} g/dL",
                )
            )
        if self.mcv is not None and self.mcv < 80:
            out.append(LabFinding("microcytosis", "میکروسیتوز", f"MCV {self.mcv} < 80 fL"))
        if (self.ferritin is not None and self.ferritin < 30) or (self.tsat is not None and self.tsat < 20):
            out.append(
                LabFinding(
                    "iron_deficiency",
                    "شاخص کاهش ذخایر یا دسترسی آهن؛ نیازمند تفسیر",
                    f"Ferritin={self.ferritin}; TSAT={self.tsat}",
                )
            )
        if self.wbc is not None and not 4 <= self.wbc <= 11:
            out.append(LabFinding("wbc_abnormal", "WBC غیرطبیعی", f"WBC {self.wbc}"))
        if self.platelets is not None and not 150 <= self.platelets <= 450:
            out.append(LabFinding("platelets_abnormal", "پلاکت غیرطبیعی", f"PLT {self.platelets}"))
        if any(v is not None and v > 80 for v in (self.alt, self.ast)):
            out.append(LabFinding("transaminases_raised", "افزایش آنزیم‌های کبدی (>۲ برابر)", "ALT/AST > 80 U/L"))
        if self.bilirubin is not None and self.bilirubin > 1.2:
            out.append(LabFinding("bilirubin_raised", "افزایش بیلی‌روبین", f"bilirubin {self.bilirubin}"))
        if (self.egfr is not None and self.egfr < 60) or (self.creatinine is not None and self.creatinine > 1.3):
            out.append(
                LabFinding(
                    "renal_impairment",
                    "شاخص احتمالی اختلال عملکرد کلیه؛ نه تشخیص CKD",
                    f"eGFR={self.egfr}; creatinine={self.creatinine}",
                )
            )
        if self.sodium is not None and not 135 <= self.sodium <= 145:
            out.append(LabFinding("sodium_abnormal", "سدیم غیرطبیعی", f"Na {self.sodium}"))
        if self.potassium is not None and not 3.5 <= self.potassium <= 5.2:
            out.append(LabFinding("potassium_abnormal", "پتاسیم غیرطبیعی (خطر آریتمی/QT)", f"K {self.potassium}"))
        if self.potassium is not None and (self.potassium <= 2.5 or self.potassium >= 6.5):
            out.append(LabFinding("potassium_critical", "اختلال شدید پتاسیم", f"K {self.potassium} mmol/L"))
        if self.sodium is not None and (self.sodium < 125 or self.sodium > 155):
            out.append(LabFinding("sodium_critical", "اختلال شدید سدیم؛ ارزیابی فوری", f"Na {self.sodium} mmol/L"))
        return out

    def factors(self, kb: KnowledgeBase, dist: dict[str, float]) -> dict[str, float] | None:
        # No calibrated likelihood exists for a heterogeneous or partial panel.
        # Individual results are evaluated by rules, not a binary pseudo-test.
        return None

    def facts(self) -> set[str]:
        return {"lab_route_selected", *(f"lab.{f.id}" for f in self.findings())}
