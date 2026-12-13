from fastapi.testclient import TestClient

from app.main import app
from app.service import ConfigurationError, GenerationError
from test_api import _fake_card

client = TestClient(app)


def test_batch_preserves_order_and_partial_success(monkeypatch):
    def generate(product):
        if product.name == "broken":
            raise GenerationError("provider failure")
        return _fake_card().model_copy(update={"product_name": product.name})

    monkeypatch.setattr("app.main.generate_card", generate)
    response = client.post("/api/generate/batch", json={
        "products": [{"name": "first"}, {"name": "broken"}, {"name": "last"}]
    })
    assert response.status_code == 200
    data = response.json()
    assert (data["succeeded"], data["failed"]) == (2, 1)
    assert [item["index"] for item in data["items"]] == [0, 1, 2]
    assert data["items"][0]["card"]["product_name"] == "first"
    assert data["items"][1]["card"] is None
    assert data["items"][1]["error"]
    assert data["items"][2]["card"]["product_name"] == "last"


def test_invalid_batch_never_calls_provider(monkeypatch):
    def unexpected(_product):
        raise AssertionError("provider should not be called")

    monkeypatch.setattr("app.main.generate_card", unexpected)
    for products in ([], [{"name": "item"}] * 11, [{"manufacturer": "x"}]):
        assert client.post("/api/generate/batch", json={"products": products}).status_code == 422


def test_batch_configuration_error(monkeypatch):
    def generate(_product):
        raise ConfigurationError("missing key")

    monkeypatch.setattr("app.main.generate_card", generate)
    assert client.post("/api/generate/batch", json={"products": [{"name": "item"}]}).status_code == 503
