"""Initial patient handout for the supplied history, before any interview answers."""

from html import escape

from ..engine.case import VIGNETTE
from ..engine.kb import KnowledgeBase

HISTORY_EN = (
    "On three nights in the past week, the patient woke from sleep feeling close to passing out, "
    "confused and afraid something bad would happen. Actual loss of consciousness, episode onset, duration and recovery remain unclear."
)

# Each paragraph is a case-specific application of the listed source statements.
BRIEF = (
    (
        "What to do now",
        "If you are confused now, become suddenly confused again, have chest pain or severe difficulty breathing, "
        "or have fainted and have not fully recovered, call your local emergency service. Also call if you faint "
        "while lying down or exercising. Do not drive yourself.",
        ("NHS-CONFUSION.s1", "NHS-FAINT.s1", "NHS-PALPITATIONS.s1"),
    ),
    (
        "If you feel back to normal",
        "Contact a clinician today to arrange an in-person assessment. Three episodes with near-fainting and confusion "
        "are the reason for this timing. This is initial advice based on the history so far. The timing may change "
        "after the interview clarifies what happened. If someone saw an episode, bring their account of what happened and how you recovered.",
        ("NICE-CG109.s1", "NICE-CG109.s8"),
    ),
    (
        "What the symptoms could mean",
        "The history leaves panic, sleep-related and medical causes possible. Faintness is one of the 13 listed panic-attack symptoms. "
        "The episode pattern and the duration of worry warrant further assessment. Whether you stayed responsive and whether confusion persisted after the episode "
        "help distinguish panic from a blackout or seizure.",
        ("CRASKE-2005.s1", "DSM5TR-PANIC.s1", "DSM5TR-PANIC.s2", "NICE-CG109.s6"),
    ),
    (
        "At the first visit",
        "The clinician can review the event, medicines and witness account, check vital signs, examine your heart and nervous system, "
        "and obtain a 12-lead ECG if a blackout is possible. Blood tests should answer a specific question raised by the assessment.",
        ("NICE-CG109.s1", "NICE-CG109.s2", "NICE-CG113.s1", "AAFP-2023-SYNCOPE.s2"),
    ),
    (
        "If heart rhythm or seizure remains a concern",
        "If a blackout occurred with a cardiac warning sign, such as an abnormal ECG or during exercise, seek specialist cardiovascular "
        "assessment within 24 hours. If an intermittent rhythm problem is suspected, monitoring can be matched to how often episodes occur. "
        "If the history suggests a seizure, such as confusion after a blackout or prolonged witnessed jerking, arrange epilepsy specialist "
        "assessment within two weeks once immediate needs are addressed.",
        ("NICE-CG109.s3", "NICE-CG109.s4", "NICE-CG109.s6", "NICE-NG217.s1"),
    ),
    (
        "If the assessment supports panic",
        "Discuss what happens during an attack and arrange follow-up. If attacks continue or start changing how you sleep or live, "
        "discuss cognitive behavioural therapy. A diagnosis of panic disorder requires recurrent unexpected attacks and at least a month "
        "of persistent worry or a change in behaviour, with other causes considered.",
        ("NICE-CG113.s1", "NICE-CG113.s3", "DSM5TR-PANIC.s2"),
    ),
)


def patient_handout(kb: KnowledgeBase) -> str:
    sections = []
    for title, body, refs in BRIEF:
        links = []
        for ref in refs:
            source, statement = kb.statement(ref)
            links.append(f'<a href="{escape(source.url)}">{escape(source.id)} · {escape(statement.locator)}</a>')
        sections.append(
            f"<section><h2>{escape(title)}</h2><p>{escape(body)}</p><small>{' · '.join(links)}</small></section>"
        )
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>Night-time episodes | TRACE-CAD</title><style>"
        "body{max-width:48rem;margin:3rem auto;padding:0 1.2rem;color:#163c37;font:1.06rem/1.6 system-ui,sans-serif}"
        "h1,h2{line-height:1.2}section{border-top:1px solid #c6d7d2;padding:.7rem 0}section:first-of-type{border-left:4px solid #aa3931;padding-left:1rem}"
        "a{color:#165c53}blockquote{margin:1rem 0;padding:.6rem 1rem;background:#f1f5f3}small{display:block;line-height:1.6}"
        "@media print{body{margin:0}section{break-inside:avoid}}</style><main>"
        "<h1>Waking at night feeling faint and confused</h1>"
        f"<p>{escape(HISTORY_EN)}</p><details><summary>Your original account</summary><blockquote>{escape(VIGNETTE)}</blockquote></details>"
        + "".join(sections)
        + "<p><small>Initial guidance based on the supplied history. The same-day timing is a case-specific triage judgment. "
        "Age, examination, ECG and follow-up answers have not been supplied. The pathway uses adult guidance.</small></p></main></html>"
    )
