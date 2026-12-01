"""Evaluate a frozen, de-identified development/held-out dataset (research only)."""

import argparse
import json
from pathlib import Path

from trace_cad.evaluation.calibration import evaluate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(json.loads(args.dataset.read_text(encoding="utf-8")))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Research evaluation saved to {args.out}; not approved for runtime.")


if __name__ == "__main__":
    main()
