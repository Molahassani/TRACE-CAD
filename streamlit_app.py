"""Streamlit entry point: `streamlit run streamlit_app.py`."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from trace_cad.ui.app import main

main()
