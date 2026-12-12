"""Small regression suite for the output checks, with an optional live run."""
import argparse
import json
from time import perf_counter

from dotenv import load_dotenv

from .schemas import CardDraft, ProductInput
from .service import ConfigurationError, GenerationError, generate_card
from .validation import validate_draft


PRODUCT = ProductInput(
    name="Манометр",
    specs={"питание": "220 В", "диапазон": "0–1,6 МПа"},
    description="Измерение давления.",
)


def offline_cases() -> list[dict]:
    base = CardDraft(
        seo_title="Манометр",
        seo_description=("Описание прибора. " * 55).strip(),
        key_queries=["манометр", "давление", "купить манометр"],
        commercial_block="Уточните условия применения.",
        missing_data=[],
        content_notes=[],
    )
    cases = [
        ("valid_format", {}, False),
        ("short_description", {"seo_description": "Короткий текст."}, True),
        ("duplicate_queries", {"key_queries": ["манометр"] * 3}, True),
        ("unsupported_number", {"commercial_block": "Питание 20 В."}, True),
    ]
    results = []
    for name, overrides, expect_warning in cases:
        warnings = validate_draft(base.model_copy(update=overrides), PRODUCT)
        results.append({
            "case": name,
            "passed": bool(warnings) == expect_warning,
            "warnings": warnings,
        })
    return results


def live_cases() -> list[dict]:
    load_dotenv()
    products = [
        PRODUCT,
        ProductInput(name="Термометр", specs={"диапазон": "0–100 °C"}),
        ProductInput(name="Датчик", description="Модель и параметры требуют уточнения."),
    ]
    rows = []
    for product in products:
        started = perf_counter()
        try:
            result = generate_card(product)
            rows.append({
                "product": product.name,
                "ok": True,
                "warnings": result.validation_warnings,
                "review_required": result.review_required,
                "elapsed_ms": round((perf_counter() - started) * 1000),
            })
        except (ConfigurationError, GenerationError):
            rows.append({
                "product": product.name,
                "ok": False,
                "elapsed_ms": round((perf_counter() - started) * 1000),
            })
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Call Gemini API")
    args = parser.parse_args()
    if args.live:
        rows = live_cases()
        successful = sum(row["ok"] for row in rows)
        clean = sum(row["ok"] and not row.get("warnings") for row in rows)
        report = {"mode": "live", "total": len(rows), "successful": successful,
                  "without_warnings": clean, "cases": rows}
        status = 0 if successful == len(rows) else 1
    else:
        rows = offline_cases()
        passed = sum(row["passed"] for row in rows)
        report = {"mode": "offline", "total": len(rows), "passed": passed, "cases": rows}
        status = 0 if passed == len(rows) else 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
