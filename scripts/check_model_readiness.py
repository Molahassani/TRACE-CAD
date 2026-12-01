"""Check a saved synthetic run, without modifying it or contacting a model.

This checks locally recorded execution metadata, not authenticated provider logs
or clinical readiness. The caller supplies the competition's approved model IDs.
"""

import argparse
import json
from pathlib import Path

from trace_cad.engine.kb import load
from trace_cad.report.builder import technical_audit


def assess(report: dict, allowed_models: set[str], required_roles: set[str]) -> dict:
    technical_audit(report, load())
    calls = report.get("model_execution", {}).get("calls", [])
    valid = [
        call
        for call in calls
        if call.get("validated_reply") is True
        and call.get("provider_schema_enforced") is True
        and call.get("model_id") in allowed_models
        and call.get("network_attempts", 0) > 0
        and not call.get("error")
    ]
    roles = {call.get("role") for call in valid}
    failures = []
    if not valid:
        failures.append("NO_VALIDATED_SCHEMA_ENFORCED_LIVE_CALL")
    if required_roles - roles:
        failures.append("REQUIRED_MODEL_ROLES_NOT_OBSERVED")
    return {
        "technical_audit_passed": True,
        "recorded_model_checks_passed": not failures,
        "valid_calls": len(valid),
        "roles": sorted(role for role in roles if role),
        "missing_roles": sorted(required_roles - roles),
        "failures": failures,
        "provider_log_independently_authenticated": False,
        "clinical_validation": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--allow-model", action="append", required=True)
    parser.add_argument("--require-role", action="append", default=[])
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    result = assess(report, set(args.allow_model), set(args.require_role))
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["recorded_model_checks_passed"] else 1)


if __name__ == "__main__":
    main()
