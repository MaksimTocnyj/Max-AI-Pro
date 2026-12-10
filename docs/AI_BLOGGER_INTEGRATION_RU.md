# Подключение AI-Blogger к Max AI

AI-Blogger использует OpenAI-compatible адаптер в `services/ai_service.py`. Его можно направить на собственное ядро Max AI, не добавляя GigaChat/OpenAI в качестве промежуточного провайдера.

## Настройки Railway для проекта AI-Blogger

В сервисе `AI-Blogger` задаются:

```env
AI_PROVIDER=openai_compatible
OPENAI_BASE_URL=https://max-ai-api-production.up.railway.app/v1/openai
OPENAI_MODEL=max-chat
OPENAI_API_KEY=<отдельный ключ интеграции Max AI>
AI_TIMEOUT_SECONDS=90
AI_MAX_OUTPUT_TOKENS=1200
```

Ключ интеграции хранится в Railway Variables у обоих сервисов. Не добавляйте его в Git, логи, исходники или переписку.

## Совместимый endpoint

AI-Blogger вызывает:

```
POST /v1/openai/chat/completions
Authorization: Bearer <integration-key>
Content-Type: application/json
```

Формат запроса — стандартный Chat Completions:

```json
{
  "model": "max-chat",
  "messages": [
    {"role": "system", "content": "Ты — редактор AI-Blogger."},
    {"role": "user", "content": "Подготовь пост для канала."}
  ]
}
```

Поддерживаемые профили: `max-chat`, `max-code`, `max-reasoner`, `max-writer`, `max-fast`.

Адаптер передаёт контекст диалога в Max AI без записи общей истории между пользователями AI-Blogger. Историю и аккаунты продолжает хранить сам AI-Blogger. В ответе возвращается объект `choices[0].message.content`, совместимый с используемым в AI-Blogger клиентом.

## Границы и безопасность

- Для AI-Blogger выделен отдельный ключ интеграции; он не совпадает с пользовательскими ключами API.
- Запросы проходят через авторизацию Max AI и его модельный роутер.
- AI-Blogger не получает доступ к базе аккаунтов, чатам или секретам Max AI.
- Сам репозиторий AI-Blogger не меняется: подключение выполняется переменными Railway.
- Профили моделей пока могут маршрутизироваться на одну базовую модель, если отдельные веса не установлены и не указаны в `MAX_MODELS_JSON`.
- Счётчик токенов в совместимом ответе пока не подключён к реальному биллингу; не используйте его для списаний.

## Проверка

После успешного развёртывания Max AI проверьте `GET /health/ready`, затем выполните тестовый запрос к endpoint с ключом интеграции. После этого AI-Blogger должен использовать Max AI для новых ответов в обычном режиме, математическом и экспертном.
