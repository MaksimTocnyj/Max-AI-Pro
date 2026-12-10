# Railway deployment

1. Подключить репозиторий к отдельному Railway project.
2. Создать API service: Dockerfile builder, `RUN_TELEGRAM_BOT=false`.
3. Создать второй service из того же репозитория: `RUN_TELEGRAM_BOT=true`, добавить `TELEGRAM_BOT_TOKEN`.
4. Обоим задать `MODEL_BASE_URL`, `MODEL_NAME`, `MODEL_API_KEY` (если нужен), `MAX_API_KEYS`, `DATABASE_PATH=/data/max_ai.sqlite3`.
5. API service: persistent volume `/data`.
6. Создать домен, проверить `/health` и `/docs`.
7. Отдельно разместить модель (Ollama/vLLM на GPU-хосте) и указать OpenAI-compatible URL. Обычный API-сервис Railway сам по себе GPU-модель не предоставляет.
8. Не хранить секреты в GitHub, только Railway Variables.

SQLite MVP рассчитан на один API instance; для масштабирования перейти на PostgreSQL.
