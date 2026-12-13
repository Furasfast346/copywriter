import json
from urllib.request import Request, urlopen

payload = {
    "product": {"name": "Манометр", "specs": {"питание": "220 В"}},
    "draft": {
        "seo_title": "Манометр",
        "seo_description": "Короткое описание.",
        "key_queries": ["манометр"] * 3,
        "commercial_block": "Питание 20 В.",
        "missing_data": [],
        "content_notes": [],
    },
}
request = Request("http://127.0.0.1:18000/api/audit",
                  data=json.dumps(payload).encode(),
                  headers={"Content-Type": "application/json"})
with urlopen(request, timeout=10) as response:
    result = json.load(response)
assert not result["passed"]
assert any("20" in warning for warning in result["warnings"])
assert result["normalized"]["characteristics"][0]["value"] == "220 В"
print("Offline audit smoke test passed")
