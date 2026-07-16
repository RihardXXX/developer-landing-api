from tests.conftest import VALID_PAYLOAD


def test_health(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["ai_mode"] == "heuristic"
    assert body["email_mode"] == "outbox"
    assert body["uptime_seconds"] >= 0


def test_metrics_increment_after_submission(client):
    assert client.get("/api/metrics").json()["total_submissions"] == 0

    client.post("/api/contact", json=VALID_PAYLOAD)
    body = client.get("/api/metrics").json()

    assert body["total_submissions"] == 1
    assert sum(body["by_sentiment"].values()) == 1
    assert sum(body["by_category"].values()) == 1
    assert body["ai"]["fallback"] == 1
    assert body["email"]["outbox"] == 1
    assert body["last_submission_at"]


def test_openapi_docs_available(client):
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    assert "/api/contact" in schema["paths"]
    assert "/api/health" in schema["paths"]
    assert "/api/metrics" in schema["paths"]
