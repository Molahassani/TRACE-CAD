# GitHub release handoff — 8.0.4

Use the existing TRACE-CAD checkout to preserve its history. Extract the release ZIP into a separate directory; its root is the source tree. No `.git`, secret files, virtual environment, build output or patient runs are included. Historical failed provider execution is retained only as a minimal status summary in `docs/history/`.

PowerShell, from a parent directory (adapt paths):

```powershell
Expand-Archive -LiteralPath .\TRACE-CAD_8.0.4_final.zip -DestinationPath .\TRACE-CAD_804
cd .\TRACE-CAD
git status
git switch -c release/8.0.4
robocopy ..\TRACE-CAD_804 . /E /XD .git .venv build dist out runs __pycache__ .pytest_cache .ruff_cache
if ($LASTEXITCODE -ge 8) { throw "Copy failed" }
# Remove superseded generated files only if tracked; historical copies are in docs/history.
git rm --ignore-unmatch docs/ANCHORING_RESULTS_8.0.3.json docs/PILOT_RESULTS_8.0.3.json
# Inspect existing tracked runs yourself; do not publish raw records or keys.
git status --short
python -m pip install -e ".[dev]"
python -m pytest -q
ruff format src tests streamlit_app.py
ruff check src tests streamlit_app.py
ruff format --check src tests streamlit_app.py
trace-cad kb-check
trace-cad audit examples/report_classic_panic.json
trace-cad replay examples/report_classic_panic.json --out out/replayed.json
git add -A
git diff --cached --stat
git diff --cached
git commit -m "Release 8.0.4: coherent inference and evidence compatibility"
git push -u origin release/8.0.4
```

Open a pull request after checking CI and the diff. Do not use `/MIR` or `git init` over the existing checkout. If your working tree has uncommitted changes, preserve them first; this is a source release, not a merge of unrelated changes. No commit/push has been performed here. Select a licence appropriate for your source and evidence material before public distribution. A passing software CI is not clinical approval. Real Haiku/Gemma execution still requires valid credentials/server and approved model ID; do not publish credentials or identifiable input.
