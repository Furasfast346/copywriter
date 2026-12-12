import math
from dataclasses import dataclass

FIELDS = {"model": str, "supply_v": float, "power_w": float, "pressure_kpa": float, "ip": str}


def valid_record(record: object) -> bool:
    if not isinstance(record, dict) or record.keys() != FIELDS.keys():
        return False
    for key, kind in FIELDS.items():
        value = record[key]
        if value is None:
            continue
        if kind is str:
            if not isinstance(value, str) or not value.strip():
                return False
        elif type(value) not in (int, float) or not math.isfinite(value):
            return False
    return True


def equivalent(expected, actual) -> bool:
    if isinstance(expected, str) and isinstance(actual, str):
        return expected.strip().casefold() == actual.strip().casefold()
    if expected is None or actual is None:
        return expected is actual
    return math.isclose(expected, actual, rel_tol=1e-9, abs_tol=1e-9)


@dataclass
class Counts:
    correct: int = 0
    predicted: int = 0
    expected: int = 0

    def metrics(self):
        denominator = self.predicted + self.expected
        return {
            "correct": self.correct,
            "predicted": self.predicted,
            "expected": self.expected,
            "precision": self.correct / self.predicted if self.predicted else None,
            "recall": self.correct / self.expected if self.expected else None,
            "f1": 2 * self.correct / denominator if denominator else None,
        }


def evaluate(cases: list[dict], predictions: dict) -> dict:
    totals = Counts()
    by_field = {key: Counts() for key in FIELDS}
    exact = valid = 0
    failures = []
    for case in cases:
        expected = case["expected"]
        result = predictions.get(case["id"], {})
        actual = result.get("prediction")
        usable = valid_record(actual)
        valid += usable
        mismatches = []
        for key in FIELDS:
            reference = expected[key]
            value = actual[key] if usable else None
            matched = usable and equivalent(reference, value)
            for counts in (totals, by_field[key]):
                counts.expected += reference is not None
                counts.predicted += value is not None
                counts.correct += matched and reference is not None
            if not matched:
                mismatches.append(key)
        if usable and not mismatches:
            exact += 1
        else:
            failures.append({
                "id": case["id"], "fields": mismatches,
                "reason": "field_mismatch" if usable else result.get("error", "invalid_or_missing"),
            })
    return {
        "cases": len(cases), "valid": valid, "exact": exact,
        "micro": totals.metrics(),
        "fields": {key: counts.metrics() for key, counts in by_field.items()},
        "failures": failures,
    }
