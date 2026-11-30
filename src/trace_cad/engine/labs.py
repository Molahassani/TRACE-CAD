"""Optional laboratory route: one question + CBC/diff, iron, LFT, RFT.

The strategy gate recommends against this route for this vignette, but the
competition allows it, so the system supports it explicitly and records the
override. Thresholds are common adult reference limits and must be replaced
by the local laboratory's ranges.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from math import isfinite

from .kb import KnowledgeBase

LAB_EVIDENCE = ("AAFP-2023-SYNCOPE.s2", "AAFP-2017-SYNCOPE.s1")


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

    def __post_init__(self) -> None:
        if self.sex not in ("male", "female", "unknown"):
            raise ValueError("Invalid sex")
        for name, value in asdict(self).items():
            if name == "sex" or value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value < 0:
                raise ValueError(f"Invalid laboratory value: {name}")
        if self.tsat is not None and self.tsat > 100:
            raise ValueError("TSAT must be between 0 and 100%")

    def values(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v is not None}

    def findings(self) -> list[LabFinding]:
        out: list[LabFinding] = []
        hb_limit = {"male": 13.0, "female": 12.0}.get(self.sex, 12.0)
        if self.hb is not None and self.hb < hb_limit:
            out.append(LabFinding("anemia", "هموگلوبین پایین بر اساس آستانه عمومی بزرگسال غیر باردار", f"Hb {self.hb} < {hb_limit} g/dL"))
        if self.mcv is not None and self.mcv < 80:
            out.append(LabFinding("microcytosis", "میکروسیتوز", f"MCV {self.mcv} < 80 fL"))
        if (self.ferritin is not None and self.ferritin < 30) or (self.tsat is not None and self.tsat < 20):
            out.append(LabFinding("iron_deficiency", "شاخص کاهش ذخایر یا دسترسی آهن؛ نیازمند تفسیر", f"Ferritin={self.ferritin}; TSAT={self.tsat}"))
        if self.wbc is not None and not 4 <= self.wbc <= 11:
            out.append(LabFinding("wbc_abnormal", "WBC غیرطبیعی", f"WBC {self.wbc}"))
        if self.platelets is not None and not 150 <= self.platelets <= 450:
            out.append(LabFinding("platelets_abnormal", "پلاکت غیرطبیعی", f"PLT {self.platelets}"))
        if any(v is not None and v > 80 for v in (self.alt, self.ast)):
            out.append(LabFinding("transaminases_raised", "افزایش آنزیم‌های کبدی (>۲ برابر)", "ALT/AST > 80 U/L"))
        if self.bilirubin is not None and self.bilirubin > 1.2:
            out.append(LabFinding("bilirubin_raised", "افزایش بیلی‌روبین", f"bilirubin {self.bilirubin}"))
        if (self.egfr is not None and self.egfr < 60) or (self.creatinine is not None and self.creatinine > 1.3):
            out.append(LabFinding("renal_impairment", "شاخص احتمالی اختلال عملکرد کلیه؛ نه تشخیص CKD", f"eGFR={self.egfr}; creatinine={self.creatinine}"))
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
