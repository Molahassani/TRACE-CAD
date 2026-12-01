import pytest

from trace_cad.engine.bayes import MODEL_ID
from trace_cad.evaluation.calibration import TARGET, evaluate, temperature_scale


def dataset():
    def case(cid, label, p):
        return {"case_id": cid, "patient_group_id": cid, "label": label, "weights": {"a": p, "b": 1 - p}}

    return {
        "model_id": MODEL_ID,
        "target": TARGET,
        "dataset_kind": "synthetic_development",
        "dataset_id": "unit-test-only",
        "kb_version": "test",
        "prior_profile": "neutral",
        "reference_standard": "synthetic fixture",
        "sampling_description": "unit test",
        "classes": ["a", "b"],
        "development": [case("d1", "a", 0.9), case("d2", "b", 0.9)],
        "held_out": [case("t1", "a", 0.8), case("t2", "b", 0.2)],
    }


def test_calibration_fit_does_not_use_held_out_labels():
    data = dataset()
    r = evaluate(data)
    data["held_out"][0]["label"] = "b"
    modified = evaluate(data)
    assert r["temperature_fit_development_only"] == modified["temperature_fit_development_only"]
    assert r["held_out_uncalibrated"]["log_loss"] != modified["held_out_uncalibrated"]["log_loss"]
    assert not r["clinical_validation"] and not r["approved_for_runtime"]


def test_group_leakage_and_wrong_model_rejected():
    data = dataset()
    data["held_out"][0]["patient_group_id"] = "d1"
    with pytest.raises(ValueError, match="leakage"):
        evaluate(data)
    data = dataset()
    data["model_id"] = "old-model"
    with pytest.raises(ValueError, match="Wrong model"):
        evaluate(data)


def test_temperature_identity_and_normalisation():
    assert temperature_scale({"a": 0.8, "b": 0.2}, 1) == pytest.approx({"a": 0.8, "b": 0.2})
    assert sum(temperature_scale({"a": 0.8, "b": 0.2}, 2).values()) == pytest.approx(1)
    with pytest.raises(ValueError):
        temperature_scale({"a": 0.8, "b": 0.8}, 1)
