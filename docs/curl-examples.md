# Примеры запросов к API (curl)

Базовый URL локального запуска: `http://localhost:8000`.
Интерактивная документация: `http://localhost:8000/docs` (Swagger UI), `/redoc`.

## Health check

```bash
curl -s http://localhost:8000/api/health | jq
```

Ответ `200`:

```json
{
  "status": "ok",
  "version": "1.0.0",
  "uptime_seconds": 42.1,
  "ai_mode": "heuristic",
  "email_mode": "outbox"
}
```

## Отправка заявки (успех)

```bash
curl -s -X POST http://localhost:8000/api/contact \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Анна",
    "email": "anna@example.com",
    "phone": "+7 999 123-45-67",
    "comment": "Здравствуйте! Хочу обсудить разработку API для проекта."
  }' | jq
```

Ответ `201`:

```json
{
  "id": "3f2a9c1d4e5b6a7f8091a2b3c4d5e6f7",
  "message": "Заявка принята",
  "email_delivery": "outbox",
  "ai": {
    "sentiment": "positive",
    "category": "offer",
    "spam_score": 0.05,
    "summary": "Запрос на разработку API для проекта.",
    "suggested_reply": "Здравствуйте, Анна! Спасибо за обращение...",
    "used_fallback": false,
    "model": "claude-opus-4-8"
  }
}
```

Поле `phone` опционально — его можно не передавать или передать `null`.

## Ошибка валидации

```bash
curl -s -X POST http://localhost:8000/api/contact \
  -H "Content-Type: application/json" \
  -d '{"name": "А", "email": "not-an-email", "comment": "коротко"}' | jq
```

Ответ `422` (единый формат ошибок):

```json
{
  "error": {
    "code": "validation_error",
    "message": "Ошибка валидации входных данных",
    "request_id": "1a2b3c4d5e6f",
    "details": [
      {"field": "name", "message": "String should have at least 2 characters"},
      {"field": "email", "message": "value is not a valid email address: ..."},
      {"field": "comment", "message": "String should have at least 10 characters"}
    ]
  }
}
```

## Rate limiting

Отправьте лимит+1 запросов подряд (по умолчанию 5 за 10 минут с одного IP):

```bash
for i in $(seq 1 6); do
  curl -s -o /dev/null -w "%{http_code}\n" -X POST http://localhost:8000/api/contact \
    -H "Content-Type: application/json" \
    -d '{"name": "Тест", "email": "t@example.com", "comment": "Проверка ограничения частоты запросов."}'
done
```

Шестой запрос вернёт `429` с заголовком `Retry-After`:

```json
{
  "error": {
    "code": "rate_limited",
    "message": "Слишком много запросов. Повторите через 599 сек.",
    "request_id": "9f8e7d6c5b4a"
  }
}
```

## Метрики

```bash
curl -s http://localhost:8000/api/metrics | jq
```

Ответ `200`:

```json
{
  "total_submissions": 6,
  "by_sentiment": {"positive": 2, "neutral": 4, "negative": 0},
  "by_category": {"question": 1, "offer": 2, "complaint": 0, "spam": 0, "other": 3},
  "ai": {"anthropic": 6, "fallback": 0},
  "email": {"smtp": 0, "outbox": 6, "failed": 0},
  "last_submission_at": "2026-07-17T09:15:23.000000+00:00"
}
```
