from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_audit_does_not_call_llm(monkeypatch):
    def forbidden(_product):
        raise AssertionError("LLM must not be called")

    monkeypatch.setattr("app.main.generate_card", forbidden)
    data = {
        "product": {"name": "Манометр", "specs": {"питание": "220 В"}},
        "draft": {
            "seo_title": "Манометр",
            "seo_description": "Короткий текст.",
            "key_queries": ["манометр"] * 3,
            "commercial_block": "Питание 20 В.",
            "missing_data": [],
            "content_notes": [],
        },
    }
    response = client.post("/api/audit", json=data)
    assert response.status_code == 200
    result = response.json()
    assert not result["passed"]
    assert any("20" in warning for warning in result["warnings"])
    assert result["normalized"]["characteristics"][0]["value"] == "220 В"


def test_blank_product_name_returns_422():
    for path in ("/api/generate", "/api/generate/markdown"):
        assert client.post(path, json={"name": "  "}).status_code == 422
