# Max AI Pro

Самостоятельное AI-ядро и универсальный API-плагин для подключаемых ботов и приложений.

## Архитектура
- Max AI API — единая точка входа для клиентов.
- Telegram adapter — первый канал общения.
- История изолируется по `client_id` и `user_id`.
- AI-Blogger и другие приложения подключаются как клиенты через Bearer API key.

## Модель
Проект не маскирует сторонний AI API под собственную модель. Укажите endpoint собственной развёрнутой open-weight модели через `MODEL_BASE_URL` и `MODEL_NAME`. Railway запускает API и Telegram worker; тяжёлую модель обычно следует размещать на отдельном GPU-инференс-сервере.

## Railway
Создайте два сервиса из этого репозитория: `max-ai-api` с `RUN_TELEGRAM_BOT=false` и `max-ai-telegram` с `RUN_TELEGRAM_BOT=true`. Обоим задайте `MODEL_BASE_URL`, `MODEL_NAME`, `MODEL_API_KEY`, `MAX_API_KEYS`, `DATABASE_PATH=/data/max_ai.sqlite3`; Telegram-сервису также `TELEGRAM_BOT_TOKEN`. Для API подключите постоянный Volume по `/data`.

## API
`POST /v1/chat/completions` с заголовком `Authorization: Bearer <key>` и телом `{"client_id":"ai-blogger","user_id":"123","message":"Привет"}`.

Подробности: `docs/DEPLOY_RAILWAY_RU.md` и `docs/PLUGIN_CONTRACT.md`.
