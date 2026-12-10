# Max AI Pro

Самостоятельная AI-платформа: собственное ядро, API, Telegram-клиент, память диалога, маршрутизация моделей и подключаемые MCP-инструменты.

## Компоненты
- Max AI API — единая точка входа для клиентов.
- Self-hosted inference — собственная развёрнутая open-weight модель; API не проксирует запросы к внешним AI-провайдерам.
- Model router — именованные профили Max Chat, Max Code, Max Reasoner, Max Writer и Max Fast.
- Telegram adapter — первый канал общения.
- Conversation store — история изолируется по `client_id` и `user_id`.
- MCP connector — обнаружение инструментов и вызовы удалённых MCP-серверов по Streamable HTTP.

## Модели
Получить каталог: `GET /v1/models` (Bearer API key).
Выбрать профиль в запросе `POST /v1/chat/completions`, передав `"model":"max-code"` или другой ID.

Переменная Railway `MAX_MODELS_JSON` задаёт соответствие профилей реальным моделям Ollama:
```json
{"max-chat":"qwen2.5:7b","max-code":"qwen2.5-coder:7b","max-reasoner":"deepseek-r1:7b","max-writer":"qwen2.5:7b","max-fast":"qwen2.5:1.5b"}
```
Каждая указанная модель должна быть предварительно загружена в Ollama и помещаться в ресурсы Railway. Без этой переменной профили используют текущий `MODEL_NAME` с разными системными инструкциями; это режим профилей, а не пять отдельных обученных моделей. Для настоящего параллельного набора весов нужны достаточные RAM/диск и этап загрузки моделей.

## MCP
Настройте `MCP_SERVERS_JSON` в Railway Variables. Пример и ограничения безопасности: [docs/MCP_CONNECTORS.md](docs/MCP_CONNECTORS.md).

Проверка доступных инструментов: `GET /v1/mcp/tools` с Bearer API key. Модель может автоматически использовать только инструменты, помеченные MCP `readOnlyHint: true`. Изменяющие данные действия заблокированы до появления отдельного механизма подтверждения.

## API
`POST /v1/chat/completions` с заголовком `Authorization: Bearer <key>` и телом `{"client_id":"ai-blogger","user_id":"123","message":"Привет","model":"max-chat"}`.
Документация API: `/docs`. Проверка готовности: `/health/ready`.

## Ограничения
Это ранняя платформа, а не модель уровня всех мировых ИИ. Качество зависит от выбранных self-hosted моделей и вычислительных ресурсов. Сейчас MCP-серверы подключаются оператором через Railway Variables; пользовательского каталога плагинов, OAuth-коннектора и панели согласования опасных действий пока нет.
