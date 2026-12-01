"""Persian typography, RTL layout and report styling for the workbench."""

CSS = """
<style>
@font-face { font-family: Vazirmatn; src: url("app/static/Vazirmatn[wght].woff2") format("woff2"); font-weight: 100 900; font-display: swap; }
[data-testid="stMain"], [data-testid="stSidebar"], .tc-card, .tc-q, .tc-hero { font-family: Vazirmatn, Tahoma, sans-serif; }
:root {
  --tc-ink: #14273c;
  --tc-muted: #4c6076;
  --tc-accent: #13656e;
  --tc-line: #dbe5ed;
  --tc-tint: #e8f3f4;
  --tc-surface: #fff;
  --tc-warning: #77500d;
  --tc-danger: #922c37;
}
[data-testid="stMain"], [data-testid="stSidebar"] { direction: rtl; text-align: right; }
[data-testid="stMain"] .block-container { max-width: 1190px; padding-top: 4.75rem; }
:is([data-testid="stMain"], [data-testid="stSidebar"]) [data-testid="stMarkdownContainer"] :is(h1, h2, h3, h4, h5) { text-align: right; }
code, pre, [data-testid="stJson"], .ltr { direction: ltr; text-align: left; unicode-bidi: isolate; }
.tc-brand { color: var(--tc-ink); font: 800 1.05rem system-ui, sans-serif; letter-spacing: .12em; text-align: right; }
.tc-brand span { color: var(--tc-accent); }
.tc-brand, .tc-vignette[lang="en"], .tc-source-note { font-family: Inter, system-ui, sans-serif; }

.tc-hero {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  text-align: right;
  background: linear-gradient(115deg, #14636d 0%, #143b53 44%, #16273d 100%);
  border-radius: 1.25rem;
  box-shadow: 0 12px 30px #172e4620;
  padding: clamp(1.4rem, 3.5vw, 3rem);
}
.tc-hero::before {
  content: "";
  position: absolute;
  z-index: -1;
  inset: 0;
  background: radial-gradient(circle, #d3f9fb55 1px, transparent 1.5px) 0 0 / 18px 18px;
  mask-image: linear-gradient(to right, black, transparent 50%);
}
.tc-eyebrow { color: #b2ecec; font-size: .85rem; font-weight: 650; }
.tc-hero h1 {
  color: #fff;
  font-size: clamp(1.45rem, 3.5vw, 2.55rem);
  line-height: 1.35;
  margin: .4rem 0 .65rem;
  padding: 0;
}
.tc-hero p { color: #e3f0f8; max-width: 55rem; line-height: 1.95; margin: 0; }
.tc-vignette { padding: .15rem .25rem; line-height: 1.95; text-align: left; }
.tc-vignette mark { background: #fbefc9; color: var(--tc-ink); border-radius: .2rem; padding: .08em .15em; }
.tc-safety {
  background: #fff5f4;
  color: #762b32;
  text-align: right;
  border: 1px solid #f3d3d3;
  border-inline-start: 4px solid #bd4b54;
  border-radius: .65rem;
  padding: .7rem 1rem;
  line-height: 1.8;
}
.tc-safety strong { display: block; }

.st-key-initial-assessment, .st-key-question-card, .st-key-live-differential,
.st-key-trace-observations, .st-key-trace-evidence { background: var(--tc-surface); }
.tc-question-label { color: var(--tc-accent); font-size: .82rem; font-weight: 700; }
.tc-question-label span { color: var(--tc-muted); border-inline-start: 1px solid var(--tc-line); margin-inline-start: .45rem; padding-inline-start: .55rem; }
.tc-q { color: var(--tc-ink); font-size: clamp(1.05rem, 2vw, 1.28rem); font-weight: 700; line-height: 1.8; }
.tc-card { background: var(--tc-surface); border: 1px solid var(--tc-line); border-radius: .85rem; padding: .95rem 1.1rem; line-height: 1.85; }
.tc-card.rec { border-inline-start: 4px solid var(--tc-accent); }
.tc-card.cond { border-inline-start: 4px solid #c29640; background: #fffcf5; }
.tc-card.no { border-inline-start: 4px solid #bc5b65; }
.tc-card .title { color: var(--tc-ink); font-weight: 750; margin-bottom: .25rem; }
.tc-card .meta { color: var(--tc-muted); font-size: .86rem; margin-top: .65rem; padding-top: .55rem; border-top: 1px solid var(--tc-line); }
.tc-banner { display: grid; gap: .2rem; border: 1px solid; border-radius: .85rem; padding: .8rem 1.1rem; }
.tc-banner span { font-size: .82rem; font-weight: 700; }
.tc-banner strong { font-size: 1.15rem; }
.tc-banner.emergency { background: #fff2f1; color: #80232e; border-color: #f0c8cd; }
.tc-banner.prompt { background: #fff8e8; color: #6f4a0f; border-color: #e6d3a5; }
.tc-banner.soon { background: var(--tc-tint); color: var(--tc-accent); border-color: #bcdadd; }

.tc-dx { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; gap: .65rem; align-items: start; padding: .7rem 0; }
.tc-dx + .tc-dx { border-top: 1px solid var(--tc-line); }
.tc-dx .rank { display: grid; place-items: center; width: 1.8rem; height: 1.8rem; border: 1px solid var(--tc-line); border-radius: .5rem; background: #f4f7fa; color: var(--tc-ink); font-weight: 700; }
.tc-dx .name { color: var(--tc-ink); line-height: 1.75; overflow-wrap: anywhere; }
.tc-tier, .tc-chip { display: inline-block; background: #edf2f7; color: var(--tc-muted); border-radius: .45rem; padding: .12rem .5rem; font-size: .76rem; font-weight: 650; }
.tc-chip { margin-inline: .25rem; }
.tc-chip.red { background: #fcecee; color: var(--tc-danger); }
.tc-tier.high, .tc-tier.moderate { background: var(--tc-tint); color: var(--tc-accent); }
.tc-tier.high { box-shadow: inset 0 0 0 1px #9cc8cc; }
.tc-refs { display: flex; flex-wrap: wrap; gap: .25rem .4rem; margin: .38rem 0; }
.tc-ref, .tc-id { direction: ltr; unicode-bidi: isolate; overflow-wrap: anywhere; font: .72rem ui-monospace, monospace; }
.tc-refs .tc-ref { background: #eef5f8; color: #0b5664; border-radius: .35rem; padding: .22rem .4rem; }
.tc-refs .tc-ref:hover { background: #dbeef0; }
.tc-source-note { font-size: .86rem; color: var(--tc-muted); margin-bottom: .65rem; }
.tc-muted { color: var(--tc-muted); font-size: .85rem; }

@media (max-width: 640px) {
  [data-testid="stMain"] .block-container { padding-top: 4rem; }
  .tc-hero { border-radius: .95rem; }
  .tc-dx { gap: .45rem; }
  .tc-tier { text-align: center; max-width: 5.8rem; }
}
</style>
"""

# Keep the CSS a single HTML block in Streamlit Markdown.
CSS = "\n".join(line for line in CSS.splitlines() if line.strip())
