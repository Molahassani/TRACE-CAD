"""The single fixed vignette this system is built for.

The vignette's findings are extracted here once, by hand, with exact character
spans. Every report cites them as observation ``H1`` plus the finding ID, so a
reviewer can see which words of the patient support each claim.
"""

from __future__ import annotations

from dataclasses import dataclass

VIGNETTE = (
    "I woke up in the middle of the night 3 nights in the last week and felt like "
    "I was losing consciousness and I was confused and I was afraid of something bad happening."
)

HISTORY_FA = "در سه شب از هفتهٔ گذشته، بیمار نیمه‌شب با احساس نزدیک به غش، گیجی و ترس از وقوع اتفاق بد بیدار شده است. قطع واقعی هوشیاری، الگوی شروع، مدت رویداد و زمان بهبود نامشخص است."


@dataclass(frozen=True)
class Finding:
    id: str
    label_fa: str
    quote: str

    @property
    def span(self) -> tuple[int, int]:
        start = VIGNETTE.index(self.quote)
        return start, start + len(self.quote)


FINDINGS: tuple[Finding, ...] = (
    Finding("H1.frequency", "سه شب در هفتهٔ اخیر", "3 nights in the last week"),
    Finding("H1.from_sleep", "بیدار شدن در نیمه‌شب", "I woke up in the middle of the night"),
    Finding("H1.near_loc", "احساس ازدست‌دادن هوشیاری", "felt like I was losing consciousness"),
    Finding("H1.confusion", "گیجی با زمان بهبود نامشخص", "I was confused"),
    Finding("H1.dread", "ترس از وقوع اتفاق بد", "I was afraid of something bad happening"),
)

FINDING_IDS = frozenset(f.id for f in FINDINGS)

# Facts the vignette establishes before any question is asked.
BASE_FACTS = frozenset(
    {
        "vignette.recurrent_recent",
        "vignette.awakening_from_sleep",
        "vignette.near_loc_feeling",
        "vignette.confusion",
        "vignette.dread",
    }
)

# "Dizziness or faintness" is one of the 13 DSM-5-TR panic symptoms and is
# represented by the reported near-faint feeling. Confusion adds no symptom.
VIGNETTE_PANIC_SYMPTOMS = 1


def finding(finding_id: str) -> Finding:
    return next(f for f in FINDINGS if f.id == finding_id)
