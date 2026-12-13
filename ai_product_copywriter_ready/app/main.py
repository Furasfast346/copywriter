from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi import Request

from .schemas import AuditInput, AuditResult, BatchInput, BatchItem, BatchResult, ProductInput
from .validation import validate_draft, build_result
from .service import generate_card, ConfigurationError, GenerationError

app = FastAPI(
    title="AI-помощник товарных описаний",
    description="Прототип генерации B2B-карточек контрольно-измерительных приборов.",
    version="1.1.0",
)

BASE_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


@app.get("/", response_class=HTMLResponse)
def index():
    return (BASE_DIR / "templates" / "index.html").read_text(encoding="utf-8")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/generate")
def generate(product: ProductInput, request: Request):
    try:
        result = generate_card(product)
        accept = request.headers.get("accept", "")
        if "text/markdown" in accept:
            return PlainTextResponse(to_markdown(result.model_dump()))
        return JSONResponse(result.model_dump())
    except ConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except GenerationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/generate/markdown", response_class=PlainTextResponse)
def generate_markdown(product: ProductInput):
    try:
        result = generate_card(product)
        return to_markdown(result.model_dump())
    except ConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except GenerationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


def to_markdown(data: dict) -> str:
    lines = [
        f"# {data['product_name']}",
        f"**Производитель:** {data['manufacturer']}",
        "",
        "## SEO",
        f"**Заголовок:** {data['seo_title']}",
        "",
        data["seo_description"],
        "",
        "## Ключевые характеристики",
    ]
    lines.extend(f"- **{item['name']}:** {item['value']}" for item in data["characteristics"])
    lines += ["", "## Поисковые запросы"]
    lines.extend(f"- {item}" for item in data["key_queries"])
    lines += ["", "## Коммерческий блок", data["commercial_block"], "", "## Требует уточнения"]
    lines.extend(f"- {item}" for item in data["missing_data"] or ["Нет"])
    lines += ["", "## Замечания редактору"]
    lines.extend(f"- {item}" for item in data["content_notes"] or ["Нет"])
    lines += ["", "## Автоматические проверки"]
    lines.extend(f"- {item}" for item in data["validation_warnings"] or ["Предупреждений нет"])
    lines += ["", "> Черновик требует проверки контент-менеджером перед публикацией."]
    return "\n".join(lines)


@app.post("/api/generate/batch", response_model=BatchResult)
def generate_batch(payload: BatchInput):
    """Generate a small catalog in order, preserving failures per product."""
    items = []
    for index, product in enumerate(payload.products):
        try:
            card = generate_card(product)
        except ConfigurationError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except GenerationError:
            items.append(BatchItem(index=index, product_name=product.name,
                                   error="Не удалось сформировать карточку"))
        else:
            items.append(BatchItem(index=index, product_name=product.name, card=card))
    succeeded = sum(item.card is not None for item in items)
    return BatchResult(items=items, succeeded=succeeded, failed=len(items) - succeeded)


@app.post("/api/audit", response_model=AuditResult)
def audit(payload: AuditInput):
    """Validate an existing draft without calling an LLM."""
    warnings = validate_draft(payload.draft, payload.product)
    return AuditResult(passed=not warnings, warnings=warnings,
                       normalized=build_result(payload.product, payload.draft))
