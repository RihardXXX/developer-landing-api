from tests.conftest import VALID_PAYLOAD


def test_rate_limit_returns_429_with_retry_after(client):
    # Лимит в тестовой конфигурации — 3 запроса в окно
    for _ in range(3):
        assert client.post("/api/contact", json=VALID_PAYLOAD).status_code == 201

    response = client.post("/api/contact", json=VALID_PAYLOAD)

    assert response.status_code == 429
    assert response.headers.get("retry-after")
    assert int(response.headers["retry-after"]) >= 1
    error = response.json()["error"]
    assert error["code"] == "rate_limited"


def test_rate_limit_does_not_count_invalid_requests(client):
    # Невалидные запросы отклоняются до rate limiter'а и не расходуют лимит
    for _ in range(5):
        assert client.post("/api/contact", json={"name": "X"}).status_code == 422

    assert client.post("/api/contact", json=VALID_PAYLOAD).status_code == 201
